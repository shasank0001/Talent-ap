"""Frozen, matched live comparison of V2.3 rewrites and the opt-in conflict/retry path.

Run against a local server with --parallel 4 and 8192 context per slot. No replay cache.
Independent conversations are concurrent; turns within a conversation stay sequential.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[1]
PACK = (
    ROOT / "phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant"
)


# Variant name -> (R3_NORMALIZATION_MODE, R3_CONFLICT_FALLBACK).
VARIANTS = {
    "rewrite": ("rewrite", "rewrite"),
    "conflict_retry": ("conflict_retry", "rewrite"),
    "conflict_retry_model": ("conflict_retry", "model"),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default="gemma4-e4b-q4_0")
    parser.add_argument("--base-url", default="http://127.0.0.1:8093/v1")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=list(VARIANTS))
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new output directory; earlier evidence is preserved")
    args.out.mkdir(parents=True)
    sources = sorted((APP / "shopping").rglob("*.py")) + sorted((APP / "shopping").rglob("*.txt"))
    sources += [
        APP / "shopping/glossary.json",
        APP / "run.py",
        Path(__file__),
        APP / "evaluation/run_paired.py",
    ]
    splits = [
        ("dev", PACK / "data/questions_dev.csv", PACK / "data/questions_dev_truth.jsonl"),
        (
            "test",
            PACK / "data/questions_test.csv",
            ROOT / "annotation/results/test_provisional_truth.jsonl",
        ),
        (
            "heldout",
            APP / "evaluation/heldout/questions.csv",
            APP / "evaluation/heldout/truth.jsonl",
        ),
    ]
    inputs = [p for _, q, t in splits for p in (q, t)] + [
        APP / "evaluation/paired/cases.json",
        PACK / "data/catalogue.jsonl",
        PACK / "data/policy.md",
        PACK / "evaluate.py",
    ]
    frozen = {str(p.relative_to(ROOT)): sha(p) for p in sources + inputs}
    manifest = dict(
        model=args.model,
        base_url=args.base_url,
        workers=args.workers,
        temperature=0,
        seed=42,
        max_tokens=700,
        max_semantic_repairs=1,
        replay_cache=False,
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        sha256=frozen,
        scope="Existing regression/selection sets; provisional test key; not blind final accuracy",
        modes={
            "rewrite": "unchanged V2.3",
            "conflict_retry": "retry only when phrase rules change route, refusal, ranking, "
            "comparison targets or matched products; unresolved -> V2.3 rewrite",
            "conflict_retry_model": "as conflict_retry, but a plan the model repeats on its "
            "retry is kept",
        },
        variants=args.variants,
    )
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with zipfile.ZipFile(args.out / "source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for p in sources:
            archive.write(p, p.relative_to(APP))

    def run(mode, *command):
        print("RUN", mode, *map(str, command), flush=True)
        normalization, fallback = VARIANTS[mode]
        env = dict(
            os.environ,
            R3_NORMALIZATION_MODE=normalization,
            R3_CONFLICT_FALLBACK=fallback,
            R3_TIMEOUT_SECONDS="180",
        )
        subprocess.run([sys.executable, *map(str, command)], cwd=APP, env=env, check=True)

    def infer(mode, questions, prediction, workers):
        run(
            mode,
            APP / "run.py",
            "--model",
            args.model,
            "--base-url",
            args.base_url,
            "--questions",
            questions,
            "--out",
            prediction,
            "--workers",
            workers,
        )

    started = time.perf_counter()
    # A serial dev run measures the same server's application throughput before batching.
    infer("rewrite", splits[0][1], args.out / "serial_dev.jsonl", 1)
    for split, questions, truth in splits:
        # Alternate order across splits to reduce fixed-order timing bias.
        modes = args.variants[::-1] if split == "test" else args.variants
        for mode in modes:
            prediction = args.out / mode / f"{split}.jsonl"
            infer(mode, questions, prediction, args.workers)
            run(
                mode,
                PACK / "evaluate.py",
                "--submission",
                prediction,
                "--truth",
                truth,
                "--data-dir",
                PACK / "data",
                "--out",
                args.out / mode / split / "score.json",
                "--details",
            )
    for mode in args.variants:
        run(
            mode,
            APP / "evaluation/run_paired.py",
            "--model",
            args.model,
            "--base-url",
            args.base_url,
            "--out",
            args.out / mode / "paired",
            "--workers",
            args.workers,
        )
    changed = [name for name, digest in frozen.items() if sha(ROOT / name) != digest]
    summary = {
        "source_and_inputs_unchanged": not changed,
        "changed": changed,
        "wall_seconds": time.perf_counter() - started,
        "sets": {},
    }
    for split, _, _ in splits:
        summary["sets"][split] = {}
        for mode in args.variants:
            score = json.loads((args.out / mode / split / "score.json").read_text())
            meta = json.loads((args.out / mode / f"{split}.meta.json").read_text())
            traces = [
                json.loads(line)
                for line in (args.out / mode / f"{split}_traces.jsonl").read_text().splitlines()
            ]
            attempts = [r.get("interpretation_attempts", []) for r in traces]
            summary["sets"][split][mode] = dict(
                primary_score=score["primary_score"],
                missing=score["n_missing_predictions"],
                hallucinated_prices=score["components"]["hallucinated_prices_total"],
                wall_seconds=meta["wall_seconds"],
                questions_per_second=meta["questions_per_second"],
                retried=sum(len(a) > 1 for a in attempts),
                conflict_turns=sum(any(t.get("conflicts") for t in a) for a in attempts),
                fallbacks={
                    k: sum(r.get("conflict_resolution") == k for r in traces)
                    for k in ("v2_3_rewrite_after_unresolved_conflict", "model_repeated_its_plan")
                },
                unresolved=sum(r.get("reason") == "interpretation_uncertain" for r in traces),
            )
    summary["paired"] = {
        mode: json.loads((args.out / mode / "paired/summary.json").read_text())
        for mode in args.variants
    }
    serial = json.loads((args.out / "serial_dev.meta.json").read_text())
    if "rewrite" in args.variants:
        summary["dev_batch_speedup"] = (
            serial["wall_seconds"] / summary["sets"]["dev"]["rewrite"]["wall_seconds"]
        )
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2))
    if changed:
        raise RuntimeError(f"Frozen files changed: {changed}")
    print("COMPLETE", args.out, flush=True)


if __name__ == "__main__":
    main()

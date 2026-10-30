"""Resume frozen V3.1 evaluation; keep completed batches and archive partials."""

import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from run import PACK, ROOT, fingerprints

OUTPUT = ROOT / "results/v31_contracts"
MANIFEST = json.loads((OUTPUT / "freeze.json").read_text())


def command(args, cwd=ROOT):
    subprocess.run([str(x) for x in args], cwd=cwd, check=True)


def verify_freeze():
    assert MANIFEST["runtime_and_data"] == fingerprints(PACK / "data")
    assert all(
        hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha
        for p, sha in MANIFEST["evaluation_files"].items()
    )


def batch(config, split, questions, runner=ROOT / "run.py", baseline=False, truth=None):
    verify_freeze()
    folder = OUTPUT / ("baseline_v3" if baseline else "") / config
    prediction = folder / (split + ".jsonl")
    trace = prediction.with_suffix(".traces.jsonl")
    meta_path = prediction.with_suffix(".meta.json")
    expected = {r["question_id"] for r in csv.DictReader(questions.open())}
    valid = False
    if prediction.exists() and trace.exists() and meta_path.exists():
        pred = [json.loads(line) for line in prediction.read_text().splitlines() if line.strip()]
        tr = [json.loads(line) for line in trace.read_text().splitlines() if line.strip()]
        meta = json.loads(meta_path.read_text())
        valid = (
            len(pred) == len(expected) == len(tr)
            and {p["question_id"] for p in pred} == expected
            and {t["question_id"] for t in tr} == expected
            and not meta["source_changed"]
            and meta["questions_sha256"] == hashlib.sha256(questions.read_bytes()).hexdigest()
        )
        if valid and not baseline:
            valid = meta["source_and_data_sha256"] == MANIFEST["runtime_and_data"]
    if valid:
        print("KEEP completed batch", prediction.relative_to(OUTPUT), flush=True)
    else:
        partials = [p for p in [prediction, trace, meta_path] if p.exists()]
        if partials:
            archive = (
                OUTPUT / "interrupted_attempts" / ("baseline_" if baseline else "") / config / split
            )
            archive.mkdir(parents=True, exist_ok=False)
            for p in partials:
                # Audit scripts exclude these stems from completed prediction totals.
                p.rename(archive / (p.stem + ".partial" + p.suffix))
            print("PRESERVED interrupted batch", archive.relative_to(OUTPUT), flush=True)
        command(
            [
                sys.executable,
                runner,
                "--config",
                config,
                "--data-dir",
                PACK / "data",
                "--questions",
                questions,
                "--out",
                prediction,
            ],
            cwd=runner.parent,
        )
    if truth and not (folder / split / "score.json").exists():
        command(
            [
                sys.executable,
                PACK / "evaluate.py",
                "--submission",
                prediction,
                "--truth",
                truth,
                "--data-dir",
                PACK / "data",
                "--out",
                folder / split / "score.json",
                "--details",
            ]
        )
    print("BATCH COMPLETE", prediction.relative_to(OUTPUT), flush=True)


def main():
    verify_freeze()
    configs = ["gemma", "lfm", "hybrid"]
    record = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "reason": "Desktop turn interruption stopped driver and Gemma; completed Gemma batches retained, incomplete LFM dev archived and rerun.",
        "runtime_unchanged": True,
        "gemma_reloaded_same_cached_model_and_server_settings": True,
        "heldout_provenance_correction": "Question texts were accidentally displayed by Git whitespace check after implementation/tests completed but before formal run freeze. No subsequent runtime edits. Expectations remained unread by implementer.",
    }
    (OUTPUT / "resume.json").write_text(json.dumps(record, indent=2) + "\n")
    for config in configs:
        for split, truth in [
            ("dev", PACK / "data/questions_dev_truth.jsonl"),
            ("test", ROOT.parent / "annotation/results/test_provisional_truth.jsonl"),
        ]:
            batch(config, split, PACK / f"data/questions_{split}.csv", truth=truth)
    for config in configs:
        for split, questions in [
            ("independent", ROOT / "independent_tests/questions.csv"),
            ("heldout", ROOT / "heldout_v31/questions.csv"),
        ]:
            batch(config, split, questions)
    for split, questions, truth in [
        ("dev", PACK / "data/questions_dev.csv", PACK / "data/questions_dev_truth.jsonl"),
        ("heldout", ROOT / "heldout_v31/questions.csv", None),
    ]:
        batch("hybrid_gemma_review", split, questions, truth=truth)
    git_dir = Path(
        subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT)
        .decode()
        .strip()
    )
    base = git_dir / "evaluation-baselines/v3.0"
    paths = (
        subprocess.check_output(
            [
                "git",
                "ls-tree",
                "-r",
                "--name-only",
                "v3.0-experiment",
                "--",
                "grounded-shopping-v3/shopagent",
                "grounded-shopping-v3/run.py",
            ],
            cwd=ROOT.parent,
        )
        .decode()
        .splitlines()
    )
    for name in paths:
        dest = base / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        content = subprocess.check_output(
            ["git", "show", f"v3.0-experiment:{name}"], cwd=ROOT.parent
        )
        if dest.exists():
            assert dest.read_bytes() == content
        else:
            dest.write_bytes(content)
    for config in configs:
        batch(
            config,
            "heldout",
            ROOT / "heldout_v31/questions.csv",
            runner=base / "grounded-shopping-v3/run.py",
            baseline=True,
        )
    command([sys.executable, ROOT / "review_results.py", "--run-id", "v31_contracts"])
    command([sys.executable, ROOT / "audit_v31_results.py", "--run-id", "v31_contracts"])
    verify_freeze()
    (OUTPUT / "completion.json").write_text(
        json.dumps(
            {
                "completed_utc": datetime.now(timezone.utc).isoformat(),
                "runtime_and_data_unchanged": True,
                "evaluation_files_unchanged": True,
                "expected_candidate_turns": 790,
                "expected_v3_baseline_turns": 72,
                "resumed": True,
            },
            indent=2,
        )
        + "\n"
    )
    print("COMPLETE frozen V3.1 evaluation", flush=True)


if __name__ == "__main__":
    main()

"""CLI and frozen batch runs for Gemma, LFM and hybrid V3."""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import time
from pathlib import Path

from shopagent.agent import Assistant
from shopagent.model import Model

ROOT = Path(__file__).resolve().parent
PACK = (
    ROOT.parent
    / "phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant"
)
CONFIGS = {
    "gemma": (("gemma4-e2b-q4_0", 8091), ("gemma4-e2b-q4_0", 8091)),
    "lfm": (("lfm3-1.7b-q8_0", 8092), ("lfm3-1.7b-q8_0", 8092)),
    "hybrid": (("gemma4-e2b-q4_0", 8091), ("lfm3-1.7b-q8_0", 8092)),
    "hybrid_gemma_review": (("gemma4-e2b-q4_0", 8091), ("lfm3-1.7b-q8_0", 8092)),
}


def make_app(config, data_dir=PACK / "data", **options):
    (un, up), (an, ap) = CONFIGS[config]
    u = Model(un, f"http://127.0.0.1:{up}/v1")
    a = u if un == an else Model(an, f"http://127.0.0.1:{ap}/v1")
    return Assistant(
        Path(data_dir), u, a, reviewer=u if config == "hybrid_gemma_review" else a, **options
    )


def fingerprints(data_dir):
    paths = list((ROOT / "shopagent").glob("*.py")) + [
        ROOT / "run.py",
        Path(data_dir) / "catalogue.jsonl",
        Path(data_dir) / "policy.md",
    ]
    return {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", choices=CONFIGS, default="gemma")
    p.add_argument("--data-dir", type=Path, default=PACK / "data")
    p.add_argument("--questions", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--limit", type=int)
    p.add_argument("--max-rounds", type=int, default=6)
    p.add_argument("--no-review", action="store_true")
    args = p.parse_args()
    freeze = fingerprints(args.data_dir)
    app = make_app(
        args.config, args.data_dir, max_rounds=args.max_rounds, review=not args.no_review
    )
    if not args.questions:
        print(f"V3.1 {args.config}. /reset or /quit")
        while True:
            try:
                q = input("You: ")
            except (EOFError, KeyboardInterrupt):
                break
            if q.strip() == "/quit":
                break
            if q.strip() == "/reset":
                app.sessions.clear()
                continue
            answer, _ = app.respond(q)
            print(json.dumps(answer, ensure_ascii=False, indent=2))
        return
    if not args.out:
        p.error("--out required for batch")
    if args.out.exists():
        p.error("Refusing to overwrite predictions; choose a new output path")
    rows = list(csv.DictReader(args.questions.open()))
    rows.sort(key=lambda r: (r["conversation_id"], int(r["turn"])))
    if args.limit:
        rows = rows[: args.limit]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with args.out.open("x") as pf, args.out.with_suffix(".traces.jsonl").open("x") as tf:
        for i, row in enumerate(rows, 1):
            out, trace = app.respond(
                row.get("question_text", row.get("question", "")), row["conversation_id"]
            )
            out = {"question_id": row["question_id"], **out}
            pf.write(json.dumps(out, ensure_ascii=False) + "\n")
            pf.flush()
            tf.write(
                json.dumps({"question_id": row["question_id"], **trace}, ensure_ascii=False) + "\n"
            )
            tf.flush()
            print(
                f"{i}/{len(rows)} {row['question_id']} {out['action']} {out['latency_ms']:.0f} ms",
                flush=True,
            )
    changed = freeze != fingerprints(args.data_dir)
    meta = {
        "version": "3.1",
        "config": args.config,
        "questions_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "source_and_data_sha256": freeze,
        "source_changed": changed,
        "n_predictions": len(rows),
        "max_rounds": args.max_rounds,
        "max_tools": 12,
        "review": not args.no_review,
        "cache": False,
        "answer_keys_read": False,
        "wall_seconds": time.time() - start,
        "dependencies": {
            x: importlib.metadata.version(x)
            for x in ["langgraph", "langchain-core", "pydantic", "requests", "rapidfuzz"]
        },
    }
    args.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    if changed:
        raise RuntimeError("Source/data changed during batch. Do not report this as a frozen run.")


if __name__ == "__main__":
    main()

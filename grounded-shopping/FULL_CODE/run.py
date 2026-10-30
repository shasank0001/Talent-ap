"""CLI chat and reproducible batch inference without access to answer keys."""

import argparse
import csv
import hashlib
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from shopping.config import Settings
from shopping.engine import ShoppingAssistant
from shopping.llm import LocalModel


def batch_predict(settings, cache_dir, rows, workers, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    trace_path = out.with_name(out.stem + "_traces.jsonl")
    groups = {}
    for row in rows:
        groups.setdefault(row["conversation_id"], []).append(row)
    local = threading.local()

    def conversation(group):
        # A model's mutable calls list and conversation state belong to one thread.
        if not hasattr(local, "assistant"):
            local.assistant = ShoppingAssistant(settings, LocalModel(settings, cache_dir))
        app = local.assistant
        output = []
        for row in group:
            result, trace = app.respond(row["question_text"], row["conversation_id"])
            output.append((row, result, trace))
        return output

    started = time.perf_counter()
    with (
        out.open("w") as predictions,
        trace_path.open("w") as traces,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        i = 0
        for output in pool.map(conversation, groups.values()):
            for row, result, trace in output:
                i += 1
                result = {"question_id": row["question_id"], **result}
                predictions.write(json.dumps(result, ensure_ascii=False) + "\n")
                predictions.flush()
                traces.write(
                    json.dumps({"question_id": row["question_id"], **trace}, ensure_ascii=False)
                    + "\n"
                )
                traces.flush()
                logging.info(
                    "%s/%s %s %s %.0f ms",
                    i,
                    len(rows),
                    row["question_id"],
                    result["action"],
                    result["latency_ms"],
                )
    return time.perf_counter() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--cache-dir", type=Path, help="Optional replay cache; disable for live latency benchmarks"
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--workers", type=int, default=1, help="Concurrent independent conversations"
    )
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    app_dir = Path(__file__).parent
    # Runtime behaviour also depends on the glossary and prompt templates.
    runtime = ("*.py", "glossary.json", "prompt_templates/*.txt")
    sources = [p for g in runtime for p in sorted((app_dir / "shopping").glob(g))]
    sources.append(Path(__file__))
    hashes = {
        str(p.relative_to(app_dir)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
    }
    settings = Settings()
    for key in ("data_dir", "base_url", "model"):
        if getattr(args, key) is not None:
            settings = replace(settings, **{key: getattr(args, key)})
    model = LocalModel(settings, args.cache_dir)
    assistant = ShoppingAssistant(settings, model)
    if not args.questions:
        print("Grounded shopping assistant. Type /reset to reset, /quit to exit.")
        while True:
            try:
                text = input("You: ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if text.strip() == "/quit":
                break
            if text.strip() == "/reset":
                assistant.conversations.clear()
                continue
            answer, _ = assistant.respond(text)
            print(f"Assistant [{answer['action']}]: {answer['answer_text']}")
            print(
                f"({answer['latency_ms']:.0f} ms, "
                f"tokens {answer['tokens_in']} in / {answer['tokens_out']} out)"
            )
        return
    if args.out is None:
        parser.error("--out is required with --questions")
    with args.questions.open() as source:
        rows = list(csv.DictReader(source))
    # Numeric turn ordering matters for conversation state.
    rows.sort(key=lambda r: (r["conversation_id"], int(r["turn"])))
    if args.limit:
        rows = rows[: args.limit]
    wall_seconds = batch_predict(settings, args.cache_dir, rows, args.workers, args.out)
    source_changed = any(
        hashlib.sha256(p.read_bytes()).hexdigest() != hashes[str(p.relative_to(app_dir))]
        for p in sources
    )
    metadata = {
        "model": settings.model,
        "base_url": settings.base_url,
        "temperature": settings.temperature,
        "seed": 42,
        "max_tokens": settings.max_tokens,
        "questions": str(args.questions.resolve()),
        "questions_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "source_sha256": hashes,
        "answer_keys_read_by_app": False,
        "cache_enabled": args.cache_dir is not None,
        "n_predictions": len(rows),
        "parser_version": "2.3"
        if settings.normalization_mode == "rewrite"
        else "2.3-conflict-retry-r2",
        "normalization_mode": settings.normalization_mode,
        "conflict_fallback": settings.conflict_fallback,
        "workers": args.workers,
        "wall_seconds": wall_seconds,
        "questions_per_second": len(rows) / wall_seconds,
        "data_dir": str(settings.data_dir.resolve()),
        "data_sha256": {
            name: hashlib.sha256((settings.data_dir / name).read_bytes()).hexdigest()
            for name in ("catalogue.jsonl", "policy.md")
        },
        "max_semantic_repairs": 1,
        "source_changed_during_run": source_changed,
    }
    args.out.with_suffix(".meta.json").write_text(json.dumps(metadata, indent=2))
    if source_changed:
        raise RuntimeError(
            "Application sources changed during inference. Preserve this development run "
            "and rerun before reporting benchmark metrics."
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()

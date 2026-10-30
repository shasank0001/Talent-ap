"""CLI chat and reproducible batch inference without access to answer keys."""

import argparse
import csv
import hashlib
import json
import logging
from dataclasses import replace
from pathlib import Path

from shopping.config import Settings
from shopping.engine import ShoppingAssistant
from shopping.llm import LocalModel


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
    args = parser.parse_args()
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
    args.out.parent.mkdir(parents=True, exist_ok=True)
    trace_path = args.out.with_name(args.out.stem + "_traces.jsonl")
    with args.out.open("w") as predictions, trace_path.open("w") as traces:
        for i, row in enumerate(rows, 1):
            result, trace = assistant.respond(row["question_text"], row["conversation_id"])
            result = {"question_id": row["question_id"], **result}
            predictions.write(json.dumps(result, ensure_ascii=False) + "\n")
            predictions.flush()
            traces.write(
                json.dumps({"question_id": row["question_id"], **trace}, ensure_ascii=False) + "\n"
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
        "parser_version": "2.2",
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

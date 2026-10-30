"""Run inference first, then score against official dev/provisional test references."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from shopping.config import DEFAULT_PACK, PROJECT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    parser.add_argument(
        "--test-reference",
        type=Path,
        default=PROJECT.parent / "annotation/results/test_provisional_truth.jsonl",
    )
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).parent
    out_dir = root / "results" / args.run_id
    if not args.score_only and out_dir.exists() and any(out_dir.iterdir()):
        parser.error(
            "Run directory already contains results. "
            "Choose a new --run-id to preserve the comparison."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    # Record a source freeze before inference; references never enter model prompts.
    hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((root / "shopping").glob("*.py"))
    }
    if not args.score_only:
        (out_dir / "source_freeze.json").write_text(json.dumps(hashes, indent=2))
    for split, truth in [
        ("dev", args.pack / "data/questions_dev_truth.jsonl"),
        ("test", args.test_reference),
    ]:
        prediction = out_dir / f"{split}_predictions.jsonl"
        if not args.score_only:
            subprocess.run(
                [
                    sys.executable,
                    str(root / "run.py"),
                    "--model",
                    args.model,
                    "--base-url",
                    args.base_url,
                    "--questions",
                    str(args.pack / f"data/questions_{split}.csv"),
                    "--data-dir",
                    str(args.pack / "data"),
                    "--out",
                    str(prediction),
                ],
                check=True,
                timeout=3600,
            )
        score_dir = out_dir / split
        subprocess.run(
            [
                sys.executable,
                str(args.pack / "evaluate.py"),
                "--submission",
                str(prediction),
                "--truth",
                str(truth),
                "--data-dir",
                str(args.pack / "data"),
                "--out",
                str(score_dir / "score.json"),
                "--details",
            ],
            check=True,
            timeout=60,
        )
    print(f"Reports: {out_dir}")


if __name__ == "__main__":
    main()

"""Sequential V3 inference and official scoring; no reference data enters inference."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from run import PACK, ROOT


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--configs",
        nargs="+",
        choices=["gemma", "lfm", "hybrid"],
        default=["gemma", "lfm", "hybrid"],
    )
    p.add_argument("--run-id", default="v3_initial")
    p.add_argument("--pack", type=Path, default=PACK)
    p.add_argument(
        "--reference",
        type=Path,
        default=ROOT.parent / "annotation/results/test_provisional_truth.jsonl",
    )
    a = p.parse_args()
    for config in a.configs:
        folder = ROOT / "results" / a.run_id / config
        if folder.exists() and any(folder.iterdir()):
            p.error(f"Run exists: {folder}")
        folder.mkdir(parents=True, exist_ok=True)
        for split, truth in [
            ("dev", a.pack / "data/questions_dev_truth.jsonl"),
            ("test", a.reference),
        ]:
            prediction = folder / f"{split}.jsonl"
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "run.py"),
                    "--config",
                    config,
                    "--data-dir",
                    str(a.pack / "data"),
                    "--questions",
                    str(a.pack / f"data/questions_{split}.csv"),
                    "--out",
                    str(prediction),
                ],
                check=True,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(a.pack / "evaluate.py"),
                    "--submission",
                    str(prediction),
                    "--truth",
                    str(truth),
                    "--data-dir",
                    str(a.pack / "data"),
                    "--out",
                    str(folder / split / "score.json"),
                    "--details",
                ],
                check=True,
            )
            score = json.loads((folder / split / "score.json").read_text())
            print(f"COMPLETE {config} {split}: {score['primary_score']:.6f}", flush=True)


if __name__ == "__main__":
    main()

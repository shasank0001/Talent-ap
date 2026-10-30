"""Assemble the competition layout: README.md, .gitignore, submission/, FULL_CODE/ only.

The research repository keeps every version and report; the submission keeps only the
selected application, its tests, the evaluation tools and the selected predictions.
"""

import argparse
import hashlib
import json
import logging
import shutil
from pathlib import Path

APP = Path(__file__).resolve().parent
PROJECT = APP.parent
CODE_ITEMS = [
    "shopping",
    "api",
    "web",
    "serve_api.py",
    "tests",
    "evaluation",
    "run.py",
    "benchmark.py",
    "package_submission.py",
    "serve_mlx.sh",
    "requirements.txt",
    "requirements-mlx.txt",
    "pyproject.toml",
]
GITIGNORE = """.env
.venv/
venv/
data/
models/
node_modules/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.DS_Store
*.zip
FULL_CODE/results/
"""
LOG = logging.getLogger("package")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_code(target: Path) -> None:
    ignore = shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache", "node_modules", "dist"
    )
    for item in CODE_ITEMS:
        source = APP / item
        destination = target / "FULL_CODE" / item
        if source.is_dir():
            shutil.copytree(source, destination, ignore=ignore)
        else:
            shutil.copy2(source, destination)
    shutil.copy2(PROJECT / ".env.example", target / "FULL_CODE" / ".env.example")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team-id", required=True, help="Competition team ID, e.g. T042")
    parser.add_argument(
        "--predictions", type=Path, required=True, help="Selected test predictions JSONL"
    )
    parser.add_argument("--out-dir", type=Path, default=PROJECT / "dist")
    args = parser.parse_args()
    target = args.out_dir / f"{args.team_id}_R3"
    if target.exists():
        raise SystemExit(f"{target} exists; remove it or choose another --out-dir.")
    (target / "submission").mkdir(parents=True)
    (target / "FULL_CODE").mkdir()
    copy_code(target)
    shutil.copy2(PROJECT / "README.md", target / "README.md")
    (target / ".gitignore").write_text(GITIGNORE)
    predictions = target / "submission" / "R3_predictions.jsonl"
    shutil.copy2(args.predictions, predictions)
    rows = [json.loads(line) for line in predictions.read_text().splitlines() if line.strip()]
    selection = {
        "source": args.predictions.name,
        "rows": len(rows),
        "sha256": sha256(predictions),
    }
    (target / "submission" / "selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    LOG.info("Wrote %s with %d predictions", target, len(rows))
    LOG.info("Next: git init, commit, then zip a fresh clone (see README).")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

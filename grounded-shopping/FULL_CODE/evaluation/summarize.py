"""Tabulate official-evaluator reports for several runs into a Markdown results table."""

import argparse
import json
import logging
from pathlib import Path

SPLITS = {
    "dev": "Official dev (40)",
    "test": "Test, our provisional key (150)",
    "heldout": "Frozen held-out (136)",
}


def row(name: str, run_dir: Path) -> list[str]:
    cells = [name]
    for split in SPLITS:
        path = run_dir / split / "score.json"
        if not path.exists():
            cells.append("–")
            continue
        report = json.loads(path.read_text())
        parts = report["components"]
        latency = report["latency_ms"]
        cells.append(
            f"{report['primary_score']:.3f} · act {parts['action_accuracy']:.2f} · "
            f"₹✗ {parts['hallucinated_prices_total']} · {latency['mean'] / 1000:.1f}s"
        )
    return cells


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", nargs=2, metavar=("NAME", "DIR"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    header = ["Version", *SPLITS.values()]
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(row(name, Path(path))) + " |" for name, path in args.run),
    ]
    legend = (
        "Each cell: primary score · action accuracy · hallucinated prices · mean latency. "
        "Scores come from the organisers' unchanged evaluate.py."
    )
    args.out.write_text("\n".join([*lines, "", legend]) + "\n")
    logging.info("Wrote %s", args.out)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

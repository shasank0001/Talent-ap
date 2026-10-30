"""Run frozen regression/held-out comparisons sequentially on the shared GPU.

References are consumed only by post-inference scoring. Existing runs are never
replaced. The V3.0 baseline is reconstructed from its immutable Git tag.
"""

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from run import PACK, ROOT, fingerprints


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(args, cwd=ROOT):
    subprocess.run([str(x) for x in args], cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="v31_contracts")
    args = parser.parse_args()
    output = ROOT / "results" / args.run_id
    output.mkdir(exist_ok=False)
    fixtures = [
        PACK / "data/questions_dev.csv",
        PACK / "data/questions_test.csv",
        PACK / "data/questions_dev_truth.jsonl",
        ROOT.parent / "annotation/results/test_provisional_truth.jsonl",
        ROOT / "independent_tests/questions.csv",
        ROOT / "independent_tests/expectations.jsonl",
        ROOT / "heldout_v31/questions.csv",
        ROOT / "heldout_v31/expectations.jsonl",
    ]
    frozen = fingerprints(PACK / "data")
    manifest = {
        "version": "3.1",
        "utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT)
        .decode()
        .strip(),
        "runtime_and_data": frozen,
        "evaluation_files": {str(p): digest(p) for p in fixtures},
        "configs": ["gemma", "lfm", "hybrid"],
        "alternate_reviewer": "hybrid_gemma_review on dev and heldout only",
        "unit_tests_passed": 38,
        "max_rounds": 6,
        "max_tools": 12,
        "max_reviews": 2,
        "transport_attempts": 2,
        "max_tokens_per_call": 900,
        "thinking": False,
        "temperature": {"gemma": 0, "lfm": 0.1},
        "provisional_test_reference_is_official": False,
        "heldout_provenance": "AI-authored before inference; withheld from implementer; AI review, not human evaluation",
        "preflight": "Iterative smoke probes preceded this freeze; not held-out evidence.",
    }
    (output / "freeze.json").write_text(json.dumps(manifest, indent=2) + "\n")
    command([sys.executable, ROOT / "benchmark.py", "--run-id", args.run_id])
    for config in manifest["configs"]:
        for split, questions in [
            ("independent", ROOT / "independent_tests/questions.csv"),
            ("heldout", ROOT / "heldout_v31/questions.csv"),
        ]:
            command(
                [
                    sys.executable,
                    ROOT / "run.py",
                    "--config",
                    config,
                    "--questions",
                    questions,
                    "--out",
                    output / config / (split + ".jsonl"),
                ]
            )
    config = "hybrid_gemma_review"
    for split, questions in [
        ("dev", PACK / "data/questions_dev.csv"),
        ("heldout", ROOT / "heldout_v31/questions.csv"),
    ]:
        prediction = output / config / (split + ".jsonl")
        command(
            [
                sys.executable,
                ROOT / "run.py",
                "--config",
                config,
                "--questions",
                questions,
                "--out",
                prediction,
            ]
        )
        if split == "dev":
            command(
                [
                    sys.executable,
                    PACK / "evaluate.py",
                    "--submission",
                    prediction,
                    "--truth",
                    PACK / "data/questions_dev_truth.jsonl",
                    "--data-dir",
                    PACK / "data",
                    "--out",
                    output / config / split / "score.json",
                    "--details",
                ]
            )
    # Materialize only the tagged old runtime under ignored local Git metadata.
    git_dir = Path(
        subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT)
        .decode()
        .strip()
    )
    base = git_dir / "evaluation-baselines" / "v3.0"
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
        dest.write_bytes(
            subprocess.check_output(["git", "show", f"v3.0-experiment:{name}"], cwd=ROOT.parent)
        )
    old_root = base / "grounded-shopping-v3"
    for config in manifest["configs"]:
        command(
            [
                sys.executable,
                old_root / "run.py",
                "--config",
                config,
                "--data-dir",
                PACK / "data",
                "--questions",
                ROOT / "heldout_v31/questions.csv",
                "--out",
                output / "baseline_v3" / config / "heldout.jsonl",
            ],
            cwd=old_root,
        )
    command([sys.executable, ROOT / "review_results.py", "--run-id", args.run_id])
    checks = {
        "runtime_and_data_unchanged": frozen == fingerprints(PACK / "data"),
        "evaluation_files_unchanged": all(
            digest(Path(p)) == sha for p, sha in manifest["evaluation_files"].items()
        ),
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "expected_candidate_turns": 790,
        "expected_v3_baseline_turns": 72,
    }
    (output / "completion.json").write_text(json.dumps(checks, indent=2) + "\n")
    if not checks["runtime_and_data_unchanged"] or not checks["evaluation_files_unchanged"]:
        raise RuntimeError("Frozen runtime or evaluation fixture changed during comparison")
    print("COMPLETE frozen V3.1 evaluation", json.dumps(checks), flush=True)


if __name__ == "__main__":
    main()

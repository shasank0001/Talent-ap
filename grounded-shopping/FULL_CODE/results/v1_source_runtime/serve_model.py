"""Launch a local llama.cpp server; model/runtime paths are supplied explicitly."""

import argparse
import os
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--model-file", type=Path, required=True)
    parser.add_argument("--alias", required=True)
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--context", type=int, default=8192)
    parser.add_argument(
        "--cuda-lib-dir",
        type=Path,
        help="Directory containing the CUDA libraries required by the runtime build",
    )
    parser.add_argument(
        "--require-gpu", action="store_true", help="Fail instead of silently benchmarking on CPU"
    )
    args = parser.parse_args()
    if not args.runtime.is_file() or not args.model_file.is_file():
        parser.error("The runtime executable and GGUF file must exist")
    environment = os.environ.copy()
    if args.cuda_lib_dir:
        environment["LD_LIBRARY_PATH"] = (
            str(args.cuda_lib_dir) + ":" + environment.get("LD_LIBRARY_PATH", "")
        )
    if args.require_gpu:
        devices = subprocess.run(
            [str(args.runtime), "--list-devices"],
            env=environment,
            text=True,
            capture_output=True,
            timeout=30,
            check=True,
        )
        if "CUDA" not in devices.stdout + devices.stderr:
            parser.error("No CUDA device detected; check the runtime's CUDA library dependencies")
    command = [
        str(args.runtime),
        "-m",
        str(args.model_file),
        "--alias",
        args.alias,
        "--host",
        "127.0.0.1",
        "--port",
        str(args.port),
        "-c",
        str(args.context),
        "-np",
        "1",
        "-ngl",
        "all",
        "--reasoning",
        "off",
        "--no-webui",
    ]
    raise SystemExit(subprocess.call(command, env=environment))


if __name__ == "__main__":
    main()

"""Explicit, resumable download of the requested LFM Q8 model; never run by tests."""

import argparse
import hashlib
import logging
import time
from pathlib import Path

import requests

REVISION = "bad5729bba61d076fff20d2548e62526665af215"
FILENAME = "LFM3-1.7B-Q8_0.gguf"
URL = f"https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/{REVISION}/{FILENAME}?download=true"
EXPECTED_SIZE = 1846238496
EXPECTED_SHA256 = "8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6"


def checksum(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path.home() / ".cache/r3-shopping" / FILENAME)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    partial = args.out.with_suffix(".gguf.part")
    if args.out.exists():
        if args.out.stat().st_size == EXPECTED_SIZE and checksum(args.out) == EXPECTED_SHA256:
            print(args.out)
            return
        parser.error(
            "The destination exists but is not a verified complete model. Move it to a .gguf.part file to explicitly resume it."
        )
    for attempt in range(6):
        offset = partial.stat().st_size if partial.exists() else 0
        if offset == EXPECTED_SIZE:
            break
        try:
            with requests.get(
                URL, headers={"Range": f"bytes={offset}-"}, stream=True, timeout=(20, 60)
            ) as response:
                response.raise_for_status()
                if offset and not response.headers.get("Content-Range", "").startswith(
                    f"bytes {offset}-"
                ):
                    raise ValueError("Server did not honour resume offset")
                with partial.open("ab" if offset else "wb") as output:
                    for chunk in response.iter_content(1024 * 1024):
                        output.write(chunk)
        except (requests.RequestException, ValueError) as exc:
            logging.warning("Download attempt %s failed: %s", attempt + 1, type(exc).__name__)
            if attempt == 5:
                raise
            time.sleep(2)
    if partial.stat().st_size != EXPECTED_SIZE or checksum(partial) != EXPECTED_SHA256:
        raise RuntimeError("Model checksum/size mismatch; refusing to mark the download complete")
    partial.rename(args.out)
    print(args.out)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()

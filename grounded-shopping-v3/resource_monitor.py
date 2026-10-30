"""Record GPU usage to a new explicit path; never overwrite a frozen log."""

import argparse
import csv
import datetime
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with open(args.out, "x") as f:
        writer = csv.writer(f)
        writer.writerow(["utc", "gpu_used_mib", "gpu_free_mib"])
        print(f"Recording {args.out}", flush=True)
        try:
            while True:
                output = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used,memory.free",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=10,
                ).strip()
                used, free = output.split(",")
                writer.writerow(
                    [datetime.datetime.now(datetime.timezone.utc).isoformat(), int(used), int(free)]
                )
                f.flush()
                time.sleep(5)
        except KeyboardInterrupt:
            print("Monitor stopped", flush=True)


if __name__ == "__main__":
    main()

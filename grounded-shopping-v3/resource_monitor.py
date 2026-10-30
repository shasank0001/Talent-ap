"""Record observed GPU allocation during local tests; no inference."""

import csv
import datetime
import subprocess
import time
from pathlib import Path

p = Path(__file__).parent / "results/resource_samples.csv"
with p.open("w") as f:
    w = csv.writer(f)
    w.writerow(["utc", "gpu_used_mib", "gpu_free_mib"])
    f.flush()
    print(f"Recording {p}", flush=True)
    try:
        while True:
            output = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used,memory.free",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
            ).strip()
            used, free = output.split(",")
            w.writerow(
                [datetime.datetime.now(datetime.timezone.utc).isoformat(), int(used), int(free)]
            )
            f.flush()
            time.sleep(5)
    except KeyboardInterrupt:
        print("Monitor stopped", flush=True)

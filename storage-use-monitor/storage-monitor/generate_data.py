"""Creates the synthetic usage history and a small demo folder (safe to re-run)."""
import os, time
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).parent / "data"


def make_history(days=180):
    rng = np.random.default_rng(42)
    change = rng.normal(0.9, 0.5, days)
    change[[40, 95, 150]] += [18, 25, 15]   # large downloads or backups
    change[120] -= 30                       # a cleanup
    pd.DataFrame({"date": pd.date_range(end=pd.Timestamp.today().normalize(), periods=days).date,
                  "used_gb": (220 + change.cumsum()).round(2),
                  "total_gb": 512}).to_csv(BASE / "sample_history.csv", index=False)


def make_folder():
    rng = np.random.default_rng(7)
    files = {"videos/holiday.mp4": 900, "videos/demo.mp4": 600, "photos/beach.jpg": 120,
             "photos/city.jpg": 90, "docs/report.pdf": 60, "docs/notes.txt": 4,
             "backups/old_backup.zip": 700, "datasets/sales.csv": 200}
    for name, kb in files.items():
        p = BASE / "demo_folder" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(rng.bytes(kb * 1024))
    for src, copy in [("photos/beach.jpg", "backups/beach_copy.jpg"),
                      ("docs/report.pdf", "docs/report_final.pdf")]:
        (BASE / "demo_folder" / copy).write_bytes((BASE / "demo_folder" / src).read_bytes())
    old = time.time() - 400 * 86400         # make one file look stale
    os.utime(BASE / "demo_folder" / "backups/old_backup.zip", (old, old))


if __name__ == "__main__":
    BASE.mkdir(exist_ok=True)
    make_history()
    make_folder()
    print("Sample data written to", BASE)

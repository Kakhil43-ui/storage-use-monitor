"""Core logic: disk stats, read-only folder scanning, duplicates, forecasting and anomalies."""
import hashlib, os, shutil, time
from datetime import date
from pathlib import Path

import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import TheilSenRegressor

COLUMNS = ["path", "name", "type", "bytes", "age_days"]


def disk_stats(path):
    """Total, used and free bytes of the drive that holds `path`."""
    return shutil.disk_usage(path)


def human(n):
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def scan(folder, limit=50_000):
    """Walk a folder and list its files. Symlinks and unreadable files are skipped."""
    rows, now = [], time.time()
    for root, _, files in os.walk(folder):
        for name in files:
            p = Path(root) / name
            try:
                if p.is_symlink():
                    continue
                s = p.stat()
            except OSError:
                continue
            rows.append((str(p), name, p.suffix.lower() or "(none)", s.st_size,
                         int((now - s.st_mtime) // 86400)))
            if len(rows) >= limit:
                return pd.DataFrame(rows, columns=COLUMNS)
    return pd.DataFrame(rows, columns=COLUMNS)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def duplicates(df):
    """Files with identical content. Only same-sized files are hashed, to save time."""
    cand = df[(df.bytes > 0) & df.duplicated("bytes", keep=False)].copy()
    hashes = []
    for p in cand.path:
        try:
            hashes.append(_sha256(p))
        except OSError:
            hashes.append(None)
    cand["hash"] = hashes
    cand = cand.dropna(subset=["hash"])
    return cand[cand.duplicated("hash", keep=False)].sort_values(["bytes", "hash"], ascending=False)


def record_snapshot(csv_path, path):
    """Save today's usage of a drive. A second reading on the same day replaces the first."""
    u = disk_stats(path)
    row = pd.DataFrame([{"date": date.today().isoformat(),
                         "used_gb": u.used / 1024**3, "total_gb": u.total / 1024**3}])
    if Path(csv_path).exists():
        old = pd.read_csv(csv_path)
        row = pd.concat([old[old.date != row.date[0]], row])
    row.to_csv(csv_path, index=False)


def forecast(hist, window=60):
    """Robust (Theil-Sen) trend over the last `window` days.
    Returns (GB per day, days until full or None if usage is not growing)."""
    recent = hist.tail(window)
    x = (recent.date - recent.date.iloc[0]).dt.days.to_frame()
    slope = TheilSenRegressor(random_state=0).fit(x, recent.used_gb).coef_[0]
    free = max(hist.total_gb.iloc[-1] - hist.used_gb.iloc[-1], 0)
    return slope, (free / slope if slope > 0.001 else None)


def anomalies(hist):
    """Unusual daily increases, found with an Isolation Forest."""
    d = hist.copy()
    days = d.date.diff().dt.days
    d["change_gb"] = d.used_gb.diff() / days
    d = d.dropna(subset=["change_gb"])
    if len(d) < 20:
        return d.iloc[0:0]
    flag = IsolationForest(contamination=0.04, random_state=0).fit_predict(d[["change_gb"]])
    spread = d.change_gb.std()
    return d[(flag == -1) & (d.change_gb > d.change_gb.median() + spread)]

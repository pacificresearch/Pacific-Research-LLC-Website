"""Zip jobs/data (DB snapshot + profile/config/answers/reports; no browser profiles, logs or materials) for off-box backup.

Andrew 12/04: the cloud container was replaced and jobs/data (never committed: PII) was lost. Every night the EOD run
calls this and uploads the zip to his private Google Drive folder "PRG job system backup (private)". To restore on a
fresh container: download the newest jobbot_data_<date>.zip from that folder and run
    python3 scripts/backup_data.py --restore <zip>
Usage: python3 scripts/backup_data.py [OUT_DIR]   -> prints the zip path and its sha256
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SKIP_DIRS = {"browser", "browser_oracle", "browser_probe", "logs", "materials", "backups"}  # backups = local pre-change snapshots (12/23 one is 830MB)


def backup(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"jobbot_data_{time.strftime('%Y%m%d')}.zip"
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "jobbot.sqlite"
        src = sqlite3.connect(DATA / "jobbot.sqlite")
        dst = sqlite3.connect(snap)
        src.backup(dst)  # consistent copy even if a run is active (WAL)
        dst.close()
        src.close()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snap, "data/jobbot.sqlite")
            for root, dirs, files in os.walk(DATA):
                # packet folders/zips are copies of materials (already emailed); they pushed the zip past
                # the Drive connector's ~7 MB upload limit on 12/10
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith("packets")]
                for f in files:
                    if f.startswith("jobbot.sqlite") or f.endswith(".zip"):
                        continue
                    p = Path(root) / f
                    z.write(p, p.relative_to(ROOT))
    return out


def restore(zip_path: Path) -> None:
    if (DATA / "jobbot.sqlite").exists() and (DATA / "profile.yaml").exists():
        sys.exit("refusing to overwrite an existing jobs/data; move it aside first")
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if not n.startswith("data/") or ".." in n:
                sys.exit(f"unexpected path in backup: {n}")
        z.extractall(ROOT)
    print(f"restored {zip_path} -> {DATA}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--restore":
        restore(Path(sys.argv[2]))
    else:
        p = backup(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "backups")
        print(p, hashlib.sha256(p.read_bytes()).hexdigest())

#!/usr/bin/env python3
"""Archive each release once, in the shared research-sources bucket, with a manifest.

  python3 scripts/archive_releases.py [--dry-run] [--only RELEASE_ID ...]

For every row of sources/releases.csv: take the file from `origin` (a local path,
a gs:// URI or the official URL), hash it, and copy it to
gs://avantifellows-research-sources/exam-releases/<exam>/<year>[_<tag>].<ext>.
An archive that already exists is never overwritten: if its sha256 differs from
the origin's, the script stops (a second, different copy of a release is a
finding, not something to paper over). Writes sources/manifest.csv (committed)
and the same file to exam-releases/MANIFEST.csv in the bucket.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import ARCHIVE_BUCKET, ARCHIVE_PREFIX, MANIFEST_CSV, manifest, releases

FIELDS = ["release_id", "archive_uri", "sha256", "bytes", "source_url", "release_date", "archived_on", "obtained_from"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gs(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["gcloud", "storage", *args], capture_output=True, text=True, check=check)


def fetch_origin(origin: str, tmp: Path) -> Path:
    if origin.startswith(("http://", "https://")):
        out = tmp / Path(origin).name
        subprocess.run(["curl", "-sSLf", "-A", "Mozilla/5.0", "-o", str(out), origin], check=True)
        return out
    if origin.startswith("gs://"):
        out = tmp / Path(origin).name
        gs("cp", origin, str(out))
        return out
    p = Path(os.path.expanduser(origin))
    if not p.exists():
        raise SystemExit(f"origin missing: {p}")
    return p


def obtained_from(origin: str) -> str:
    # Record where the copy came from without a person's home path.
    if origin.startswith(("gs://", "http://", "https://")):
        return origin
    return "Akshay's research library (Dropbox): " + origin.split("20 - Avanti Research & Data/", 1)[-1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    rels, man = releases(), manifest()
    with tempfile.TemporaryDirectory() as td:
        for rid, rel in rels.items():
            if a.only and rid not in a.only:
                continue
            src = fetch_origin(rel.origin, Path(td))
            digest = sha256(src)
            exists = gs("ls", rel.archive_uri, check=False).returncode == 0
            if exists:
                remote = Path(td) / f"remote_{rel.archive_name}"
                gs("cp", rel.archive_uri, str(remote))
                if sha256(remote) != digest:
                    raise SystemExit(f"{rid}: {rel.archive_uri} exists with a different sha256 than {rel.origin}")
                action = "exists"
            else:
                action = "[dry-run] upload" if a.dry_run else "uploaded"
                if not a.dry_run:
                    gs("cp", "--no-clobber", str(src), rel.archive_uri)
            prev = man.get(rid, {})
            man[rid] = {
                "release_id": rid, "archive_uri": rel.archive_uri, "sha256": digest, "bytes": src.stat().st_size,
                "source_url": rel.source_url, "release_date": rel.release_date,
                "archived_on": prev.get("archived_on") if prev.get("sha256") == digest else dt.date.today().isoformat(),
                "obtained_from": obtained_from(rel.origin),
            }
            print(f"  {action:>16}  {rid:<28} {digest[:12]}  {rel.archive_uri}")
    if a.dry_run:
        return
    rows = [man[k] for k in sorted(man)]
    with open(MANIFEST_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    gs("cp", str(MANIFEST_CSV), f"gs://{ARCHIVE_BUCKET}/{ARCHIVE_PREFIX}/MANIFEST.csv")
    print(f"✓ manifest: {len(rows)} releases → {MANIFEST_CSV.name} and gs://{ARCHIVE_BUCKET}/{ARCHIVE_PREFIX}/MANIFEST.csv")


if __name__ == "__main__":
    main()

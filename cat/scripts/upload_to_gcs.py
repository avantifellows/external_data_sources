#!/usr/bin/env python3
"""
Upload the CAT cut-off data to GCS.

  raw/       every archived document under raw/ (all IIM folders, cap/, cat/,
             the collector's MANIFEST.csv / GAPS.md / SAMPLE_TRANSCRIPTION.md and
             _parts/ search logs), same relative paths. The files the table cites
             are checked against their registered sha256 first.
  extracted/ the hand transcription and the independent second-pass extraction
             (data/*.csv, also in git)
  clean/     cat_fact_cutoffs.parquet (+ .csv) — what load_bq.py loads

Usage:
  python3 scripts/upload_to_gcs.py                # raw + extracted + clean
  python3 scripts/upload_to_gcs.py --clean-only
  python3 scripts/upload_to_gcs.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import mimetypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (GCS_BUCKET, GCS_PREFIX, RAW, RAW_EXTRAS, SECOND_PASS, SOURCES, TABLES,
                     TRANSCRIBED)


def plan(clean_only: bool) -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []
    if not clean_only:
        for s in SOURCES:
            p = RAW / s.path
            if not p.exists():
                raise SystemExit(f"missing raw file {p} (copy the archive into raw/ first)")
            if hashlib.sha256(p.read_bytes()).hexdigest() != s.sha256:
                raise SystemExit(f"sha256 mismatch: {p}")
        for x in RAW_EXTRAS:
            if not (RAW / x).exists():
                raise SystemExit(f"missing {RAW / x}")
        for p in sorted(RAW.rglob("*")):
            if p.is_file() and p.name != ".DS_Store":
                files.append((p, f"{GCS_PREFIX}/raw/{p.relative_to(RAW).as_posix()}"))
        files += [(f, f"{GCS_PREFIX}/extracted/{f.name}") for f in (TRANSCRIBED, SECOND_PASS)]
    for t in TABLES:
        files += [(t.local_path, t.gcs_path),
                  (t.local_path.with_suffix(".csv"), t.gcs_path.replace(".parquet", ".csv"))]
    return files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    files = plan(args.clean_only)
    bucket = None
    if not args.dry_run:
        from google.cloud import storage
        bucket = storage.Client().bucket(GCS_BUCKET)
    total = 0
    for local, dest in files:
        if not local.exists():
            raise SystemExit(f"missing {local} (run scripts/build_clean.py first)")
        total += local.stat().st_size
        if bucket:
            ctype = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
            bucket.blob(dest).upload_from_filename(str(local), content_type=ctype, timeout=900)
    print(f"{'[dry-run] ' if args.dry_run else ''}{len(files)} files, {total / 1e6:.1f} MB "
          f"-> gs://{GCS_BUCKET}/{GCS_PREFIX}/")
    print("✓ done.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Upload JAC Delhi cutoffs data to GCS.

Uploads (mirrors the jacchd/ convention):
  - Raw:   every OR-CR PDF in sources.PDFS, as downloaded
           gs://avantifellows-external-data/jacdelhi/raw/pdf/<year>_r<round>_<inst>.pdf
           (canonical copy; build_clean.py fetches from here when raw/ is empty)
  - Clean: the parsed fact -> parquet
           gs://avantifellows-external-data/jacdelhi/clean/jacdelhi_fact_cutoffs.parquet
           (this is what load_bq.py loads)

Run fetch_pdfs.py and build_clean.py first.

Usage:
  python3 -I scripts/upload_to_gcs.py                 # raw + clean
  python3 -I scripts/upload_to_gcs.py --raw-only
  python3 -I scripts/upload_to_gcs.py --clean-only
  python3 -I scripts/upload_to_gcs.py --dry-run       # show plan only
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import GCS_BUCKET, GCS_PREFIX, PDFS, TABLES


def upload_raw(client, dry_run: bool) -> None:
    print(f"Raw -> gs://{GCS_BUCKET}/{GCS_PREFIX}/raw/pdf/ ...")
    for p in PDFS:
        if not p.local_path.exists():
            raise SystemExit(f"missing raw PDF: {p.local_path}\nRun scripts/fetch_pdfs.py first.")
        msg = f"{p.name} ({p.local_path.stat().st_size / 1e3:.0f} KB) -> {p.gcs_uri}"
        if dry_run:
            print(f"  [dry-run] {msg}")
            continue
        client.bucket(GCS_BUCKET).blob(p.gcs_path).upload_from_filename(
            str(p.local_path), content_type="application/pdf")
        print(f"  ✓ {msg}")


def upload_clean(client, dry_run: bool) -> None:
    print(f"Clean -> gs://{GCS_BUCKET}/{GCS_PREFIX}/clean/ ...")
    for t in TABLES:
        if not t.local_path.exists():
            raise SystemExit(f"missing local parquet: {t.local_path}\nRun scripts/build_clean.py first.")
        msg = f"{t.parquet} ({t.local_path.stat().st_size / 1e6:.2f} MB) -> {t.gcs_uri}"
        if dry_run:
            print(f"  [dry-run] {msg}")
            continue
        client.bucket(GCS_BUCKET).blob(t.gcs_path).upload_from_filename(
            str(t.local_path), content_type="application/octet-stream")
        print(f"  ✓ {msg}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--raw-only", action="store_true", help="Upload only the raw PDFs")
    group.add_argument("--clean-only", action="store_true", help="Upload only the clean table")
    ap.add_argument("--dry-run", action="store_true", help="Print plan; don't upload")
    args = ap.parse_args()

    client = None
    if not args.dry_run:
        from google.cloud import storage

        client = storage.Client()

    if not args.clean_only:
        upload_raw(client, args.dry_run)
    if not args.raw_only:
        upload_clean(client, args.dry_run)
    print("✓ done.")


if __name__ == "__main__":
    main()

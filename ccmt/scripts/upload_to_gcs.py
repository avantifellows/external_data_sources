#!/usr/bin/env python3
"""
Upload CCMT data to GCS: every raw file in sources.RAW_FILES (the official
JSON / PDFs / HTML, verbatim) and the clean parquet.

  gs://avantifellows-external-data/ccmt/raw/<path>
  gs://avantifellows-external-data/ccmt/clean/ccmt_fact_cutoffs.parquet

Usage:
  python3 scripts/upload_to_gcs.py [--clean-only] [--dry-run]
"""
from __future__ import annotations

import argparse
import mimetypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import GCS_BUCKET, RAW_FILES, TABLES


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    bucket = None
    if not args.dry_run:
        from google.cloud import storage
        bucket = storage.Client().bucket(GCS_BUCKET)
    files = [] if args.clean_only else [(f.local_path, f.gcs_path) for f in RAW_FILES]
    files += [(t.local_path, t.gcs_path) for t in TABLES]
    for local, dest in files:
        if not local.exists():
            raise SystemExit(f"missing {local}")
        ctype = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
        print(f"  {local.name} -> gs://{GCS_BUCKET}/{dest}")
        if bucket:
            bucket.blob(dest).upload_from_filename(str(local), content_type=ctype, timeout=900)
    print("✓ done.")


if __name__ == "__main__":
    main()

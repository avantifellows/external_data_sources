#!/usr/bin/env python3
"""
Upload the coap pipeline to GCS: every raw document in sources.DOCS (the raw
artifacts, private bucket), the transcribed CSV(s), and the clean parquet.

  gs://avantifellows-external-data/coap/raw/<file>
  gs://avantifellows-external-data/coap/transcribed/<file>.csv
  gs://avantifellows-external-data/coap/clean/<table>.parquet

Usage:
  python3 scripts/upload_to_gcs.py [--clean-only] [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import DOCS, GCS_BUCKET, GCS_PREFIX, RAW, ROOT, TABLES

CTYPE = {".pdf": "application/pdf", ".html": "text/html", ".csv": "text/csv",
         ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from google.cloud import storage
    bucket = None if args.dry_run else storage.Client().bucket(GCS_BUCKET)
    files = []
    if not args.clean_only:
        files += [(RAW / d.file, f"{GCS_PREFIX}/raw/{d.file}") for d in DOCS]
        files += [(p, f"{GCS_PREFIX}/transcribed/{p.name}") for p in sorted((ROOT / "transcribed").glob("*.csv"))]
    files += [(t.local_path, t.gcs_path) for t in TABLES]
    for local, dest in files:
        if not local.exists():
            raise SystemExit(f"missing {local}")
        print(f"  {local.name} -> gs://{GCS_BUCKET}/{dest}")
        if bucket:
            bucket.blob(dest).upload_from_filename(str(local), content_type=CTYPE.get(local.suffix, "application/octet-stream"), timeout=900)
    print(f"done: {len(files)} files")


if __name__ == "__main__":
    main()

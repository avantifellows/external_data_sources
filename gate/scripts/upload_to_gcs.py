#!/usr/bin/env python3
"""
Upload GATE data to GCS: every raw source file (PDF / HTML, the brochures that
state the qualifying-mark formula, the intake MANIFEST.csv + GAPS.md) and the
clean parquet + csv.

Usage:
  python3 scripts/upload_to_gcs.py [--clean-only] [--dry-run]
"""
from __future__ import annotations

import argparse
import mimetypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import GCS_BUCKET, GCS_PREFIX, RAW, TABLES, raw_files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from google.cloud import storage
    bucket = None if args.dry_run else storage.Client().bucket(GCS_BUCKET)
    files = [] if args.clean_only else [(RAW / p, f"{GCS_PREFIX}/raw/{p}") for p in raw_files()]
    for t in TABLES:
        files += [(t.local_path, t.gcs_path),
                  (t.local_path.with_suffix(".csv"), t.gcs_path.replace(".parquet", ".csv"))]
    for local, dest in files:
        if not local.exists():
            raise SystemExit(f"missing {local}")
        ctype = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
        print(f"  {local.name} -> gs://{GCS_BUCKET}/{dest}")
        if bucket:
            bucket.blob(dest).upload_from_filename(str(local), content_type=ctype, timeout=900)
    print(f"✓ {len(files)} files.")


if __name__ == "__main__":
    main()

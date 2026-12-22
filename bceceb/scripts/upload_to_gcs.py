#!/usr/bin/env python3
"""
Upload BCECEB data to GCS.

  - Raw:   raw/pdf/*.pdf  -> gs://avantifellows-external-data/bceceb/raw/pdf/
           raw/docs/*.pdf -> gs://…/bceceb/raw/docs/   (prospectuses, seat matrices)
  - Clean: clean/bceceb_fact_cutoffs.parquet -> gs://…/bceceb/clean/

The OR-CR PDFs list ranks only (no names or roll numbers), so they are
public data; still staged in the private bucket, not git.

Usage:
  python3 scripts/upload_to_gcs.py                 # raw + clean
  python3 scripts/upload_to_gcs.py --clean-only
  python3 scripts/upload_to_gcs.py --dry-run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import GCS_BUCKET, GCS_PREFIX, RAW_DOCS, RAW_PDF, TABLES


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    from google.cloud import storage
    bucket = None if args.dry_run else storage.Client(project="avantifellows").bucket(GCS_BUCKET)

    uploads = []
    if not args.clean_only:
        for folder, sub in [(RAW_PDF, "raw/pdf"), (RAW_DOCS, "raw/docs")]:
            files = sorted(folder.glob("*.pdf"))
            if not files:
                raise SystemExit(f"nothing in {folder} — run fetch_pdfs.py")
            uploads += [(f, f"{GCS_PREFIX}/{sub}/{f.name}", "application/pdf") for f in files]
    for t in TABLES:
        if not t.local_path.exists():
            raise SystemExit(f"missing {t.local_path}; run build_clean.py")
        uploads.append((t.local_path, t.gcs_path, None))
    for src, dest, ctype in uploads:
        print(f"  {src.name} -> gs://{GCS_BUCKET}/{dest}")
        if bucket:
            bucket.blob(dest).upload_from_filename(str(src), content_type=ctype, timeout=900)
    print(f"✓ done ({len(uploads)} files).")


if __name__ == "__main__":
    main()

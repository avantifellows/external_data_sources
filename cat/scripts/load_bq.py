#!/usr/bin/env python3
"""
Load cat_fact_cutoffs from GCS parquet into BigQuery (WRITE_TRUNCATE; idempotent),
then print row counts per cycle as a post-load check.

Pre-req: scripts/build_clean.py + scripts/upload_to_gcs.py.

Usage:
  python3 scripts/load_bq.py
  python3 scripts/load_bq.py --dry-run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import BQ_LOCATION, BQ_PROJECT, TABLES

DESCRIPTION = ("IIMs' published minimum CAT percentiles (sectional VARC/DILR/QA and overall) to be "
               "considered for a PI shortlist, per admission cycle x IIM or joint process (CAP/JAP) x "
               "category, 2023-25 to 2027-29. Eligibility minimums, NOT closing percentiles of admits. "
               "Hand-transcribed from official IIM documents, independently re-extracted. "
               "Source: external_data_sources/cat/.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    t = TABLES[0]
    print(f"{t.gcs_uri} -> {t.bq_table_id}")
    if args.dry_run:
        return
    from google.cloud import bigquery
    client = bigquery.Client(project=BQ_PROJECT, location=BQ_LOCATION)
    job = client.load_table_from_uri(t.gcs_uri, t.bq_table_id, location=BQ_LOCATION,
                                     job_config=bigquery.LoadJobConfig(
                                         source_format=bigquery.SourceFormat.PARQUET,
                                         write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE))
    job.result()
    table = client.get_table(t.bq_table_id)
    table.description = DESCRIPTION
    client.update_table(table, ["description"])
    print(f"  loaded {table.num_rows:,} rows")
    q = f"SELECT admission_cycle, COUNT(*) n, COUNT(DISTINCT institute_code) inst FROM `{t.bq_table_id}` GROUP BY 1 ORDER BY 1"
    for r in client.query(q, location=BQ_LOCATION).result():
        print(f"  {r.admission_cycle}: {r.n} rows, {r.inst} institutes/joint tables")
    print("✓ done.")


if __name__ == "__main__":
    main()

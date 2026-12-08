"""
MHT-CET source configuration — single source of truth.

Every script in scripts/ reads its paths from here.

Source: Maharashtra State CET Cell CAP cutoff PDFs (2025-26 cycle), one portal
        per stream. fetch.py downloads them into raw/pdfs/<stream>/;
        parse_cap_pdfs.py and parse_arch_pdfs.py turn them into the raw
        per-stream CSVs below.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"      # gitignored — PDFs and the parsed per-stream CSVs
CLEAN = ROOT / "clean"  # gitignored — clean parquet written here

# One CSV per stream, each the "all colleges" closing-rank view (college_type is
# a column, not a filter — govt scope is a query, not a pipeline decision).
RAW_FILES = [
    "MH_engg_state_quota_closing_ranks_2025.csv",
    "MH_pharm_state_quota_closing_ranks_2025.csv",
    "MH_arch_state_quota_closing_ranks_2025.csv",
    "MH_bdesign_state_quota_closing_ranks_2025.csv",   # 4 private institutes
    # All India seats (parse_ai_pdfs.py): out-of-state candidates, ranked on a
    # separate All India merit list — rank_basis tells the two apart.
    "MH_engg_all_india_closing_ranks_2025.csv",
    "MH_pharm_all_india_closing_ranks_2025.csv",
    "MH_bdesign_all_india_closing_ranks_2025.csv",
]

# One row per printed cutoff cell (round, stage, merit number, bracketed
# figure) — what the closing-rank CSVs above are aggregated from. Staged with
# them so a closing rank can be traced to the cell that set it without
# re-parsing. Architecture has none: its allotment rows carry candidate names
# and are aggregated in memory, never written.
EXTRACTED_FILES = [
    "MH_engg_state_quota_all_stages_2025.csv",
    "MH_pharm_state_quota_all_stages_2025.csv",
    "MH_bdesign_state_quota_all_stages_2025.csv",
    "MH_engg_all_india_all_rounds_2025.csv",
    "MH_pharm_all_india_all_rounds_2025.csv",
    "MH_bdesign_all_india_all_rounds_2025.csv",
]

# The official CET Cell PDFs the CSVs above are parsed from — the auditable
# source of record. 257 files, ~96 MB, under raw/pdfs/<stream>/. Architecture is
# 234 of them because that portal publishes one PDF per institute per round
# rather than one consolidated file. Staged to GCS (never git) so any number in
# the fact table can be traced back to the page it came from.
RAW_PDF_DIR = RAW / "pdfs"
RAW_PDF_STREAMS = ["engineering", "pharmacy", "architecture", "bdesign"]

# ─── GCS ────────────────────────────────────────────────────────────────────
GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "mhtcet"   # gs://{bucket}/{prefix}/clean/*.parquet

# ─── BigQuery ───────────────────────────────────────────────────────────────
BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"   # asia-south1
BQ_LOCATION = "asia-south1"


# ─── Table registry ─────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Table:
    bq_name: str
    parquet: str
    clustering_fields: list[str] = field(default_factory=list)

    @property
    def gcs_uri(self) -> str:
        return f"gs://{GCS_BUCKET}/{GCS_PREFIX}/clean/{self.parquet}"

    @property
    def bq_table_id(self) -> str:
        return f"{BQ_PROJECT}.{BQ_DATASET}.{self.bq_name}"

    @property
    def local_path(self) -> Path:
        return CLEAN / self.parquet


TABLES: list[Table] = [
    Table(
        bq_name="mhtcet_fact_cutoffs",
        parquet="mhtcet_fact_cutoffs.parquet",
        # Query-oriented: almost every question filters stream first, then the
        # candidate's category and the quota pool, then narrows to a college.
        clustering_fields=["year", "stream", "category", "college_code"],
    ),
]

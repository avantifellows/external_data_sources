"""
IPM (IIMs' 5-year Integrated Programme in Management) cut-offs — source
configuration, the single source of truth.

Three admission tests, three different kinds of "cut-off":
- IPMAT Indore (IIM Indore): an RTI summary per batch — category x section
  minimum RAW marks for the personal-interview eligible pool, plus the
  lowest / highest Aptitude Test Score (ATS, a 0-100 score min-max
  normalised within that year's pool) among those who cleared them.
- IPMAT Rohtak (IIM Rohtak): a one-page summary per year — one overall RAW
  mark minimum per category for the PI shortlist (test of 120 MCQ, +4/-1,
  max 480). No sectional cut-offs.
- JIPMAT (NTA; IIM Bodh Gaya's own result summaries): sectional cut-offs
  (QA / DI / VA) for the Type III pool and total-score cut-offs for Type I
  (offer) and Type II (waitlist), split from 2025 into gender-neutral vs
  supernumerary-girls seats. Units change: 2025 sectional + overall values
  are PERCENTILES; 2023, 2024 and 2026 sectional values are raw section
  scores; total-score cut-offs are raw JIPMAT totals (out of 400).

Every document the build reads is listed in DOCS with its official URL, any
archive.org copy, and how it was obtained. raw/ mirrors the intake folder
(~/futures-data/ipm/raw, with MANIFEST.csv and GAPS.md) and is staged whole:

    gs://avantifellows-external-data/ipm/raw/<same relative path>
    gs://avantifellows-external-data/ipm/clean/ipm_fact_cutoffs.parquet

Not loaded (see README "Gaps"): Indore 2022 + 2024 RTI sheets (removed, never
archived), Rohtak 2022 (not found), IIM Jammu JIPMAT (publishes no cut-offs),
the other IIMs that admit on IPMAT scores.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
TRANSCRIBED = ROOT / "transcribed" / "indore_rohtak_cutoffs_transcribed.csv"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "ipm"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"


@dataclass(frozen=True)
class Doc:
    institute_name: str
    exam: str
    year: int
    batch: str
    file: str                  # raw/ relative path
    source_url: str            # official URL
    source_kind: str           # 'official' | 'wayback'
    archive_url: str | None = None


DOCS = [
    Doc("IIM Indore", "IPMAT Indore", 2023, "2023-28", "iim-indore/wayback/RTI-Information_IPM2023.pdf",
        "https://www.iimidr.ac.in/wp-content/uploads/RTI-Information_IPM2023.pdf", "wayback",
        "https://web.archive.org/web/20230724010657/https://www.iimidr.ac.in/wp-content/uploads/RTI-Information_IPM2023.pdf"),
    Doc("IIM Indore", "IPMAT Indore", 2025, "2025-30", "iim-indore/wayback/RTI-Information-IPM-IPM-2025-30-Batch.pdf",
        "https://iimidr.ac.in/wp-content/uploads/2025/06/RTI-Information-IPM-IPM-2025-30-Batch.pdf", "wayback",
        "https://web.archive.org/web/20260204145924/https://iimidr.ac.in/wp-content/uploads/2025/06/RTI-Information-IPM-IPM-2025-30-Batch.pdf"),
    Doc("IIM Indore", "IPMAT Indore", 2026, "2026-31", "iim-indore/RTI-Information-2026-31.pdf",
        "https://iimidr.ac.in/wp-content/uploads/2026/05/RTI-Information-2026-31.pdf", "official"),
    Doc("IIM Rohtak", "IPMAT Rohtak", 2023, "2023-28", "iim-rohtak/IPMAT_2023_summary.pdf",
        "https://www.iimrohtak.ac.in/assets/images/IPMAT%202023%20summary.pdf", "official"),
    Doc("IIM Rohtak", "IPMAT Rohtak", 2024, "2024-29", "iim-rohtak/IPMAT_2024_Summary.pdf",
        "https://www.iimrohtak.ac.in/assets/images/IPMAT%202024%20Summary.pdf", "official"),
    Doc("IIM Rohtak", "IPMAT Rohtak", 2025, "2025-30", "iim-rohtak/IPMAT_2025_Summary.pdf",
        "https://www.iimrohtak.ac.in/assets/images/IPMAT%202025%20Summary.pdf", "official"),
    Doc("IIM Rohtak", "IPMAT Rohtak", 2026, "2026-31", "iim-rohtak/IPMAT_2026_Summary.pdf",
        "https://www.iimrohtak.ac.in/assets/images/IPMAT%202026%20Summary.pdf", "official"),
    Doc("IIM Bodh Gaya", "JIPMAT", 2023, "2023-28", "iim-bodhgaya/IIMBG_IPM_Web_2023-06-26.pdf",
        "https://iimbg.ac.in/wp-content/uploads/2026/04/IIMBG_IPM_Web_2023-06-26.pdf", "official"),
    Doc("IIM Bodh Gaya", "JIPMAT", 2024, "2024-29", "iim-bodhgaya/IIMBG_IPM_Web_2024-07-22.pdf",
        "https://iimbg.ac.in/wp-content/uploads/2026/04/IIMBG_IPM_Web_2024-07-22.pdf", "official"),
    Doc("IIM Bodh Gaya", "JIPMAT", 2025, "2025-30", "iim-bodhgaya/IPM_2025_Result-Summary_First_Anouncement.pdf",
        "https://iimbg.ac.in/wp-content/uploads/2026/04/IPM_2025_Result-Summary_First_Anouncement.pdf", "official"),
    Doc("IIM Bodh Gaya", "JIPMAT", 2026, "2026-31", "iim-bodhgaya/IPM_2026_Result-Summary_First_Anouncement_Updated.pdf",
        "https://iimbg.ac.in/wp-content/uploads/2026/07/IPM_2026_Result-Summary_First_Anouncement_Updated.pdf", "official"),
]

# Test maxima used for `out_of`. Rohtak: 120 MCQ x 4 = 480, from the 2026
# admission page (iim-rohtak/ipm-admission_2026-12-10.html); earlier years'
# pages were not archived, so 2023-2025 assume the same pattern.
# JIPMAT: QA 33 / DI-LR 33 / VA 34 questions x 4 = 132 / 132 / 136, total
# 400, from the JIPMAT 2026 Information Bulletin (nta-jipmat/); the 2023-24
# score distributions in the Bodh Gaya summaries top out at exactly 132 (QA)
# and 136 (VA), consistent with the same pattern. Indore never states its
# section maxima, so its sectional rows have no out_of.
ROHTAK_MAX = 480.0
JIPMAT_MAX = {"quant": 132.0, "di_lr": 132.0, "verbal": 136.0, "overall": 400.0}


@dataclass(frozen=True)
class Table:
    bq_name: str
    parquet: str
    grain: tuple[str, ...]

    @property
    def gcs_path(self) -> str:
        return f"{GCS_PREFIX}/clean/{self.parquet}"

    @property
    def gcs_uri(self) -> str:
        return f"gs://{GCS_BUCKET}/{self.gcs_path}"

    @property
    def local_path(self) -> Path:
        return CLEAN / self.parquet

    @property
    def bq_table_id(self) -> str:
        return f"{BQ_PROJECT}.{BQ_DATASET}.{self.bq_name}"


TABLES = [
    Table("ipm_fact_cutoffs", "ipm_fact_cutoffs.parquet",
          ("exam", "year", "stage", "category_raw", "pool", "section")),
]


def raw_files() -> list[str]:
    """Every raw/ relative path to stage — the whole intake folder."""
    return sorted(str(p.relative_to(RAW)) for p in RAW.rglob("*") if p.is_file() and p.name != ".DS_Store")

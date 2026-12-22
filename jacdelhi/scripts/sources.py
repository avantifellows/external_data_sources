"""
JAC Delhi cutoffs source configuration — the single source of truth.

Source: the Joint Admission Counselling, Delhi (jacdelhi.admissions.nic.in)
admits to B.Tech / B.Arch / B.Des at five Delhi institutes — DTU, NSUT,
IGDTUW, IIIT-Delhi and DSEU — on JEE Main rank. After each round it posts
one opening/closing-rank PDF per institute on its OR-CR page
(https://jacdelhi.admissions.nic.in/or-cr/), split by region (Delhi /
Outside Delhi) and category.

PDFS below is that page's list of round-wise cut-off PDFs for 2024-2026,
as published on 2026-12-23. Only the official site is used:
  - 2024: Rounds 1-5, all five institutes.
  - 2025: Rounds 1-5 for DTU, NSUT, IGDTUW, IIITD. No DSEU PDF is posted
          for 2025 (not on OR-CR, notices or archive). NSUT Round 1 has an
          original and a '(Revised)' PDF; the revised one is used.
  - 2026: Rounds 1-4, all five institutes (no Round 5; the spot rounds
          that followed post only vacancies, not ranks).

GCS is the canonical raw source — build_clean.py fetches a PDF from GCS when
the local copy is missing; local raw/ is only a cache. fetch_pdfs.py pulls
them from the site.

GCS layout:
    gs://avantifellows-external-data/jacdelhi/raw/pdf/<year>_r<round>_<inst>[_revised].pdf
    gs://avantifellows-external-data/jacdelhi/clean/<table>.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
RAW_PDF = RAW / "pdf"
CLEAN = ROOT / "clean"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "jacdelhi"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

ORCR_PAGE = "https://jacdelhi.admissions.nic.in/or-cr/"


@dataclass(frozen=True)
class Pdf:
    year: int
    round: int
    institute: str  # short code as in the OR-CR title: DTU, NSUT, IGDTUW, IIITD, DSEU
    url: str
    revised: bool = False

    @property
    def name(self) -> str:
        suffix = "_revised" if self.revised else ""
        return f"{self.year}_r{self.round}_{self.institute.lower()}{suffix}.pdf"

    @property
    def local_path(self) -> Path:
        return RAW_PDF / self.name

    @property
    def gcs_path(self) -> str:
        return f"{GCS_PREFIX}/raw/pdf/{self.name}"

    @property
    def gcs_uri(self) -> str:
        return f"gs://{GCS_BUCKET}/{self.gcs_path}"


PDFS = [
    Pdf(2024, 1, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/06/2024063015.pdf"),
    Pdf(2024, 1, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/06/2024063058.pdf"),
    Pdf(2024, 1, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/06/2024063015-1.pdf"),
    Pdf(2024, 1, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/06/2024063095.pdf"),
    Pdf(2024, 1, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/06/2024063054.pdf"),
    Pdf(2024, 2, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024070949.pdf"),
    Pdf(2024, 2, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024070811.pdf"),
    Pdf(2024, 2, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024070834.pdf"),
    Pdf(2024, 2, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024070838.pdf"),
    Pdf(2024, 2, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024070810.pdf"),
    Pdf(2024, 3, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071336.pdf"),
    Pdf(2024, 3, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071737.pdf"),
    Pdf(2024, 3, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071374.pdf"),
    Pdf(2024, 3, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071379.pdf"),
    Pdf(2024, 3, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071520.pdf"),
    Pdf(2024, 4, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071839.pdf"),
    Pdf(2024, 4, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071760.pdf"),
    Pdf(2024, 4, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071811.pdf"),
    Pdf(2024, 4, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071818.pdf"),
    Pdf(2024, 4, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024071840.pdf"),
    Pdf(2024, 5, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024072556.pdf"),
    Pdf(2024, 5, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024072561.pdf"),
    Pdf(2024, 5, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024072513.pdf"),
    Pdf(2024, 5, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024072537.pdf"),
    Pdf(2024, 5, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2024/07/2024072557.pdf"),
    Pdf(2025, 1, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025061742.pdf"),
    Pdf(2025, 1, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025061782.pdf"),
    Pdf(2025, 1, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025061854.pdf"),
    Pdf(2025, 1, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025061795.pdf"),
    Pdf(2025, 1, "NSUT", revised=True,
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025062594.pdf"),
    Pdf(2025, 2, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025062618.pdf"),
    Pdf(2025, 2, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025062671.pdf"),
    Pdf(2025, 2, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025062684.pdf"),
    Pdf(2025, 2, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025062648.pdf"),
    Pdf(2025, 3, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025063027.pdf"),
    Pdf(2025, 3, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025063074.pdf"),
    Pdf(2025, 3, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025070153.pdf"),
    Pdf(2025, 3, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/06/2025063036.pdf"),
    Pdf(2025, 4, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025070912.pdf"),
    Pdf(2025, 4, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025070990.pdf"),
    Pdf(2025, 4, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025070935.pdf"),
    Pdf(2025, 4, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025070997.pdf"),
    Pdf(2025, 5, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025071619.pdf"),
    Pdf(2025, 5, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025071699.pdf"),
    Pdf(2025, 5, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/202605271945788494.pdf"),
    Pdf(2025, 5, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2025/07/2025071627.pdf"),
    Pdf(2026, 1, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/06/20260617850895539.pdf"),
    Pdf(2026, 1, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/06/202606172143622056.pdf"),
    Pdf(2026, 1, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/06/202606181840071240.pdf"),
    Pdf(2026, 1, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/06/20260617929808660.pdf"),
    Pdf(2026, 1, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/06/20260617545513258.pdf"),
    Pdf(2026, 2, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607021801581511.pdf"),
    Pdf(2026, 2, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607021961586254.pdf"),
    Pdf(2026, 2, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607021225577462.pdf"),
    Pdf(2026, 2, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/20260702737623821.pdf"),
    Pdf(2026, 2, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607021272551822.pdf"),
    Pdf(2026, 3, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607091346327747.pdf"),
    Pdf(2026, 3, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607091707226292.pdf"),
    Pdf(2026, 3, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607091316184882.pdf"),
    Pdf(2026, 3, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607091962797998.pdf"),
    Pdf(2026, 3, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607091516947066.pdf"),
    Pdf(2026, 4, "DSEU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/20260715819491161.pdf"),
    Pdf(2026, 4, "DTU",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/20260715952726882.pdf"),
    Pdf(2026, 4, "IGDTUW",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/20260715741279300.pdf"),
    Pdf(2026, 4, "IIITD",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607161964653245.pdf"),
    Pdf(2026, 4, "NSUT",
        url="https://cdnbbsr.s3waas.gov.in/s3e45823afe1e5120cec11fc4c379a0c67/uploads/2026/07/202607151464672174.pdf"),
]

# A '(Revised)' PDF replaces the original for the same (year, round, institute).
SUPERSEDED = {(p.year, p.round, p.institute) for p in PDFS if p.revised}
PARSED_PDFS = [p for p in PDFS
               if p.revised or (p.year, p.round, p.institute) not in SUPERSEDED]


@dataclass(frozen=True)
class Table:
    bq_name: str
    parquet: str
    grain: str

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
    Table("jacdelhi_fact_cutoffs", "jacdelhi_fact_cutoffs.parquet",
          "(year, round, institute_short, programme_raw, quota, category_raw)"),
]

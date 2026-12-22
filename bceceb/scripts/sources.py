"""
BCECEB (Bihar Combined Entrance Competitive Examination Board) opening /
closing rank PDFs — source configuration, the single source of truth.

BCECEB runs several counsellings and publishes, per round, one PDF of
opening and closing ranks per institute x course x [seat type] x category:

  UGEAC         B.Tech at Bihar's government engineering colleges, on the
                JEE (Main) rank list re-ranked among UGEAC applicants
                ("UGEAC state merit rank").
  BCECE-PCM     the seats UGEAC leaves vacant, filled from BCECE's own exam,
                PCM / PCM-of-PCMB group merit list ("BCECE[ENGINEERING]").
  BCECE-JOINT   B.Sc. Nursing, B.Pharm, physiotherapy / paramedical degrees,
                half the B.Sc. Agriculture / Horticulture / Forestry seats —
                BCECE's PCB list or its joint PCM/PCB list, by course.
  BCECE-AGRI    the other half of the agriculture seats, BCECE Agriculture
                group merit list.
Not here: medical (UGMAC: MBBS / BDS / B.V.Sc.), loaded with the NEET
sources; DCECE paramedical diplomas (PM: ANM, GNM, D.Pharm ...; PMM:
matric-level dresser) — same PDF layout, but the PM lists name ~800
private nursing schools, spelled differently every year (see README).

Files live at https://bceceboard.bihar.gov.in/pdf_Web/<name>. Several are
not linked from the site any more (2024, 2025 rounds); they were found by
name. A revised file replaces the original: REV_UGEAC2024_SOCRANK over
UGEAC2024_SOCRANK, REV_PCM26_OCR_R3 over PCM26_OCR_R3 (both kept in raw/,
not loaded).

GCS layout:
    gs://avantifellows-external-data/bceceb/raw/pdf/<name>.pdf
    gs://avantifellows-external-data/bceceb/raw/docs/<prospectus>.pdf
    gs://avantifellows-external-data/bceceb/clean/bceceb_fact_cutoffs.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
RAW_PDF = RAW / "pdf"
RAW_DOCS = RAW / "docs"
CLEAN = ROOT / "clean"
CODEMAPS = ROOT / "codemaps"

BASE_URL = "https://bceceboard.bihar.gov.in"
GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "bceceb"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

# counselling -> the merit list its ranks come from (course-level overrides
# for BCECE-JOINT live in build_clean.JOINT_LIST)
RANK_BASIS = {
    "UGEAC": "UGEAC state merit rank",
    "BCECE-PCM": "BCECE PCM group rank",
    "BCECE-AGRI": "BCECE Agriculture group rank",
}


@dataclass(frozen=True)
class Pdf:
    name: str
    year: int
    counselling: str
    round_no: int        # 1, 2, 3 (3 = mop-up)
    round: str           # canonical label
    loaded: bool = True  # False: superseded by a revised file

    @property
    def url(self) -> str:
        return f"{BASE_URL}/pdf_Web/{self.name}"

    @property
    def path(self) -> Path:
        return RAW_PDF / self.name


# "Rounds 1+2 (combined)": the file's opening is the lowest and closing the
# highest rank over both rounds (checked against round 1 in build_clean).
R1, R2, MOP = "Round 1", "Rounds 1+2 (combined)", "Mop-up round"
R2ONLY = "Round 2"

PDFS = [
    # UGEAC (B.Tech on JEE Main)
    Pdf("UGEAC2024_FOCRANK.pdf", 2024, "UGEAC", 1, R1),
    Pdf("UGEAC2024_SOCRANK.pdf", 2024, "UGEAC", 2, R2, loaded=False),
    Pdf("REV_UGEAC2024_SOCRANK.pdf", 2024, "UGEAC", 2, R2),
    Pdf("UGEAC2025_FCOFF.pdf", 2025, "UGEAC", 1, R1),
    Pdf("UGEAC2025_SCOFF.pdf", 2025, "UGEAC", 2, R2),
    Pdf("UGEAC26_OCR_R1.pdf", 2026, "UGEAC", 1, R1),
    Pdf("UGEAC26_OCR_R2.pdf", 2026, "UGEAC", 2, R2),
    # BCECE PCM group: B.Tech seats left after UGEAC
    Pdf("BC_ENG25_FCOFF.pdf", 2025, "BCECE-PCM", 1, R1),
    Pdf("BC_ENG25_SCOFF.pdf", 2025, "BCECE-PCM", 2, R2),
    Pdf("PCM26_OCR_R1.pdf", 2026, "BCECE-PCM", 1, R1),
    # titled "Combined First and Second Round" but holds round 2 alone: 770
    # of round 1's 2,113 cells are absent and openings rise (build_clean
    # checks every "combined" file really is cumulative)
    Pdf("PCM26_OCR_R2.pdf", 2026, "BCECE-PCM", 2, R2ONLY),
    Pdf("PCM26_OCR_R3.pdf", 2026, "BCECE-PCM", 3, MOP, loaded=False),
    Pdf("REV_PCM26_OCR_R3.pdf", 2026, "BCECE-PCM", 3, MOP),
    # BCECE Joint (PCM / PCB / PCMB) and Agriculture
    Pdf("BC_JT26_OCR_R1.pdf", 2026, "BCECE-JOINT", 1, R1),
    Pdf("BC_JT26_OCR_R2.pdf", 2026, "BCECE-JOINT", 2, R2),
    Pdf("BC_JT26_OCR_R3.pdf", 2026, "BCECE-JOINT", 3, MOP),
    Pdf("BC_AGR25_FCOFF.pdf", 2025, "BCECE-AGRI", 1, R1),
    Pdf("BC_AGR26_OCR_R1.pdf", 2026, "BCECE-AGRI", 1, R1),
    Pdf("BC_AGR26_OCR_R2.pdf", 2026, "BCECE-AGRI", 2, R2),
    Pdf("BC_AGR26_OCR_R3.pdf", 2026, "BCECE-AGRI", 3, MOP),
]

# Prospectuses and seat matrices: the category / quota / merit-list rules
# quoted in the README come from these. pdf_Pros / pdf_Seat paths.
DOCS = [
    "pdf_Pros/PROS_UGEAC26.pdf", "pdf_Pros/PROS_UGEAC25.pdf",
    "pdf_Pros/PROS_BC26.pdf", "pdf_Pros/PROS_BC25.pdf",
    "pdf_Seat/UGEAC26_SM.pdf", "pdf_Seat/BC_PCM26_SM.pdf", "pdf_Seat/BC_PCM26_SM_R3.pdf",
    "pdf_Seat/BC_JT26_SM.pdf", "pdf_Seat/BC_JT26_SM_R3.pdf",
    "pdf_Seat/BC_AGR26_SM.pdf", "pdf_Seat/BC_AGR26_SM_R3.pdf",
]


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
    Table("bceceb_fact_cutoffs", "bceceb_fact_cutoffs.parquet",
          "(source_file, row_no); cell key (source_file, institute_raw, course_raw, seat_type, category_raw) bar 8 rows printed twice"),
]

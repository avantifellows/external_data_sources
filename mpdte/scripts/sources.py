"""
MP DTE (Directorate of Technical Education, Madhya Pradesh) B.E./B.Tech
opening / closing ranks — source configuration, the single source of truth.

Source: DTE MP's online counselling portal (dte.mponline.gov.in), "Cut-Off
List" -> B.Tech -> year. One text PDF per round and year:

    RF  first round                  (JEE Main common merit rank)
    FU  first round upgrade          (JEE Main common merit rank)
    SR  second round                 (JEE Main common merit rank)
    TR  qualifying (exam) round      (Class 12 marks: DTE's qualifying-exam merit rank)
    SL  internal branch change       (already-admitted students sliding within their institute)

Every PDF is opening rank, closing rank and seats allotted per institute x
branch x (fee-waiver seat) x allotted category x domicile.

GCS layout:
    gs://avantifellows-external-data/mpdte/raw/BE_<code>_<year>.pdf
    gs://avantifellows-external-data/mpdte/clean/<table>.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
CODEMAPS = ROOT / "codemaps"

LIST_PAGE = "https://dte.mponline.gov.in/Portal/Services/OnlineCounselling/NW/Utilities/Citizen/CutOffList.aspx"
PDF_URL = ("https://dte.mponline.gov.in/Portal/Services/OnlineCounselling/NW/Utilities/"
           "InitailizeCommonView.aspx?UserType=C&src=/Quick%20Links/OnlineCounselling/"
           "{year}/OPCL/BE/BE_{code}_{year}.pdf")

YEARS = (2024, 2025, 2026)

# code -> (round as printed in the title, round_order, phrase the title must carry)
ROUNDS = {
    "RF": ("First Round", 1, "FIRST ROUND"),
    "FU": ("First Round Upgrade", 2, "FIRST ROUND UPGRADE"),
    "SR": ("Second Round", 3, "SECOND ROUND"),
    "TR": ("Qualifying Round", 4, "QUALIFYING ROUND"),
    "SL": ("Internal Branch Change", 5, "INTERNAL BRANCH CHANGE"),
}

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "mpdte"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"


@dataclass(frozen=True)
class RawFile:
    year: int
    code: str

    @property
    def name(self) -> str:
        return f"BE_{self.code}_{self.year}.pdf"

    @property
    def url(self) -> str:
        return PDF_URL.format(year=self.year, code=self.code)

    @property
    def local_path(self) -> Path:
        return RAW / self.name

    @property
    def gcs_path(self) -> str:
        return f"{GCS_PREFIX}/raw/{self.name}"


RAW_FILES = [RawFile(y, c) for y in YEARS for c in ROUNDS]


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
    Table("mpdte_fact_cutoffs", "mpdte_fact_cutoffs.parquet",
          "(year, round_code, institute_raw, branch_code, tfw, exam, eligible_category_raw, category_raw, domicile_raw, remarks, note)"),
]

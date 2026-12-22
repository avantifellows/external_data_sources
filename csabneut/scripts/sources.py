"""
CSAB-NEUT opening / closing ranks — source configuration, the single source
of truth.

CSAB-NEUT (Central Seat Allocation Board for North Eastern States and Union
Territories) allots the Government of India's reserved seats in engineering /
architecture colleges across India (state government and aided colleges such
as Jadavpur, Walchand Sangli, PSG Coimbatore, CET Trivandrum, plus NERIST
Itanagar) to residents of the 8 North-Eastern states and 5 UTs (Andaman &
Nicobar, Dadra & Nagar Haveli, Daman & Diu, Lakshadweep, Ladakh). Each seat
belongs to one home state / UT. Allotment is on the JEE Main CRL (Paper 1 for
B.E./B.Tech, Paper 2 for B.Arch); pharmacy seats go on Class XII % and are not
loaded here.

NIC publishes one OR-CR report per year (every round in one table), linked
from https://csab.nic.in/csab-neut/. Like other NIC reports it only opens when
followed from the portal (session cookie + Referer). 2026: no OR-CR report
published (checked 2026-12-23; only round-wise allotment notices and a list
of admitted candidates without ranks).

GCS layout:
    gs://avantifellows-external-data/csabneut/raw/<raw_name>.html
    gs://avantifellows-external-data/csabneut/clean/<table>.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "csabneut"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

PORTAL = "https://csab.nic.in/csab-neut/"


@dataclass(frozen=True)
class Report:
    year: int
    title: str       # link text on the portal, exactly

    @property
    def raw_name(self) -> str:
        return f"csabneut_engg_arch_{self.year}.html"


REPORTS = [
    Report(y, f"CSAB-NEUT Engineering & Architecture Counselling {y} Opening and Closing Rank")
    for y in (2025, 2024)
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
    Table("csabneut_fact_cutoffs", "csabneut_fact_cutoffs.parquet",
          "(year, round, institute, programme, home_state, category_raw, seat_gender)"),
]

"""
Entrance-exam participation by gender — source configuration.

Every figure in the table is a number printed in an official release (press
release, result notice, or the JEE (Advanced) Joint Implementation Committee
report). Each release is archived once, in the research-sources bucket shared
by every Avanti analysis:

    gs://avantifellows-research-sources/exam-releases/<exam>/<year>[_<tag>].<ext>
    gs://avantifellows-research-sources/exam-releases/MANIFEST.csv

and the numbers read from it are transcribed, one row per printed number, in
sources/figures/<exam>.csv. build_clean.py re-reads each archived file and
checks every transcribed number against the page it came from.

Clean parquet + BigQuery follow the repo convention:
    gs://avantifellows-external-data/exams/clean/exams_fact_participation.parquet
    avantifellows.external_data_sources.exams_fact_participation
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources"
FIGURES = SOURCES / "figures"
RELEASES_CSV = SOURCES / "releases.csv"
MANIFEST_CSV = SOURCES / "manifest.csv"
COVERAGE_CSV = SOURCES / "coverage.csv"   # per release x year x stage: is gender printed?
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"

ARCHIVE_BUCKET = "avantifellows-research-sources"
ARCHIVE_PREFIX = "exam-releases"
GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "exams"
BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

# exam code -> display name. A new exam (a state CET, a recruitment exam) is a
# new row here plus a sources/figures/<exam>.csv.
EXAMS = {
    "jee_main": "JEE (Main)",
    "jee_advanced": "JEE (Advanced)",
    "neet_ug": "NEET (UG)",
    "cuet_ug": "CUET (UG)",
    "mhtcet": "MHT-CET (Maharashtra)",
    "mh_nursing_cet": "MH-Nursing CET (Maharashtra)",
}

STAGES = ("registered", "appeared", "qualified")
GENDERS = ("Female", "Male", "Third gender", "All")
GENDER_PARTS = ("Female", "Male", "Third gender")
# Pages of text PDFs whose table is an embedded image: OCR'd for the page check.
IMAGE_PAGES = {("jee_advanced_2024", 14), ("jee_advanced_2024", 16)}   # 4.2 summary; 6.1 qualified by relaxation

PCT_BASES = ("", "share_of_stage_total", "share_of_stage_total_lower_bound", "rate_of_appeared_same_gender")


@dataclass(frozen=True)
class Release:
    release_id: str
    exam: str
    exam_year: int
    issuing_body: str
    title: str
    release_date: str
    source_url: str
    origin: str           # where the file was first obtained (local path or gs://); used only by archive_releases.py
    ext: str
    scanned: bool         # no text layer: pages are OCR'd for the number check

    @property
    def archive_name(self) -> str:
        return f"{self.release_id[len(self.exam) + 1:]}.{self.ext}"

    @property
    def archive_path(self) -> str:
        return f"{ARCHIVE_PREFIX}/{self.exam}/{self.archive_name}"

    @property
    def archive_uri(self) -> str:
        return f"gs://{ARCHIVE_BUCKET}/{self.archive_path}"

    @property
    def local_path(self) -> Path:
        return RAW / self.exam / self.archive_name


def releases() -> dict[str, Release]:
    out = {}
    with open(RELEASES_CSV, newline="") as f:
        for r in csv.DictReader(f):
            rel = Release(r["release_id"], r["exam"], int(r["exam_year"]), r["issuing_body"], r["title"],
                          r["release_date"], r["source_url"], r["origin"], r["ext"], r["scanned"] == "1")
            if rel.exam not in EXAMS:
                raise ValueError(f"{rel.release_id}: unknown exam {rel.exam!r} (add it to EXAMS)")
            if not rel.release_id.startswith(f"{rel.exam}_{rel.exam_year}"):
                raise ValueError(f"{rel.release_id}: release_id must be <exam>_<year>[_<tag>]")
            if rel.release_id in out:
                raise ValueError(f"duplicate release_id {rel.release_id}")
            out[rel.release_id] = rel
    return out


def manifest() -> dict[str, dict]:
    if not MANIFEST_CSV.exists():
        return {}
    with open(MANIFEST_CSV, newline="") as f:
        return {r["release_id"]: r for r in csv.DictReader(f)}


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


TABLES = [Table("exams_fact_participation", "exams_fact_participation.parquet",
                "(release_id, source_table, exam_year, session, paper, stage, merit_list, gender, category, mode, pct_basis)")]

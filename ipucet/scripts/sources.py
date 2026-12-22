"""
GGSIPU (Guru Gobind Singh Indraprastha University, Delhi) B.Tech counselling
cut-off reports — source configuration, the single source of truth.

GGSIPU admits to B.Tech (CET code 131) at its own university schools
(USICT, USAR, USCT, USBAS) and its affiliated colleges on the JEE Main CRL
rank, in online rounds run on NIC's counselling system. After each round it
publishes a "Cut Off Report": min / max rank allotted per institute x
programme x category code (Delhi / outside-Delhi / all-India), as a PDF on
the counselling portal (ipu.admissions.nic.in, files on cdnbbsr.s3waas.gov.in)
and mostly also on ipu.ac.in.

Reports with a text layer are parsed. Three are page scans with no text
(2024 Round 3, 2025 Rounds 2 and 3): they are fetched and archived to GCS
raw/ but NOT parsed (parse=False) — reading a dense, rotated grid of 6-7
digit ranks off a scan can't be verified to our standard.

GCS layout:
    gs://avantifellows-external-data/ipucet/raw/<raw_name>.pdf
    gs://avantifellows-external-data/ipucet/clean/<table>.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "ipucet"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

CDN = "https://cdnbbsr.s3waas.gov.in/s3ea119a40c1592979f51819b0bd38d39d/uploads"


@dataclass(frozen=True)
class Report:
    year: int
    round_no: int
    url: str
    title: str        # link text on the portal's cut-off page
    layout: str       # 'long' (2024: one row per category) or 'wide' (2025+: one column per category)
    parse: bool = True

    @property
    def raw_name(self) -> str:
        return f"ipu_btech131_{self.year}_r{self.round_no}.pdf"


REPORTS = [
    Report(2024, 1, f"{CDN}/2024/07/2024070644.pdf",
           "B.Tech (CET CODE-131)- Cut Off in Allotment in Round 01 for Programme B.Tech for 2024-2025", "long"),
    Report(2024, 2, f"{CDN}/2024/07/2024071826.pdf",
           "B.Tech (CET CODE-131)- Cut Off in Allotment in Round 02 for Programme B.Tech for 2024-2025", "long"),
    Report(2024, 3, f"{CDN}/2024/07/2024072610.pdf",
           "B.Tech (CET CODE-131)- Cut Off in Allotment in Round 03 for Programme B.Tech for 2024-2025", "scan", parse=False),
    Report(2025, 1, f"{CDN}/2025/06/2025062711.pdf",
           "B.Tech (Code-131)_Cut Off in allotment in Round 01 for 2025-2026", "wide"),
    Report(2025, 2, f"{CDN}/2025/07/2025071857.pdf",
           "B.Tech (Code-(131)_Cut Off in allotment in Round 02 for 2025-2026", "scan", parse=False),
    Report(2025, 3, f"{CDN}/2025/07/2025072850.pdf",
           "B.Tech (Code-131)_Cut Off in allotment in Round 03 for 2025-2026", "scan", parse=False),
    Report(2026, 1, f"{CDN}/2026/07/202607032114506505.pdf",
           "B.Tech (Code-131) ROUND 01 CUT OFF DATED 02.07.2026 A.S. 2026-27", "wide"),
    Report(2026, 2, f"{CDN}/2026/07/20260719585730887.pdf",
           "B.Tech (Code 131) CUTOFF Round 02_dated-19.07.2026", "wide"),
    Report(2026, 3, f"{CDN}/2026/07/20260725953655180.pdf",
           "B.TECH (CODE-131) CUTOFF ROUND 03_ ACADEMIC SESSION 2026-27_ DATED 25-07-2026.", "wide"),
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
    Table("ipucet_fact_cutoffs", "ipucet_fact_cutoffs.parquet",
          "(year, round, institute, programme_raw, category_code)"),
]

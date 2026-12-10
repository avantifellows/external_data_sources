"""
GATE qualifying marks — source configuration, the single source of truth.

GATE (Graduate Aptitude Test in Engineering) is run each year by a different
IIT / IISc. After results, the organiser publishes the qualifying ("cut-off")
marks per paper for three category groups (GEN; OBC-NCL/EWS; SC/ST/PwD),
with the paper's mean and standard deviation that set them. From 2023 on, a
"Statistical and Performance Report" PDF adds registered / appeared /
qualified counts, the mean of the top 0.1% (Mt) and the qualifying GATE
scores; from 2024 the organiser's site also has an HTML cut-off page.

Every input file the build reads is listed in YEARS below with its official
URL, any archive.org copy, and how it was obtained (`source_kind`). The raw
files mirror the intake folder (~/futures-data/gate/raw, see MANIFEST.csv and
GAPS.md there) and are staged to GCS:

    gs://avantifellows-external-data/gate/raw/<same relative path>
    gs://avantifellows-external-data/gate/clean/gate_fact_qualifying_marks.parquet

2022 (IIT Kharagpur) is a GAP: no official per-paper qualifying-marks
document was found (see README / raw/GAPS.md).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "gate"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

# Column order of the paper-wise qualifying-marks table in each year's PDF.
# 2021 is a 2-page "Result Summary" (no registered/qualified counts, no
# scores); 2023 prints SD before the mean; 2024+ print Mt, mean, SD.
COLS_2021 = ["mean_marks", "sd_marks", "gen", "obc", "sc", "pct_qualified", "appeared"]
COLS_2023 = ["registered", "appeared", "qualified", "sd_marks", "mean_marks", "mean_marks_top",
             "gen", "obc", "sc", "score_gen", "score_obc", "score_sc"]
COLS_2024 = ["registered", "appeared", "qualified", "mean_marks_top", "mean_marks", "sd_marks",
             "gen", "obc", "sc", "score_gen", "score_obc", "score_sc"]


@dataclass(frozen=True)
class Year:
    year: int
    organising_institute: str
    report: str                 # raw/ relative path of the primary document (PDF)
    source_url: str             # official URL of that document
    source_kind: str            # 'official' | 'official_off_domain' | 'wayback'
    archive_url: str | None     # archive.org copy (wayback) / archived page linking it (2021)
    cutoff_page: str | None     # raw/ relative path of the HTML cut-off page (2024+)
    cutoff_page_url: str | None
    columns: tuple[str, ...]
    # Multi-session papers: their marks are NORMALISED marks (per the report).
    normalised_papers: frozenset[str]
    # Header labels of the three category columns, as printed in the report.
    category_raw: tuple[str, str, str]
    n_papers: int


YEARS = [
    Year(2021, "IIT Bombay",
         "gate-qualifying/2021/GATE2021_Qualifying_Marks_gdrive_1dw23pAtKVv3KD9X_roxv_lqmOCVue9zj.pdf",
         "https://drive.google.com/file/d/1dw23pAtKVv3KD9X_roxv_lqmOCVue9zj/view",
         "official_off_domain",
         # The Drive file is linked as "GATE 2021 Qualifying Marks details" from
         # the official homepage; this capture of the homepage is the provenance.
         "https://web.archive.org/web/20210422135515/https://www.gate.iitb.ac.in/",
         None, None, tuple(COLS_2021), frozenset({"CE", "CS", "ME"}),
         ("General", "OBC-(NCL)/EWS", "SC/ST/PwD"), 33),
    Year(2023, "IIT Kanpur",
         "gate-qualifying/2023/GATE2023_Statistical_Report_WEB.pdf",
         "https://gate.iitk.ac.in/GATE2023/doc/GATE2023_Statistical_Report_WEB.pdf",
         "wayback",
         # gate.iitk.ac.in no longer resolves; bytes are the raw (id_) capture.
         "https://web.archive.org/web/20231001123002/https://gate.iitk.ac.in/GATE2023/doc/GATE2023_Statistical_Report_WEB.pdf",
         None, None, tuple(COLS_2023), frozenset({"CE"}),
         ("GEN", "OBC/EWS", "SC/ST/PwD"), 35),
    Year(2024, "IISc Bangalore",
         "gate-qualifying/2024/GATE2024StatisticalAndPerformanceReportWebVersion.pdf",
         "https://gate2024.iisc.ac.in/wp-content/uploads/2026/04/GATE2024StatisticalAndPerformanceReportWebVersion.pdf",
         "official", None,
         "gate-qualifying/2024/gate2024_iisc_cut-off-marks.html",
         "https://gate2024.iisc.ac.in/cut-off-marks/",
         tuple(COLS_2024), frozenset({"CE", "CS"}),
         ("GEN", "OBC/EWS", "ST/SC/PwD"), 36),
    Year(2025, "IIT Roorkee",
         "gate-qualifying/2025/GATE2025StatisticalAndPerformanceReportWebVersion.pdf",
         "https://gate2025.iitr.ac.in/doc/download/GATE2025StatisticalAndPerformanceReportWebVersion.pdf",
         "official", None,
         "gate-qualifying/2025/gate2025_iitr_cut-off-marks.html",
         "https://gate2025.iitr.ac.in/cut-off-marks.html",
         tuple(COLS_2024), frozenset({"CE", "CS"}),
         ("GEN", "OBC/EWS", "ST/SC/PwD"), 36),
    Year(2026, "IIT Guwahati",
         "gate-qualifying/2026/GATE_2026_Statistical_And_Performance_Report_Web_Version.pdf",
         "https://gate2026.iitg.ac.in/doc/report/GATE%202026%20Statistical%20And%20Performance%20Report%20Web%20Version.pdf",
         "official", None,
         "gate-qualifying/2026/gate2026_iitg_cut-off.html",
         "https://gate2026.iitg.ac.in/cut-off.html",
         tuple(COLS_2024), frozenset({"CE", "CS"}),
         ("GEN", "OBC-NCL/EWS", "ST/SC/PwD"), 36),
]

# Not loaded: GATE 2022 (IIT Kharagpur) — no official per-paper document found.
MISSING_YEARS = {2022: "IIT Kharagpur published no per-paper qualifying-marks document we could find "
                       "(cut-offs appeared only inside the logged-in GOAPS result view). See raw/GAPS.md."}

# Canonical paper code -> canonical name. Sub-papers that get their own
# cut-off (GG sections, XH optional sections) are separate codes, spelt as on
# the latest official cut-off page (GATE 2026: 'GG-1', 'XH-C1').
PAPERS = {
    "AE": "Aerospace Engineering", "AG": "Agricultural Engineering",
    "AR": "Architecture and Planning", "BM": "Biomedical Engineering",
    "BT": "Biotechnology", "CE": "Civil Engineering", "CH": "Chemical Engineering",
    "CS": "Computer Science and Information Technology", "CY": "Chemistry",
    "DA": "Data Science and Artificial Intelligence",
    "EC": "Electronics and Communication Engineering", "EE": "Electrical Engineering",
    "ES": "Environmental Science and Engineering", "EY": "Ecology and Evolution",
    "GE": "Geomatics Engineering",
    "GG-1": "Geology and Geophysics (Geology)", "GG-2": "Geology and Geophysics (Geophysics)",
    "IN": "Instrumentation Engineering", "MA": "Mathematics", "ME": "Mechanical Engineering",
    "MN": "Mining Engineering", "MT": "Metallurgical Engineering",
    "NM": "Naval Architecture and Marine Engineering", "PE": "Petroleum Engineering",
    "PH": "Physics", "PI": "Production and Industrial Engineering", "ST": "Statistics",
    "TF": "Textile Engineering and Fibre Science", "XE": "Engineering Sciences",
    "XH-C1": "Humanities and Social Sciences (Economics)",
    "XH-C2": "Humanities and Social Sciences (English)",
    "XH-C3": "Humanities and Social Sciences (Linguistics)",
    "XH-C4": "Humanities and Social Sciences (Philosophy)",
    "XH-C5": "Humanities and Social Sciences (Psychology)",
    "XH-C6": "Humanities and Social Sciences (Sociology)",
    "XL": "Life Sciences",
}

# First GATE year of the newer papers (as the brief and reports show).
FIRST_YEAR = {"ES": 2021, "XH-C1": 2021, "XH-C2": 2021, "XH-C3": 2021, "XH-C4": 2021,
              "XH-C5": 2021, "XH-C6": 2021, "GE": 2022, "NM": 2022, "DA": 2024}

CATEGORIES = ("GEN", "OBC-NCL/EWS", "SC/ST/PwD")

# Internal inconsistencies in a source document, resolved from the same
# document. (year, paper_code) -> {column: (printed, used)}. The build asserts
# the printed value is exactly what is listed here, so nothing else is
# silently overridden; every corrected row carries a `data_note`.
# 2023: the paper-wise summary table prints EC and EE "Registered" swapped.
# The report's own category-wise table sums to 58,342 for EC and 70,361 for
# EE (appeared and qualified reconcile exactly for both), and the swap is
# what gives both papers the same ~78.6% turnout instead of 65% / 95%.
SOURCE_CORRECTIONS = {
    (2023, "EC"): {"registered": (70361, 58342)},
    (2023, "EE"): {"registered": (58342, 70361)},
}
SOURCE_CORRECTION_NOTE = ("Registered corrected: the report's paper-wise table prints EC and EE "
                          "'Registered' swapped (EC {p_ec:,}, EE {p_ee:,}); its category-wise table "
                          "sums to the value used here.")

# Every raw file staged to GCS (relative to raw/): the documents above plus
# the brochures that state each year's qualifying-mark formula, and the intake
# manifest + gap log.
EXTRA_RAW = [
    "MANIFEST.csv", "GAPS.md",
    "gate-qualifying/2021/wayback_20210422135515_gate.iitb.ac.in_homepage.html",
    "gate-qualifying/2023/iitk_press_release_gate-2023_results.html",
    "gate-qualifying/2024/gate2024_iisc_results-announced.html",
    "gate-qualifying/2025/gate2025_iitr_all-india-rank.html",
]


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
    Table("gate_fact_qualifying_marks", "gate_fact_qualifying_marks.parquet",
          ("year", "paper_code", "category")),
]


def raw_files() -> list[str]:
    """Every raw/ relative path to stage: inputs, brochures, provenance."""
    files = []
    for y in YEARS:
        files.append(y.report)
        if y.cutoff_page:
            files.append(y.cutoff_page)
    files += EXTRA_RAW
    files += sorted(str(p.relative_to(RAW)) for p in (RAW / "gate-brochure").rglob("*") if p.is_file()) \
        if (RAW / "gate-brochure").exists() else []
    return files

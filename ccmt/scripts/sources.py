"""
CCMT (Centralized Counselling for M.Tech/M.Arch/M.Plan) — source configuration,
the single source of truth for provenance.

CCMT allots PG seats at NITs, IIITs, IIEST Shibpur and other centrally funded
institutes on GATE score. After every round it publishes the maximum and
minimum GATE score allotted per institute x programme x group x category.

Every input file below was fetched on 2026-12-10 from the official URL next to
it (index: https://ccmt.admissions.nic.in/or-cr/) and is pinned by sha256;
build_clean.py refuses to run on a file whose hash has changed.

Roles:
  orcr_json    NIC OR-CR API JSON, one per year (2021-2026). 2021 holds Rounds 1-3 only.
  orcr_pdf     2021 special rounds, published only as wide text PDFs.
  seat_matrix  2026 seat matrix; its 'Name-(201999)' cells give the institute codes.
  reference    archived for provenance, not read by the build (brochures, index
               pages, the 2026 HTML OR-CR report which duplicates the 2026 JSON).

GCS layout:
    gs://avantifellows-external-data/ccmt/raw/<path below>
    gs://avantifellows-external-data/ccmt/clean/ccmt_fact_cutoffs.parquet
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "ccmt"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"


@dataclass(frozen=True)
class RawFile:
    path: str            # relative to raw/ (and to gs://…/ccmt/raw/)
    year: int | None
    role: str            # orcr_json | orcr_pdf | seat_matrix | reference
    url: str             # official URL it was fetched from
    sha256: str
    round: str | None = None   # orcr_pdf only: the round the PDF covers

    @property
    def local_path(self) -> Path:
        return RAW / self.path

    @property
    def gcs_path(self) -> str:
        return f"{GCS_PREFIX}/raw/{self.path}"


_PDF = "https://cdnbbsr.s3waas.gov.in/s301894d6f048493d2cacde3c579c315a3/uploads"
_API = "https://admissions.nic.in/ecounsapi/admissionapi/api/cmsservice.asmx/getConfiguredORCRInfo?boardId="

RAW_FILES = [
    # ── OR-CR API JSON (board id 10501<YY>21) ────────────────────────────────
    RawFile("2021/ccmt_2021_orcr_getConfiguredORCRInfo_boardId_105012121.json", 2021, "orcr_json",
            _API + "105012121", "4c44295ebca54ddb3755ec834058a02658012df2599bbdb16314d7c16e61e5c4"),
    RawFile("2022/ccmt_2022_orcr_getConfiguredORCRInfo_boardId_105012221.json", 2022, "orcr_json",
            _API + "105012221", "90b8e1de13e77d1d03740e7bd2be440c2d708a836fe1128204ed0affc336478c"),
    RawFile("2023/ccmt_2023_orcr_getConfiguredORCRInfo_boardId_105012321.json", 2023, "orcr_json",
            _API + "105012321", "a66dff25dc8d38b2c5b6d9d1f599198cab7729d235659c9a704ed703b16d4d63"),
    RawFile("2024/ccmt_2024_orcr_getConfiguredORCRInfo_boardId_105012421.json", 2024, "orcr_json",
            _API + "105012421", "2f42e9eefe288b97ea98ec71dfa066b14aec6d6fbb22c14969b13f88acae761f"),
    RawFile("2025/ccmt_2025_orcr_getConfiguredORCRInfo_boardId_105012521.json", 2025, "orcr_json",
            _API + "105012521", "73ca0b0292389d7c2ba3da1d2acce9b2743a2b3850a39aa57510de7abd71f07f"),
    RawFile("2026/ccmt_2026_orcr_getConfiguredORCRInfo_boardId_105012621.json", 2026, "orcr_json",
            _API + "105012621", "69229c0b986a7124317a95105dbd9f7796f76cb980e60fd539a3969b4f3f50d7"),

    # ── 2021 special rounds: wide text PDFs ("Fresh/Upgraded candidates") ──
    RawFile("2021/ccmt_2021_SpecialRound1_MaxMin_GATE_Score_2022030351.pdf", 2021, "orcr_pdf",
            f"{_PDF}/2022/03/2022030351.pdf",
            "f51f4507493aaf4803958e1e7cb15c277f2277711b379c0fc12ae9438d5bb71e", "Special Round 1"),
    RawFile("2021/ccmt_2021_SpecialRound2_MaxMin_GATE_Score_2022030343.pdf", 2021, "orcr_pdf",
            f"{_PDF}/2022/03/2022030343.pdf",
            "e76bc8099d007186f25456250f1c0445c8c11b6c5fb3e05471537a529cf303a6", "Special Round 2"),
    RawFile("2021/ccmt_2021_SpecialRound3_cum_NSR_MaxMin_GATE_Score_2022030373-1.pdf", 2021, "orcr_pdf",
            f"{_PDF}/2022/03/2022030373-1.pdf",
            "933b6b60a28a22cd9c7a5ea5d6dc148ffc43d80aadf2395f77eeafc9a8e8c72e",
            "Special Round 3 cum National Spot Round"),

    # ── 2026 seat matrix (institute codes) ──────────────────────────────────
    RawFile("2026/ccmt_2026_seat_matrix_all_institutes_postback.html", 2026, "seat_matrix",
            "https://admissions.nic.in/CCMT/Applicant/Report/SeatMatrixForm_CC.aspx?enc="
            "89xw0ctRCXfaXHy3CACizEsgHPjuaF4gWgIcbO8+kmb1tcLtg1zW34FV4jC49Zqw7kivWyeEoF2Sf114k+SomA==",
            "43f3f6149b1a2679f713fe0e520d00f9817e1a51e2549f16725b27450716dff6"),

    # ── reference only ──────────────────────────────────────────────────────
    RawFile("2026/ccmt_2026_orcrreport_aspx_all_rounds.html", 2026, "reference",
            "https://admissions.nic.in/CCMT/Applicant/report/orcrreport.aspx?enc="
            "Nm7QwHILXclJQSv2YVS+7hkjtb+BA6IrXvgE0h+kRTL3bpk/0+kbOxNpu5D9SRDa",
            "8fa20d4e08efb7746789d313419ddf685aa35322de70ed64706d3907b17a270a"),
    RawFile("2021/ccmt_2021_information_brochure_2022030377.pdf", 2021, "reference",
            f"{_PDF}/2022/03/2022030377.pdf",
            "3be1b7035f80d8758cdbd25ba57a9ba8af9990105b8720998f10c4d5360038bd"),
    RawFile("2022/ccmt_2022_information_brochure_2022080620.pdf", 2022, "reference",
            f"{_PDF}/2022/08/2022080620.pdf",
            "39c432d09a7c644f554b3ab9f34147e9ddc1fe45ff3baa272066b5c8269a3908"),
    RawFile("2023/ccmt_2023_information_brochure_updated_08-08-2023_2023080864.pdf", 2023, "reference",
            f"{_PDF}/2023/06/2023080864.pdf",
            "d7bebb8bb8943af69dab5199ab9afdb0db68056780d5e29598193603eb00def7"),
    RawFile("2024/ccmt_2024_information_brochure_2024051444.pdf", 2024, "reference",
            f"{_PDF}/2024/05/2024051444.pdf",
            "6d0343f452a2373cf47a3b51643a2ec7e5f3da0be02efb2d21a785e7966ee062"),
    RawFile("2025/ccmt_2025_information_brochure_2025051431.pdf", 2025, "reference",
            f"{_PDF}/2025/05/2025051431.pdf",
            "145bc54aab303d4561a0d8b7223141250eb44a7b41f00937ad94042a1ca36fc4"),
    RawFile("2026/ccmt_2026_information_brochure_202604271907903947.pdf", 2026, "reference",
            f"{_PDF}/2026/04/202604271907903947.pdf",
            "d5d682ebffd8c79947cf16eb21b5dee3000cee7a974281119262a7e5f999d978"),
    RawFile("2026/ccmt_2026_schedule_202604271140582500.pdf", 2026, "reference",
            f"{_PDF}/2026/04/202604271140582500.pdf",
            "86d57e1345e09fa9051e2ed4b252b451dc823f50172601bc53a0bbd766d1b5e4"),
    RawFile("admissions_nic_getAgencyBoardInfo.json", None, "reference",
            "https://admissions.nic.in/ecounsapi/admissionapi/api/cmsservice.asmx/getAgencyBoardInfo",
            "bae2aa49703826d6b2bb1f22fb49af5a69e8e56f939d9027630771ea332ae21f"),
    RawFile("ccmt_archive_page.html", None, "reference",
            "https://ccmt.admissions.nic.in/archive/",
            "38f7e993ca040c00d4cc1b0efd56047eb5612e9f4c37e70d7634018423880f8d"),
    RawFile("ccmt_or-cr_index.html", None, "reference",
            "https://ccmt.admissions.nic.in/or-cr/",
            "6962bd81070cccb5869c5a34a63a6e450a96ecbbcfccdfff5f62f577089ebb7c"),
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
    Table("ccmt_fact_cutoffs", "ccmt_fact_cutoffs.parquet",
          ("year", "round", "institute_name", "program_name", "group_no", "category", "pwd")),
]

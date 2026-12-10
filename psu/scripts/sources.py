"""
PSU recruitment-through-GATE cut-off notices — provenance registry, the single
source of truth for every raw file this pipeline reads or archives.

Each PSU publishes its own notice (PDF) when it calls candidates for group
discussion / interview, or when it declares provisional selections. There is no
central dataset. Every value in psu_fact_gate_cutoffs comes from one of the
DOCS below with has_values=True; the others were read and hold no cut-off
values (advertisements, registration-number lists) — kept as evidence.

GCS layout:
    gs://avantifellows-external-data/psu/raw/<file>
    gs://avantifellows-external-data/psu/transcribed/psu_gate_cutoffs.csv
    gs://avantifellows-external-data/psu/clean/psu_fact_gate_cutoffs.parquet

PII: several POWERGRID / NHPC notices print candidate names, registration /
application IDs and a date of birth next to the cut-off table. Only the
cut-off values are transcribed; the raw PDFs stay in the private bucket and
must not be published as-is.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
TRANSCRIBED = ROOT / "transcribed" / "psu_gate_cutoffs.csv"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "psu"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

FETCHED_ON = "2026-12-10"
PG = "https://powergrid.in/sites/default/files/job_opportunities_document/"
PGW = "https://www.powergrid.in/sites/default/files/job_opportunities_document/"
NH = "https://www.nhpcindia.com/assests/pzi_public/"


@dataclass(frozen=True)
class Doc:
    file: str            # name under raw/
    company: str
    official_url: str
    sha256: str
    has_values: bool = True
    archive_url: str = ""
    source_kind: str = "official"   # 'official' | 'official_via_archive'
    note: str = ""


DOCS = [
    # POWERGRID — Engineer Trainee through GATE
    Doc("powergrid_Notice3_CS_GATE2025.pdf", "POWERGRID", PG + "Notice3ProvShortlistedforInterviewCutOffMarksEngrTraineeGATE2025CS.pdf",
        "6ece7696808bcc99b8dd44182c52f4d0a3555efe89b1758c1056720258a9c437", note="ET-2025, Advt CC/07/2024. Lists application IDs."),
    Doc("powergrid_Notice-4_EC_GATE2025.pdf", "POWERGRID", PG + "Notice-4_ProvShortlistedforInterview_Cut-OffMarks_EngrTraineeGATE2025_EC.pdf",
        "151ddd6b11c0c33b8398e49d43c17ec4fb6c4d4ce898bd7f41ebcd79e0d84ca6", note="ET-2025, Advt CC/07/2024. Lists application IDs."),
    Doc("powergrid_Notice-5_EE_GATE2025.pdf", "POWERGRID", PG + "Notice-5_ProvShortlistedforInterview_Cut-OffMarks_EngrTraineeGATE2025_EE_0.pdf",
        "820b937d259c9899fb0cb518df68689b4c77222c222a77f57777fc1562b77077", note="ET-2025, Advt CC/07/2024. Lists application IDs."),
    Doc("powergrid_Notice-7_CE_GATE2025.pdf", "POWERGRID", PG + "Notice-7_Prov_ShortlistedforInterview_Cut-OffMarks_EngrTrainee_GATE2025_CE.pdf",
        "644f64eb77525123abbd694489ee7d7de1a95e57dc8b8740e2a9a7e4755d1af9", note="ET-2025, Advt CC/07/2024. Lists application IDs."),
    Doc("powergrid_CutOffMarksEngrTrainee.pdf", "POWERGRID", PG + "CutOffMarksEngrTrainee.pdf",
        "6b9a9f99981dd4bc1ac824c1cff200fee5aaae6440eee02ec19bd62e9f893fee", note="ET-2024, Advt CC/08/2023."),
    Doc("powergrid_Cut_Off_Marks_GATE_2024_2nd_Round.pdf", "POWERGRID", PG + "Cut_Off_Marks_Engr_Trainee_GATE_2024_2nd_Round.pdf",
        "44c74167c68b5f20b001e36c2ecb7794674aaf278f1fee284508d8478cfea1c7", note="ET-2024, Advt CC/08/2023, 2nd round."),
    Doc("powergrid_Cut-Off-Marks-Engr-Trainee.pdf", "POWERGRID", PG + "Cut-Off-Marks-Engr-Trainee.pdf",
        "a6867219fd54784c7c851f8ae39790eedd69724ea00b6b93d87907ef5b595023", note="Linked from the Advt CC/11/2023 (ET-2023 through GATE 2023) page."),
    Doc("powergrid_Cutoff_Marks_All_Discipline.pdf", "POWERGRID", PGW + "Cutoff_Marks_All_Discipline.pdf",
        "eae40c98149efb66151794c44053852e431501c630d7d7dca5944a6788ad80c6",
        note="Titled 'Recruitment of Engineer Trainee through GATE 2023'; no longer linked from the jobs page; advt number not printed."),
    Doc("powergrid_index_2025.html", "POWERGRID", "https://powergrid.in/en/job-opportunities/recruitment-engineer-trainees-2025-through-gate-2025-advt-no-cc072024-dated",
        "98868a57f6367dfe2a1c653444c4de0f8196db0b5efdecda7d0dec1dc7070609", has_values=False, note="Advt CC/07/2024 page (links the 2025 notices)."),
    Doc("powergrid_index_2024.html", "POWERGRID", "https://powergrid.in/en/job-opportunities/recruitment-engineer-trainees-2024-through-gate-2024-advt-no-cc082023-dated",
        "30c82e8db2c4a0fae0ddf625939783287b060559b937c823fa60fc29a4bb8c29", has_values=False, note="Advt CC/08/2023 page."),
    Doc("powergrid_index_2023.html", "POWERGRID", "https://powergrid.in/en/job-opportunities/recruitment-engineer-trainees-2023-through-gate-2023-advt-no-cc112023-dated-0",
        "8aa4df43193cd23df7e4e7f59380c9c5a1fa85df8ad78f76722c5eb1bc797b8d", has_values=False, note="Advt CC/11/2023 page."),
    # NHPC — Trainee Engineer / Officer through GATE
    Doc("nhpc_645cb760b597b.pdf", "NHPC", NH + "pdf_link/645cb760b597b.pdf",
        "b023ad31aeee2c52f69981a1fa35604e6dfbefff5722c9633c454ff7f914b9d8", note="TE (Civil) selected, Advt NH/Rectt/02/2022. Names + reg. nos."),
    Doc("nhpc_6470abac3471c.pdf", "NHPC", NH + "pdf_link/6470abac3471c.pdf",
        "36bd7859ddd60d835dc34334d05a343d8874aab64b7ba141e8c3e41524408061", note="TE (Mech) selected 2nd phase. Names + reg. nos."),
    Doc("nhpc_64aecfc05ed6c.pdf", "NHPC", NH + "pdf_link/64aecfc05ed6c.pdf",
        "729473d4c63523ec899f9bf31b1ec92838922dc6e4b7b3fcc35d6e0e611adfe2", note="TE (Elect) selected 3rd phase. Names + reg. nos."),
    Doc("nhpc_6538b7a33e185.pdf", "NHPC", NH + "pdf_link/6538b7a33e185.pdf",
        "21aad11f70b62f07a533c085e0a106227438fe28c9bfe64975b4bcee22950d21", note="TE (Elect) selected 5th phase. Names + reg. nos."),
    Doc("nhpc_666b09453061e.pdf", "NHPC", NH + "pdf_link/666b09453061e.pdf",
        "15f790e93e7eb535b4a2bc8815cee6f45807c8eb815185523238faa7b0383c7c", note="TE (Mech) SRD selected. Reg. nos."),
    Doc("nhpc_678f7fd7675a3.pdf", "NHPC", NH + "pdf_link/678f7fd7675a3.pdf",
        "9b02b63f0501e6f131714d18dca14cda412ad743ab97dea3dbe91abadc8c969a", note="TE (E&C) additional shortlist, GATE 2023. Reg. nos."),
    Doc("nhpc_678f7fc0604f3.pdf", "NHPC", NH + "pdf_link/678f7fc0604f3.pdf",
        "469fce8cc00d90f4d5e8fdfd5df3c632a9b810357b3c7e8e419d43342b64cf66", note="TE/TO (IT) additional shortlist, GATE 2023. Reg. nos."),
    Doc("nhpc_details_1786682250_2130.pdf", "NHPC", NH + "job/details_1786682250_2130.pdf",
        "04e8e71bb3c9e5be5f653a29444fafbd5e25a036051d2beb4a0c729877d9084d", note="TE (Civil) SRD selected, Advt NH/Rectt/02/2026. Reg. nos."),
    Doc("nhpc_67c303ce84dbc.pdf", "NHPC", NH + "pdf_link/67c303ce84dbc.pdf",
        "d5a2c91a4415e07394e11d1f893ff176135524f360b76975285bdc4aa68aa89c", has_values=False,
        note="Advt NH/Rectt/04/2023-24 GD/PI shortlist: registration numbers only, no cut-off values."),
    Doc("nhpc_details_1795520940_9576.pdf", "NHPC", NH + "job/details_1795520940_9576.pdf",
        "1e6a2624eb6488cb97f2aafc138a1dd52b04816027d122c9b40945fc8fc23a14", has_values=False,
        note="Advertisement (GATE 2025/2026, Civil/Electrical/Mechanical): selection rules, 1:5 shortlisting; no values."),
    Doc("nhpc_details_1795586047_7633.pdf", "NHPC", NH + "job/details_1795586047_7633.pdf",
        "489c96eecf9b23dacf8b83c3bbe47f1df8e2a15429d550222d435fb35f226fb7", has_values=False,
        note="Advertisement (GATE 2026, E&C/Env/IT/Geology/Geophysics): rules only; no values."),
    Doc("nhpc_65925c41a2c4e.pdf", "NHPC", NH + "pdf_link/65925c41a2c4e.pdf",
        "c3b1179bae7550f56534934de2813f39bc80cb88de1e6ecd93761e7885c41604", has_values=False,
        note="FAQ for Special Recruitment Drive (GATE 2022); no values."),
    # ONGC — Graduate Trainees through GATE (GATE score out of 1000)
    Doc("ongc_2877_79_CUTOFF_TO_BE_LOADED.pdf", "ONGC",
        "https://ongcindia.com/documents/77751/1767719/2877_79_CUTOFF_TO_BE_LOADED.pdf/5210b2e0-31d6-f54c-8981-7742504b0bc7",
        "cfe111eb64ed44befaa8d7769ddb7ff8a560b47b347386c61c365ff3303f603f", note="GT recruitment on GATE-2019 score."),
    Doc("ongc_1628_postwise_gt2021.pdf", "ONGC",
        "https://ongcindia.com/documents/77751/1767704/1628_postwise_gt2021.pdf/39c02327-080e-a74f-512f-a3ad3a0434e9",
        "75cb1db1e36186ca9a419bf9840778dec3bb542e8f6815cf48f5cb1c43dd4cb7", note="GT recruitment, Advt 3/2021(R&P), GATE-2021 score."),
    # BHEL — Engineer Trainees 2016
    Doc("bhel_ET_2016_CUT-OFF.pdf", "BHEL", "https://careers.bhel.in/archives/ET_2016_CUT-OFF.pdf",
        "19b313471db49e9bf2a328086581b3718dbff35bb1eb611f82d2bc76516dbde8", note="ET recruitment 2016 (GATE-2016)."),
]
DOC_BY_FILE = {d.file: d for d in DOCS}


@dataclass(frozen=True)
class Table:
    bq_name: str
    parquet: str
    grain: tuple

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
    Table("psu_fact_gate_cutoffs", "psu_fact_gate_cutoffs.parquet",
          ("company", "advt_no", "recruitment_year", "gate_year", "post", "round", "stage",
           "cutoff_type", "category_raw")),
]

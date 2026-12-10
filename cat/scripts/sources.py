"""
CAT / IIM shortlisting minimums — source configuration, the single source of truth.

Each IIM publishes (in an admission-policy PDF or web page) the minimum CAT
percentiles — sectional (VARC, DILR, QA) and/or overall — a candidate needs, by
category, to be considered for its PI shortlist. The joint processes (CAP for
the smaller IIMs, JAP from 2026) publish one common table. The tables are tiny
and every IIM lays them out differently, so they are transcribed by hand into
data/cutoffs_transcribed.csv (with file + page per row) and checked by a second,
independent extraction (data/verification_second_pass.csv). No parser.

Raw documents were archived from official IIM / iimcat.ac.in URLs or Wayback
captures of those URLs (collector's MANIFEST.csv, GAPS.md, SAMPLE_TRANSCRIPTION.md
are staged with them). SOURCES below lists every file a CSV row cites.

GCS layout:
    gs://avantifellows-external-data/cat/raw/<iim-folder>/<file>   (+ MANIFEST.csv, GAPS.md, ...)
    gs://avantifellows-external-data/cat/clean/cat_fact_cutoffs.{parquet,csv}
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
DATA = ROOT / "data"
TRANSCRIBED = DATA / "cutoffs_transcribed.csv"
SECOND_PASS = DATA / "verification_second_pass.csv"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "cat"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

# Collector's intake files, staged to GCS next to the documents.
RAW_EXTRAS = ["MANIFEST.csv", "GAPS.md", "SAMPLE_TRANSCRIPTION.md"]

# admission cycle -> CAT exam year
CYCLES = {"2023-25": 2022, "2024-26": 2023, "2025-27": 2024, "2026-28": 2025, "2027-29": 2026}

INSTITUTES = {
    "iima": "IIM Ahmedabad", "iimb": "IIM Bangalore", "iimc": "IIM Calcutta", "iiml": "IIM Lucknow",
    "iimk": "IIM Kozhikode", "iimidr": "IIM Indore", "iimshillong": "IIM Shillong", "iimrohtak": "IIM Rohtak",
    "iimranchi": "IIM Ranchi", "iimraipur": "IIM Raipur", "iimtrichy": "IIM Tiruchirappalli", "iimu": "IIM Udaipur",
    "iimkashipur": "IIM Kashipur", "iimnagpur": "IIM Nagpur", "iimv": "IIM Visakhapatnam", "iimbg": "IIM Bodh Gaya",
    "iimamritsar": "IIM Amritsar", "iimsambalpur": "IIM Sambalpur", "iimsirmaur": "IIM Sirmaur", "iimj": "IIM Jammu",
    "iimmumbai": "IIM Mumbai",
    # joint tables: one row set per cycle, members listed in joint_members
    "cap": "CAP (Common Admission Process, joint)", "jap": "JAP (Joint Admission Process, joint)",
}

# Joint-process membership per cycle, from the joint documents themselves.
JOINT_MEMBERS = {
    "CAP 2023": ["iimbg", "iimj", "iimkashipur", "iimraipur", "iimranchi", "iimsambalpur", "iimsirmaur", "iimtrichy", "iimu"],
    "CAP 2024": ["iimbg", "iimj", "iimkashipur", "iimnagpur", "iimraipur", "iimranchi", "iimsambalpur", "iimsirmaur", "iimtrichy", "iimu"],
    "CAP 2025": ["iimbg", "iimj", "iimkashipur", "iimnagpur", "iimranchi", "iimsirmaur", "iimtrichy", "iimu"],
    "CAP 2026": ["iimbg", "iimj", "iimsirmaur"],
    "JAP 2026": ["iimkashipur", "iimraipur", "iimranchi", "iimtrichy"],
}


@dataclass(frozen=True)
class Source:
    path: str                 # relative to raw/ (and to gs://.../cat/raw/)
    official_url: str         # the IIM's own URL (or the off-domain file it links)
    archive_url: str | None   # Wayback snapshot actually archived, when source_kind == 'wayback'
    source_kind: str          # 'official' | 'wayback' | 'official_offdomain'
    sha256: str               # of the archived file
    note: str | None = None


SOURCES = [
    Source("cap/2023-25_cap2023-shortlisting-criteria_from-iim-udaipur.pdf",
           "https://cap2023.iimu.ac.in/public/uploads/document/document_1673590267.pdf",
           "https://web.archive.org/web/20230113100947/https://cap2023.iimu.ac.in/public/uploads/document/document_1673590267.pdf", "wayback", "7787b9e1cc368b8790a8f22b2dec47ae388cd3b2b2ff0853b6863b9e308db4a6", None),
    Source("cap/2024-26_cap2024_pi-shortlisting-criteria_iimj.pdf",
           "https://www.iimj.ac.in/sites/default/files/2024-01/MBA_2024-26-CAP-2024.pdf",
           "https://web.archive.org/web/20240510011940/https://www.iimj.ac.in/sites/default/files/2024-01/MBA_2024-26-CAP-2024.pdf", "wayback", "33d1718ac2ee8d72e09a07bdfcf93463586b22383523b55522204fdcc47f5626", None),
    Source("cap/2025-27_cap2025_cutoff_iimbg.pdf",
           "https://iimbg.ac.in/wp-content/uploads/2025/01/CAP-2025-cut-off.pdf",
           "https://web.archive.org/web/20260102113742/https://iimbg.ac.in/wp-content/uploads/2025/01/CAP-2025-cut-off.pdf", "wayback", "675b312895ab3fff78b8e4aafd15be14091e079eb5a488b02f93d09ea7df0ce9", None),
    Source("cap/2026-28_cap2026_cutoff-policy-mba.pdf",
           "https://cap2026.iimj.ac.in/public/uploads/document/CAP-2026-cut-off_policy_MBA.pdf",
           "https://web.archive.org/web/20260419143851/https://cap2026.iimj.ac.in/public/uploads/document/CAP-2026-cut-off_policy_MBA.pdf", "wayback", "416116a513987c5640b73ef0c4fd6bb974bf2aebff0090948890524cde00a2b4", None),
    Source("iim-ahmedabad/2023-25_shortlisting-criteria-pgp.pdf",
           "https://www.iima.ac.in/sites/default/files/2023-01/Shortlisting%20Criteria%20for%20PGP%202023-25%20batch.pdf",
           None, "official", "ca5d26ea7437725a2e00040b06c4893c79b8a629ab283bee05e95f5169a45fae", None),
    Source("iim-ahmedabad/2024-26_shortlisting-criteria-pgp_feb02-2024.pdf",
           "https://www.iima.ac.in/sites/default/files/2024-02/ShortlistingCriteria_PGP%202024-26%20Batch_Feb%202%2C%202024.pdf",
           None, "official", "bea327c981a2d2f07a97ec0b126d6e77d3c0c1e3d432d16b1c28ad0074d2c45a", None),
    Source("iim-ahmedabad/2025-27_shortlisting-criteria-pgp_updated-jan09-2025_v3.pdf",
           "https://www.iima.ac.in/sites/default/files/2025-01/ShortlistingCriteria_PGP%202025-27%20Batch_Updated%20-%20Jan%2009%2C%202025%20%281%29.pdf",
           None, "official", "3edc59a2f7ed3d9ea320f964f4998ba9aefe20e214649bf2f25120e1b5fa4214", None),
    Source("iim-ahmedabad/2026-28_shortlisting-criteria-pgp_jan09-2026.pdf",
           "https://iima.ac.in/sites/default/files/2026-01/ShortlistingCriteria_PGP_2026-28_Jan%2009%2C%202026.pdf",
           None, "official", "253680015d49648370cc83a0a519e5a014a16ca20536857a4b864c550a535ff1", None),
    Source("iim-ahmedabad/2027-29_admission-procedure-pgp_v1109.pdf",
           "https://www.iima.ac.in/sites/default/files/2026-09/AdmissionProcedure_PGP_1109_2026.pdf",
           None, "official", "7729da58bc6bcaedf6f7475c9c93f8a9436380cc78655827398ed69f42b2b19a", None),
    Source("iim-amritsar/2023-25_mba-admission-policy_page_wayback-20230203.html",
           "https://iimamritsar.ac.in/p/admission",
           "https://web.archive.org/web/20230203223401/https://iimamritsar.ac.in/p/admission", "wayback", "02e5ca4fa2a4bd87a5c1bdf09b60b1145209ed2842aafca357c65076acb634d1", None),
    Source("iim-amritsar/2024-26_mba-admission-policy_page_wayback-20231206.html",
           "https://iimamritsar.ac.in/p/admission",
           "https://web.archive.org/web/20231206164748/https://iimamritsar.ac.in/p/admission", "wayback", "5f21854aa86d188a532af1e6c41eab4fdcfef60aea5be386a5000dabbc5e7fb6", None),
    Source("iim-amritsar/2025-27_mba-admission-policy_page_wayback-20241203.html",
           "https://iimamritsar.ac.in/academics/mba/admission",
           "https://web.archive.org/web/20241203153609/https://iimamritsar.ac.in/academics/mba/admission", "wayback", "f75e0cb450ffd1221c654bab790f4c8827692f36087a508a86b6f3af563d3c17", None),
    Source("iim-amritsar/2026-28_mba-admission-policy_page_wayback-20251208.html",
           "https://iimamritsar.ac.in/academics/mba/admission",
           "https://web.archive.org/web/20251208020439/https://iimamritsar.ac.in/academics/mba/admission", "wayback", "1fbf72b8d59952ca90c43e776f7098449d37ddf8d3cdd18334e4213c0d41f5fc", None),
    Source("iim-amritsar/2027-29_mba-admission-policy_page.html",
           "https://www.iimamritsar.ac.in/academics/mba/admission",
           None, "official", "c18c13d584af7601aad58d869058caa7d72a4feac6e7a8e8a6a96284664aa3db", None),
    Source("iim-bangalore/2023-25_admission-process-pgp_rev-jan2023.pdf",
           "https://www.iimb.ac.in/sites/default/files/inline-files/PGP-admissionprocess2023_Jan16_2023.pdf",
           "https://web.archive.org/web/20240630/https://www.iimb.ac.in/sites/default/files/inline-files/PGP-admissionprocess2023_Jan16_2023.pdf", "wayback", "9314a70384965b66af90b217324aee8aea9da8793c417b49de8e238ec6e26c34", None),
    Source("iim-bangalore/2024-26_admission-process-pgp_rev.pdf",
           "https://www.iimb.ac.in/sites/default/files/inline-files/PGP-Admission-process-2024.pdf",
           "https://web.archive.org/web/20240722/https://www.iimb.ac.in/sites/default/files/inline-files/PGP-Admission-process-2024.pdf", "wayback", "585502ef61c7302ab2cb79dc5f9e2efdff3d7e0f06e5305530a260b4ad22f8c7", None),
    Source("iim-bangalore/2026-28_admission-process-pgp_initial-nov2025.pdf",
           "https://www.iimb.ac.in/sites/default/files/inline-files/PGP-2026%20admissions%20process.pdf",
           None, "official", "1a97fb4c0ffea29782a8ee21f9cc5b3b6d5d99eb782d57fcbeffa8c78b8aa9d8", None),
    Source("iim-bangalore/2026-28_admission-process-pgp_rev-feb2026.pdf",
           "https://www.iimb.ac.in/sites/default/files/inline-files/admissions-process-PGP-2026.pdf",
           None, "official", "f073755317513a8bafad6c845eb1d166019aec15dbeed303716eab45eec1b64f", None),
    Source("iim-bodh-gaya/2023-25_mba-pi-shortlisting-criteria.pdf",
           "https://iimbg.ac.in/wp-content/uploads/2026/04/IIMBG_MBA_2023_25_PI_shortlisting_criteria.pdf",
           None, "official", "2e2d0716c8f294a1a82c64957a9a9f920e5a4b4213ec270c078d3b679d995ea2", None),
    Source("iim-bodh-gaya/2024-26_mba-pi-shortlisting-criteria.pdf",
           "https://iimbg.ac.in/wp-content/uploads/2026/04/IIMBG_MBA_2024_PI_shortlisting_criteria.pdf",
           None, "official", "47a01a94ea3be4537c74beb76acdaad168e30ac7d14c056a200c20ad4e685e55", None),
    Source("iim-bodh-gaya/2025-27_mba-pi-shortlisting-criteria.pdf",
           "https://iimbg.ac.in/wp-content/uploads/2025/02/PI-shortlist-for-MBA_DBM_HHM_2025-27-Batch.pdf",
           "https://web.archive.org/web/20250308130933/https://iimbg.ac.in/wp-content/uploads/2025/02/PI-shortlist-for-MBA_DBM_HHM_2025-27-Batch.pdf", "wayback", "9441cea3c9ed19244e8b00b7569c8c69b286e1cfc01204cba39c4d10e6c50a20", None),
    Source("iim-bodh-gaya/2026-28_cap2026-eoi-percentile-cutoffs.pdf",
           "https://iimbg.ac.in/wp-content/uploads/2026/04/EOI-Percentile-Cut-offs-for-CAP-2026_IIM-Bodh-Gaya.pdf",
           None, "official", "ac892064ed2cd41acf3d658aa123f457c59986d3ca5d995b3f0a22f6e16b5268", None),
    Source("iim-calcutta/2023-25_admission-policy-mba.html",
           "https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates",
           "https://web.archive.org/web/20230130/https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates", "wayback", "ce41f2a35dd8d5069a7d95634765854a98f3ea42faf4775af553144c726da953", None),
    Source("iim-calcutta/2024-26_admission-policy-mba.html",
           "https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates",
           "https://web.archive.org/web/20240129/https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates", "wayback", "1ef9ff3c2ab08fc0d016b3cba860636ce234a21d7a8e5fee174492da7da58f58", None),
    Source("iim-calcutta/2025-27_admission-policy-mba.html",
           "https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates",
           "https://web.archive.org/web/20250201/https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates", "wayback", "bd395f6631b3f37c91626c4f4ef071780f5e6d045949ada8bc5bc37a62ecf0bb", None),
    Source("iim-calcutta/2026-28_admission-policy-mba.html",
           "https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates",
           "https://web.archive.org/web/20260306/https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates?utm_source=chatgpt.com", "wayback", "e79b59b0d37d1c258382468f48548c5117b22c180c68f94fbb5b9d7e4fb5e288", None),
    Source("iim-calcutta/2027-29_admission-policy-mba.html",
           "https://www.iimcal.ac.in/programs/pgp/admission/admission-policy/admission-procedure-for-domestic-candidates",
           None, "official", "eeee6627778dfe6520bbb3f5bddda8271b33924cd1c59b2150402a188731e26e", None),
    Source("iim-indore/2023-25_admission-procedure-pgp-domestic.pdf",
           "https://www.iimidr.ac.in/wp-content/uploads/Admission-Procedure-PGP-2023-25-Batch-Domestic.pdf",
           "https://web.archive.org/web/20230316110806/https://www.iimidr.ac.in/wp-content/uploads/Admission-Procedure-PGP-2023-25-Batch-Domestic.pdf", "wayback", "eda51a39c03a8c4b50248563c0bc15438274765922c4d5fe661f6e79f8a4879a", None),
    Source("iim-indore/2024-26_admissions-procedure-pgp.pdf",
           "https://www.iimidr.ac.in/wp-content/uploads/Admissions-Procedure-PGP-2024-26-Batch.pdf",
           "https://web.archive.org/web/20240207180936/https://www.iimidr.ac.in/wp-content/uploads/Admissions-Procedure-PGP-2024-26-Batch.pdf", "wayback", "89bb35ad9881cb85cc2452d96ced0681768d6b7daabe1109f080b68948d22f09", None),
    Source("iim-indore/2025-27_admissions-procedure-pgp.pdf",
           "https://iimidr.ac.in/wp-content/uploads/2024/11/Admissions-Procedure-PGP-2025-27-Batch.pdf",
           "https://web.archive.org/web/20251119042243/https://iimidr.ac.in/wp-content/uploads/2024/11/Admissions-Procedure-PGP-2025-27-Batch.pdf", "wayback", "d400c39ec13c8a320d4ba752bd749c831a62a86bb7f7f09afe96b2fd4954f18f", None),
    Source("iim-indore/2026-28_admission-procedure-pgp.pdf",
           "https://iimidr.ac.in/wp-content/uploads/2025/11/Admission-Procedure-PGP-2026-28-Batch.pdf",
           "https://web.archive.org/web/20251130152330/https://iimidr.ac.in/wp-content/uploads/2025/11/Admission-Procedure-PGP-2026-28-Batch.pdf", "wayback", "d70fd7588e31daedea1709d71711b27c738193e4d81ae0a9b6183c1d5b0f2e31", None),
    Source("iim-indore/2027-29_admissions-procedure-pgp.pdf",
           "https://iimidr.ac.in/wp-content/uploads/2026/11/Admissions-Procedure-PGP-2027-29-Batch.pdf",
           None, "official", "26b79028b2191fe7926e1dec69173a1260b301f5974ccd13d38a38f39b626d19", None),
    Source("iim-jammu/2023-25_cap2023-pi-shortlisting-criteria.pdf",
           "https://www.iimj.ac.in/sites/default/files/2023-01/MBA2023-25-CAP-2023.pdf",
           "https://web.archive.org/web/20230327234323/https://www.iimj.ac.in/sites/default/files/2023-01/MBA2023-25-CAP-2023.pdf", "wayback", "3050b15adc0829dfe63aa8aad151c15b94ff6987f0eeecc32a9156cf39f230d8", None),
    Source("iim-jammu/2023-25_sap2023-pi-shortlisting-criteria.pdf",
           "https://www.iimj.ac.in/sites/default/files/2023-01/Shortlisting%20criteria%20SAP_2023.pdf",
           "https://web.archive.org/web/20230403085329/https://www.iimj.ac.in/sites/default/files/2023-01/Shortlisting%20criteria%20SAP_2023.pdf", "wayback", "9f8667ac1160505cc4bd6a3477653baeaaf7958f6461419a85c78b380ccd003d", None),
    Source("iim-jammu/2024-26_cap2024-pi-shortlisting-criteria.pdf",
           "https://www.iimj.ac.in/sites/default/files/2024-01/MBA_2024-26_CAP-2024.pdf",
           "https://web.archive.org/web/20240309100809/https://www.iimj.ac.in/sites/default/files/2024-01/MBA_2024-26_CAP-2024.pdf", "wayback", "33d1718ac2ee8d72e09a07bdfcf93463586b22383523b55522204fdcc47f5626", None),
    Source("iim-jammu/2024-26_sap2024-pi-shortlisting-criteria.pdf",
           "https://www.iimj.ac.in/sites/default/files/2024-02/Shortlisting_criteria_SAP_2024_2.pdf",
           "https://web.archive.org/web/20240309100748/https://www.iimj.ac.in/sites/default/files/2024-02/Shortlisting_criteria_SAP_2024_2.pdf", "wayback", "28fc24c902d1e19d2da9ba32d07177b386ed8ea08121c4eb1fd2768105a16455", None),
    Source("iim-jammu/2025-27_cap2025-pi-shortlisting-criteria.pdf",
           "https://drive.google.com/file/d/1Mn-UGxm6M1Q_eolzo5WnwBS6hlhbUDke/view",
           None, "official_offdomain", "d78396621640bf2ee5e2088738690f5543382040ade9021f419cd430e192e309", "Google Drive file linked from IIM Jammu's official policy page https://www.iimj.ac.in/programs/post-graduate-program-pgp/admission-policy.php"),
    Source("iim-jammu/2025-27_sap2025-pi-shortlisting-criteria.pdf",
           "https://drive.google.com/file/d/1r6dDpx7pENkv3hRldTKonZr-LSPQEKnp/view",
           None, "official_offdomain", "d57ae3848c68ffef0b81ab627355058acc92f831f9fc9616462fc0ad0c9339ad", "Google Drive file linked from IIM Jammu's official policy page https://www.iimj.ac.in/programs/post-graduate-program-pgp/admission-policy.php"),
    Source("iim-jammu/2026-28_cap2026-pi-shortlisting-criteria.pdf",
           "https://drive.google.com/file/d/18yXx3AiYHVPpiwwSLIM0FBgOuWGFWL8g/view",
           None, "official_offdomain", "416116a513987c5640b73ef0c4fd6bb974bf2aebff0090948890524cde00a2b4", "Google Drive file linked from IIM Jammu's official policy page https://www.iimj.ac.in/programs/post-graduate-program-pgp/admission-policy.php"),
    Source("iim-kashipur/2023-25_mba-admission-policy-domestic.pdf",
           "https://www.iimkashipur.ac.in/admin/pdf/MBA_2023-25-Admission-Policy-Domestic-Candidates.pdf",
           None, "official", "0adaacb5c489c260b2efd8d6681260d9559de8cc3dd5631fbd99b65a584bccc5", None),
    Source("iim-kozhikode/2023-25_admission-policy-pgp.pdf",
           "https://iimk.ac.in/uploads/programsmenu/IIMK_PGP_AdmissionsPolicy_2023_20221102121034.pdf",
           None, "official", "5742240d40f01dfab8c17ae46219bdef2df95bea20d4369f8474ced21db16496", None),
    Source("iim-kozhikode/2024-26_admission-policy-pgp.pdf",
           "https://iimk.ac.in/uploads/programsmenu/IIMK%20_%20PGP%20Admissions%20Policy%20and%20Procedure%20for%202024-2026%20Batch_20231103110242.pdf",
           "https://web.archive.org/web/20231113/https://iimk.ac.in/uploads/programsmenu/IIMK%20_%20PGP%20Admissions%20Policy%20and%20Procedure%20for%202024-2026%20Batch_20231103110242.pdf", "wayback", "19cbbf7e589e123816befc285d783c6b052d3d1baecf14ade8ff9a9c10a6bcf6", None),
    Source("iim-kozhikode/2025-27_admission-policy-pgp.pdf",
           "https://www.iimk.ac.in/uploads/programsmenu/PGP%20Admissions%20Policy%20and%20Procedure%20for%202025-2027%20Batch_20241106114212.pdf",
           None, "official", "14186223d84a9f32280e73448ebeba8a930f5c9e9003eeb3c4f6455cb403cfa1", None),
    Source("iim-kozhikode/2026-28_admission-policy-pgp.pdf",
           "https://iimk.ac.in/uploads/programsmenu/PGP%20Admissions%20Policy%2026-28_20251209102809.pdf",
           "https://web.archive.org/web/20260101/https://iimk.ac.in/uploads/programsmenu/PGP%20Admissions%20Policy%2026-28_20251209102809.pdf", "wayback", "d699bfad2d154879c3c2b767ae119f37470b5631b25111e0a4b043ff67c5e2f7", None),
    Source("iim-kozhikode/2027-29_admission-policy-pgp.pdf",
           "https://iimk.ac.in/uploads/programsmenu/PGP%20Admissions%20Policy%2027-29%20(1)_20261208042925.pdf",
           None, "official", "1ac8ca816a77ac1d88bf4117df01acf669d1c05f547a454c93eff4c32749b3fa", None),
    Source("iim-lucknow/2023-25_admission-policy-pgp.pdf",
           "https://www.iiml.ac.in/hi/sites/default/files/upload/news/598597245IIML_Admission%20Policy_2023-25_CAT-2022_1%20(1).pdf",
           None, "official", "797c427186758bfea9cdac6bdce50af2fe60d2065ac890eb1c06564942ecce05", None),
    Source("iim-lucknow/2024-26_admission-policy-mba.pdf",
           "https://www.iiml.ac.in/sites/default/files/upload/news/1469691026IIML%20Admission%20Policy%202024-26_CAT-2023.pdf",
           None, "official", "ce53348cd330a5abcac7332b05ca6d56abaf193342d91822c650eabc90a03cc4", None),
    Source("iim-lucknow/2025-27_admission-policy-mba.pdf",
           "https://iiml.ac.in/sites/default/files/2024-07/IIML%20Admission%20Policy%202025-27.pdf",
           None, "official", "d86ce318a359dffb828934b804ed09b8a327d91dc565943276c5fc480064a7e3", None),
    Source("iim-lucknow/2026-28_admission-policy-mba.pdf",
           "https://www.iiml.ac.in/sites/default/files/2025-07/IIML%20Admission%20Policy%20Batch%202026-2028.pdf",
           None, "official", "3a3d9f18e436ba5e6c05f6e99a8d793bba7ec8158a994c3838995008733be0cd", None),
    Source("iim-lucknow/2027-29_admission-policy-mba.pdf",
           "https://www.iiml.ac.in/sites/default/files/2026-12/IIML%20Admission%20Policy%20Batch%202027-2029.pdf",
           None, "official", "a2729f545fc14a8cf1f30eaedf4e6b6fcb97147c2d8e723768019463679380bb", None),
    Source("iim-mumbai/2024-26_mba-admission-policy.pdf",
           "https://iimmumbai.ac.in/storage/uploads/admissions/adm-2024/MBA-IIM-Mumbai.pdf",
           None, "official", "70b4fc1bd685100535885bf413781b5445ad9c6f1300afae8c84a49a6f9e802e", None),
    Source("iim-mumbai/2025-27_mba-admission-policy_v2-nov2024.pdf",
           "https://iimmumbai.ac.in/admissions/assets/admission-policy-2025-MBA.pdf",
           None, "official", "ad250d7c7ef3e6dac0c8788b9a36404ecbdda95a167a886d7b7fe88bb7e409c3", None),
    Source("iim-mumbai/2026-28_mba-admission-policy.pdf",
           "https://iimmumbai.ac.in/admissions/assets/admission-policy-2026-MBA.pdf",
           None, "official", "02a06a05dda955e99febfbb837a9d5e9cfd72878fafd8e375149897e370b00d7", None),
    Source("iim-nagpur/2023-25_mba-admissions-policy.html",
           "https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/",
           "https://web.archive.org/web/20230530210026/https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/", "wayback", "ca8ee11849bb4b6c065b5ff62061c81344c636adf7e0e40bbfc23c6bb37bae45", None),
    Source("iim-nagpur/2024-26_mba-admissions-policy.html",
           "https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/",
           "https://web.archive.org/web/20240222113005/https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/", "wayback", "ad989185d9a6a5ccce4bf8f3818871c2703f52e23624bab3492e97c31c004cf3", None),
    Source("iim-nagpur/2025-27_mba-admissions-policy.html",
           "https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/",
           "https://web.archive.org/web/20250419082541/https://www.iimnagpur.ac.in/admissions/mba/domestic/admissions-policy/", "wayback", "e5069b965bde6723cb4f3a9707ffc258256252be5f6328df6095a4afa3f8da7c", None),
    Source("iim-nagpur/2026-28_mba-admissions-policy.html",
           "https://www.iimnagpur.ac.in/admissions/mba/admissions-policy/",
           None, "official", "89b0ef9256f0c5fbb555e545bbdbbc74727d566568652a911aa27146f28197e8", None),
    Source("iim-raipur/2023-25_pgp-admission-policy.html",
           "https://iimraipur.ac.in/admission-policy/",
           None, "official", "2a72695ebe943ada9a65245365c71884be182806f09a0977e8d632a1132ab70b", None),
    Source("iim-raipur/2024-26_pgp-admission-policy_wayback-20240503.html",
           "https://iimraipur.ac.in/admission-policy-2/",
           "https://web.archive.org/web/20240503101614/https://iimraipur.ac.in/admission-policy-2/", "wayback", "57b3b0a4adcabec6144f669475e62f88a46f26fa6346a158c52b4b7f5a919e3a", None),
    Source("iim-raipur/2025-27_mba-admission-policy_wayback-20250425.html",
           "https://iimraipur.ac.in/admission-policy-4/",
           "https://web.archive.org/web/20250425082457/https://iimraipur.ac.in/admission-policy-4/", "wayback", "b0ebae03cb6580f31aabf4b1042dab683046364204b02e20bf424aae630e6628", None),
    Source("iim-ranchi/2024-26_mba-admission-criteria.pdf",
           "https://iimranchi.ac.in/media/2024/04/MBA_2024-26.pdf",
           None, "official", "5f33ff94d4af2a9512505e5fd49b2ecb2fd2561897fcad68502597d254bac35e", None),
    Source("iim-ranchi/2025-27_admission-criteria-mba-mbaba-mbahr_2025-05-08.pdf",
           "https://iimranchi.ac.in/media/2025/05/AdmissionCriteriaMBAMBABAMBAHR_8thMay2025.pdf",
           None, "official", "f9b130dd5a1bc00ddd19917dc5c69bfe9e82d760d6f07bd2fe4f41c401b55933", None),
    Source("iim-ranchi/2026-28_admission-criteria.pdf",
           "https://iimranchi.ac.in/media/2026/04/Admission-Criteria-2026.pdf",
           None, "official", "02a63b48d4617f0f4bf67541e114307dadb8557441797c6a06db3afa4a3c6457", None),
    Source("iim-rohtak/2023-25_admission-policy.pdf",
           "https://www.iimrohtak.ac.in/panel/assets/images/admission-policy/admissionpolicy2023-25.pdf",
           "https://web.archive.org/web/20231001063924/https://www.iimrohtak.ac.in/panel/assets/images/admission-policy/admissionpolicy2023-25.pdf", "wayback", "887acdfce8df3e8ec8e64ff8f9d08c443fe9164ccc245c53c79823d28add21f5", None),
    Source("iim-rohtak/2024-26_pgp-admission-policy.pdf",
           "http://www.iimrohtak.ac.in/panel/assets/images/admission-policy/pgpadmissionpolicy2024-26.pdf",
           "https://web.archive.org/web/20231224041639/http://www.iimrohtak.ac.in/panel/assets/images/admission-policy/pgpadmissionpolicy2024-26.pdf", "wayback", "637acc419de2529fc00666ca0611406aed3fb80754e41cb7f73e42a87d321cff", None),
    Source("iim-rohtak/2025-27_pgp-admission-policy.pdf",
           "https://www.iimrohtak.ac.in/panel/assets/images/admission-policy/pgpadmissionpolicy2025-27.pdf",
           None, "official", "2240e7a66b6e17a1c4220fe50cc902e3ee020e1d2768c11d8257c1b141288939", None),
    Source("iim-rohtak/2026-28_pgp-admission-policy.pdf",
           "https://www.iimrohtak.ac.in/panel/assets/images/admission-policy/pgpadmissionpolicy2026-28.pdf",
           None, "official", "bdac3b00af3953a22d74857eb9757e425937ac55e2755e59e7425ebc740c4f67", None),
    Source("iim-sambalpur/2023-25_mba-admission-policy.pdf",
           "https://iimsambalpur.ac.in/wp-content/uploads/2023/05/MBA_Admission-Policy_2023.pdf",
           None, "official", "d173fe6e679a523a2f83c445479ade00f593d8a736652ba8d1f787a11b0b894d", None),
    Source("iim-sambalpur/2024-26_mba-admission-policy.pdf",
           "https://iimsambalpur.ac.in/wp-content/uploads/2024/01/admission-policy-mba-batch2024.pdf",
           "https://web.archive.org/web/20240423052018/https://iimsambalpur.ac.in/wp-content/uploads/2024/01/admission-policy-mba-batch2024.pdf", "wayback", "b5fe85bb6e890c3ba59c7d806a88ba2f4719d6766b2fb6a71ed2944aefd4bc0b", None),
    Source("iim-sambalpur/2025-27_mba-admission-policy.pdf",
           "https://registration.iimsambalpur.ac.in/portal/public/MBA_2025_27_Admission_Policy.pdf",
           None, "official", "a626d9f0e287a5abb813fccf7c38c3c5da6ad4b7def08e4b522d18ad0e07bc27", None),
    Source("iim-sambalpur/2026-28_mba-admission-policy.pdf",
           "https://iimsambalpur.ac.in/wp-content/uploads/2026/01/MBA-2026-28-Admission-Policy-1.pdf",
           None, "official", "98d7e02564a912fe28a03486c1066cceed9aff9caae92819b790aadec77a3f23", None),
    Source("iim-shillong/2023-25_pgp-admission-process_2022-12.pdf",
           "https://www.iimshillong.ac.in/wp-content/uploads/2022/12/Admission-Process-PGP23-25.pdf",
           "https://web.archive.org/web/20230327030713/https://www.iimshillong.ac.in/wp-content/uploads/2022/12/Admission-Process-PGP23-25.pdf", "wayback", "ed62f9871cf1017a2b5f744c5ddb8b643f5eea633ad67df07ddf8ddf14b17e32", None),
    Source("iim-shillong/2024-26_pgp-admission-process.pdf",
           "https://www.iimshillong.ac.in/wp-content/uploads/2023/11/PGP-2024-26-Admission-Process.pdf",
           None, "official", "590b64c477148110de328d409cd6cc10ce4f370357cdaab2f224fa44e0230d54", None),
    Source("iim-shillong/2025-27_pgp-admission-process.pdf",
           "https://www.iimshillong.ac.in/wp-content/uploads/2024/10/PGP-2025-27-Admission-Process.pdf",
           None, "official", "e117a797421b28cbfaa8d0333a79f1faf95e8bd0ac29bf43963a636d9de52534", None),
    Source("iim-shillong/2026-28_pgp-admission-process_2026-01.pdf",
           "https://www.iimshillong.ac.in/wp-content/uploads/2026/01/PGP-2026-28-Admission-Process.pdf",
           None, "official", "d0e519c088ed5f8afb66d83f309ec0c2a3a7bd6b2c1dbf2e306d51800b2aae2a", None),
    Source("iim-sirmaur/2023-25_mba-admission-policy.pdf",
           "https://iimsirmaur.ac.in/sites/default/files/2023-05/IIMS-MBA-Admission-Policy-2023-25%20_c.pdf",
           None, "official", "05f86e995746012df9fe395d233a7a2fa7e3e7716213a1efacc24f22c8cabe25", None),
    Source("iim-sirmaur/2025-27_mba-admission-policy_page_wayback-20250322.html",
           "https://www.iimsirmaur.ac.in/flagship-mba-admission-policy-0",
           "https://web.archive.org/web/20250322190707/https://www.iimsirmaur.ac.in/flagship-mba-admission-policy-0", "wayback", "8e536e87c5ee6f60bf587113f7571d657dfc91bebf96e7abd3d87ca7e8934edb", None),
    Source("iim-sirmaur/2025-27_mba-sap-admission-policy_page_wayback-20250421.html",
           "https://iimsirmaur.ac.in/node/2436",
           "https://web.archive.org/web/20250421104339/https://iimsirmaur.ac.in/node/2436", "wayback", "0339f5a8c1689a8a91588afd30074bdb91315e2086ef636083d1752fcc0e9c95", None),
    Source("iim-sirmaur/2026-28_mba-admission-policy_page.html",
           "https://admissions.iimsirmaur.ac.in/mba-admissions-policy-2026",
           None, "official", "bacc9cd44810ace032cf724989e9ba17541dcf6bf6c011c3d41508fa990b4c9d", None),
    Source("iim-sirmaur/2026-28_mba-sap-admission-policy_page.html",
           "https://admissions.iimsirmaur.ac.in/mba-sap-admissions-policy-2026",
           None, "official", "a39a669b3b7ece9d9f05456b5f0c24ba0cfc95575bdc8f153309bb174669c4cd", None),
    Source("iim-tiruchirappalli/2023-25_pgpm-admission-policy.html",
           "https://www.iimtrichy.ac.in/pgpm-admin-criteria",
           "https://web.archive.org/web/20230321143130/https://www.iimtrichy.ac.in/pgpm-admin-criteria", "wayback", "c19a7bbf9ddb4c9c2b492c59bd58d0460914a271407bad5b721bb6b201412ad1", None),
    Source("iim-tiruchirappalli/2024-26_pgpm-admission-policy.html",
           "https://www.iimtrichy.ac.in/pgpm-admin-criteria",
           "https://web.archive.org/web/20240713222713/https://www.iimtrichy.ac.in/pgpm-admin-criteria", "wayback", "389f14e36e3292dcad0c0f8ef3cab59efe4256883577fa2a1ee8abb1d68baecc", None),
    Source("iim-tiruchirappalli/2025-27_pgpm-admission-policy.html",
           "https://www.iimtrichy.ac.in/pgpm-admin-criteria",
           "https://web.archive.org/web/20250513222924/https://www.iimtrichy.ac.in/pgpm-admin-criteria", "wayback", "397973b6eb5343dcb5215bea16b109b45667f1d64449aa705a2fee289e1602d0", None),
    Source("iim-tiruchirappalli/2026-28_pgpm-admission-policy.html",
           "https://www.iimtrichy.ac.in/en/pgpm-admin-criteria",
           None, "official", "a77235104eccf3a8f6299bb45b2e1fc6b44c2b89547515501d4697fa6a62561d", None),
    Source("iim-udaipur/2023-25_mba-admission-policy.html",
           "https://www.iimu.ac.in/programs/mba-program/mba-admission-policy",
           "https://web.archive.org/web/20230328024855/https://www.iimu.ac.in/programs/mba-program/mba-admission-policy", "wayback", "c16b24b62265ac0781867b8b22d7c9d7be9d122bfbf8fabbcf296cdff500136c", None),
    Source("iim-udaipur/2024-26_mba-admission-policy.html",
           "https://www.iimu.ac.in/programs/mba-program/mba-admission-policy",
           "https://web.archive.org/web/20240227011949/https://www.iimu.ac.in/programs/mba-program/mba-admission-policy", "wayback", "03cfe65f2330f18dd24e07986839d0d91b3f1256847c4ffaba3182cac666525f", None),
    Source("iim-udaipur/2025-27_mba-admission-policy.html",
           "https://www.iimu.ac.in/programs/mba-program/mba-admission-policy",
           "https://web.archive.org/web/20250318041900/https://www.iimu.ac.in/programs/mba-program/mba-admission-policy", "wayback", "27940b136d12e284e104936a13b6eb5d0f98eb1821598edda6786bded8d7c05b", None),
    Source("iim-udaipur/2026-28_mba-admission-policy.html",
           "https://mba.iimu.ac.in/admissions/",
           None, "official", "f41c4dd5b75a3baf9613fc91f4c7849d6c0257b7856faa2dc862e2c88b0da6ba", None),
    Source("iim-visakhapatnam/2023-25_pgp-admissions-process.pdf",
           "https://iimv.ac.in/uploads/Admissions-Process-PGP-2023-25-april9th.pdf",
           "https://web.archive.org/web/20231021183435/https://iimv.ac.in/uploads/Admissions-Process-PGP-2023-25-april9th.pdf", "wayback", "7f7ae43fbdd87f7be060fca3fe29db4562130e77c976c4c116810b071467305a", None),
    Source("iim-visakhapatnam/2024-26_pgp-admission-process-criteria.html",
           "https://iimv.ac.in/program/pgp-adms-adm-prcs-crtra",
           "https://web.archive.org/web/20240520084319/https://iimv.ac.in/program/pgp-adms-adm-prcs-crtra", "wayback", "05ea892e103b7f3f59763055537d48fc3bfefc513acd191076ac3d7de7563e64", None),
    Source("iim-visakhapatnam/2025-27_pgp-admission-process-criteria.html",
           "https://iimv.ac.in/program/pgp-adms-adm-prcs-crtra",
           "https://web.archive.org/web/20250408145504/https://iimv.ac.in/program/pgp-adms-adm-prcs-crtra", "wayback", "5eda5edcd4c0bb6c78d4157255f1f254e07c940b1a77938827c806726140aeeb", None),
    Source("iim-visakhapatnam/2026-28_pgp-admission-process-criteria.html",
           "https://www.iimv.ac.in/programs/pgp/admissions/pgp-adms-adm-prcs-crtra",
           None, "official", "f4a3b0104ec96adcd1c9dc54e8ad8396aedcb4be45a16cd01f745ced10bc1f46", None),
]
SOURCE_BY_PATH = {s.path: s for s in SOURCES}


@dataclass(frozen=True)
class Table:
    bq_name: str
    grain: tuple[str, ...]

    @property
    def parquet(self) -> str:
        return f"{self.bq_name}.parquet"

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


GRAIN = ("admission_cycle", "institute_code", "process", "programme", "stage",
         "category", "pwd", "gender_pool", "sub_pool")
TABLES = [Table("cat_fact_cutoffs", GRAIN)]

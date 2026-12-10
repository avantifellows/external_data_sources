"""
COAP (IIT / IISc M.Tech) GATE cut-off documents — provenance registry, the single
source of truth for every raw file this pipeline reads or archives.

COAP (Common Offer Acceptance Portal) is only where candidates accept M.Tech
offers; each IIT / IISc publishes its own cut-off document (or none). Every
document below was fetched from the institute's own domain, or — when that host
was unreachable — from the Wayback Machine's raw capture of the official URL
(source_kind 'official_via_archive', owner-approved; both URLs kept).

has_values=True  -> transcribed into transcribed/<stem>.csv and loaded.
has_values=False -> read and archived but not loaded; `note` says why (index
                    pages, brochures used for programme names, non-cut-off files,
                    pages with named candidate lists that were NOT downloaded).

GCS layout:
    gs://avantifellows-external-data/coap/raw/<file>
    gs://avantifellows-external-data/coap/transcribed/<stem>.csv
    gs://avantifellows-external-data/coap/clean/coap_fact_cutoffs.parquet
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
TRANSCRIBED = ROOT / "transcribed"

GCS_BUCKET = "avantifellows-external-data"
GCS_PREFIX = "coap"

BQ_PROJECT = "avantifellows"
BQ_DATASET = "external_data_sources"
BQ_LOCATION = "asia-south1"

FETCHED_ON = "2026-12-10"

INSTITUTES = {
    "iisc": "Indian Institute of Science, Bengaluru",
    "iitb": "Indian Institute of Technology Bombay",
    "iitbbs": "Indian Institute of Technology Bhubaneswar",
    "iitbhilai": "Indian Institute of Technology Bhilai",
    "iitbhu": "Indian Institute of Technology (BHU) Varanasi",
    "iitd": "Indian Institute of Technology Delhi",
    "iitdh": "Indian Institute of Technology Dharwad",
    "iitg": "Indian Institute of Technology Guwahati",
    "iitgn": "Indian Institute of Technology Gandhinagar",
    "iitgoa": "Indian Institute of Technology Goa",
    "iith": "Indian Institute of Technology Hyderabad",
    "iitj": "Indian Institute of Technology Jodhpur",
    "iitjammu": "Indian Institute of Technology Jammu",
    "iitk": "Indian Institute of Technology Kanpur",
    "iitkgp": "Indian Institute of Technology Kharagpur",
    "iitm": "Indian Institute of Technology Madras",
    "iitmandi": "Indian Institute of Technology Mandi",
    "iitp": "Indian Institute of Technology Patna",
    "iitpkd": "Indian Institute of Technology Palakkad",
    "iitr": "Indian Institute of Technology Roorkee",
    "coap": "COAP portal (not an institute)",
}


@dataclass(frozen=True)
class Doc:
    file: str
    institute_code: str
    official_url: str
    sha256: str
    archive_url: str = ""
    source_kind: str = "official"
    note: str = ""

    @property
    def has_values(self) -> bool:
        return (TRANSCRIBED / (Path(self.file).stem + ".csv")).exists()


DOCS = [
    Doc('Information-Brochure-COAP2025.pdf', 'coap',
        'https://gate.iisc.ac.in/coap2025/data/Information-Brochure-COAP2025.pdf',
        '185675930e32a4722b4a41112f0da8708edae501e19e599b3201cc592a0a99e8', archive_url='', source_kind='official'),
    Doc('coap2025_iisc_downloads_page.html', 'coap',
        'https://gate.iisc.ac.in/coap2025/downloads.php',
        '7da67b3087a642e418c95e22a3ecae4d7ae56fed0c00c368d074c449254b9b22', archive_url='', source_kind='official'),
    Doc('iisc_2021_09_CP-cutoff-2021-MTech-MDes-2021.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2021/09/CP-cutoff-2021-MTech-MDes-2021.pdf',
        '462f9c4723a065742c44db69b440467e252c95b782e921ab968c78afeeacb4d0', archive_url='', source_kind='official'),
    Doc('iisc_2021_09_Direct-MTech-2021.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2021/09/Direct-MTech-2021.pdf',
        'a5de18c2d01a568e9aa3d3fa83dcb0f593abe13ed13f721aa59e2052a4611dee', archive_url='', source_kind='official'),
    Doc('iisc_2023_04_Revised-Cutoff-report-M-tech-m-des.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2023/04/Revised-Cutoff-report-M-tech-m-des.pdf',
        '5ef4ad8cf1336b4ca5bca1e01bb8ef67df20e4ec2e2c145c26c195c5a246a3ba', archive_url='', source_kind='official'),
    Doc('iisc_2024_03_2023-M-tech-GATE-Min-Max.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2024/03/2023-M-tech-GATE-Min-Max.pdf',
        '8250319937cb36ed939e979638083e9460c26376a36e34d15e166de9596c1755', archive_url='', source_kind='official'),
    Doc('iisc_2024_03_GATE-2022-M-tech-Min-Max.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2024/03/GATE-2022-M-tech-Min-Max.pdf',
        '2cc10eecbd7c3cdf8e41c9d27f9bb03d498ee29f62ca939f864802783e2141c0', archive_url='', source_kind='official'),
    Doc('iisc_2024_04_Cutoff-report-M.TechM_.Des_.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2024/04/Cutoff-report-M.TechM_.Des_.pdf',
        '71bd12fdf001e79a70a92f24f9c5c54bdc84100b5b4dc1c770e8119356f93022', archive_url='', source_kind='official'),
    Doc('iisc_2024_06_GATE-HIGH_LOW.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2024/06/GATE-HIGH_LOW.pdf',
        '82b1b723fc693c0b699c1a176de9a5716946741535fa2394ce3cb08bfddc931f', archive_url='', source_kind='official'),
    Doc('iisc_2025_04_Revised-Cut-off-Report-M.Tech-M.Des-2025.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2025/04/Revised-Cut-off-Report-M.Tech-M.Des-2025.pdf',
        '77793c1518c6bca264d468e4010ffec60e15b3161b0c5bf5c7e36b56f8de6d5e', archive_url='', source_kind='official'),
    Doc('iisc_2025_06_M.Tech-M.Des-Admission-Cutoff-2025.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2025/06/M.Tech-M.Des-Admission-Cutoff-2025.pdf',
        'a3734dc231d7219676505cf09dbf6f67c1be32910308d86d170204f2af71452b', archive_url='', source_kind='official'),
    Doc('iisc_2026_04_MTech_MDes_cutoff_2026.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2026/04/MTech_MDes_cutoff_2026.pdf',
        '1ae1cf6c770e930f4b86e611d0b65ccef9467320a1d746340e9441c36d8ab62d', archive_url='', source_kind='official'),
    Doc('iisc_2026_08_Min-Max-MTech-GATE_CFTI.pdf', 'iisc',
        'https://iisc.ac.in/wp-content/uploads/2026/08/Min-Max-MTech-GATE_CFTI.pdf',
        '3ed0fe637d4152712dfef408624f34ac47be720983695d53f795fd54c74cfb5f', archive_url='', source_kind='official'),
    Doc('iisc_cut-off-report-and-gate-score-of-previous-years.html', 'iisc',
        'https://iisc.ac.in/admissions/cut-off-report-and-gate-score-of-previous-years/',
        'ca8c5b895a6ceeefd435a4c9468724e026afd4e3cea234eda2b149ca22e5ea89', archive_url='', source_kind='official'),
    Doc('iitb_GATEscoreoflastcandidate2020-21.pdf', 'iitb',
        'https://www.iitb.ac.in/newacadhome/GATEscoreoflastcandidate2020-21.pdf',
        'ac22a8af9c1dd335583d0fb32a611a4eaaa8f9637b8c27fb8d9cfae06a57ae0d', archive_url='https://web.archive.org/web/20211025043408/https://www.iitb.ac.in/newacadhome/GATEscoreoflastcandidate2020-21.pdf', source_kind='official_via_archive'),
    Doc('iitbbs_GATE-Score-of-Last-admitted-Candidate-MTech-2026-27.pdf', 'iitbbs',
        'https://www.iitbbs.ac.in/wp-content/uploads/2026/08/GATE-Score-of-Last-admitted-Candidate-MTech-2026-27.pdf',
        'b9770984771679d83a5f0af0a3e3c93460eae1964edec95a1e8448f8bcb850cd', archive_url='', source_kind='official'),
    Doc('iitbbs_list-of-selected-and-wait-listed-2025-26.html', 'iitbbs',
        'https://www.iitbbs.ac.in/index.php/list-of-selected-and-wait-listed-candidates-for-m-tech-admission-2025-26/',
        '8ebe7e6d378be896bfa1c0fc0307d5978afc064576832992024a620faf922d55', archive_url='', source_kind='official'),
    Doc('iitbhilai_cutoff_mtech_2025.pdf', 'iitbhilai',
        'https://iitbhilai.ac.in/index.php?pid=cutoff_mtech_2025',
        'aae142c2a551bde53001d08826124737f838c7b6f02113089a894a203aa3e8c2', archive_url='', source_kind='official'),
    Doc('iitbhu_mtech_admission_through_coap25_gate_cuttoff_scores.pdf', 'iitbhu',
        'https://www.iitbhu.ac.in/contents/institute/admin/doc/mtech_admission_through_coap25_gate_cuttoff_scores.pdf',
        '582269a09176178e68fa60a876d4ed5538cb9bc142a18e8db15f93e3b5d3310b', archive_url='', source_kind='official'),
    Doc('iitd_GATE_Score.xlsm', 'iitd',
        'https://owncloud.iitd.ac.in/nextcloud/index.php/s/wX3YLk9AetDcwGD/download',
        '762dc4f271b91c88703d07bbd3be9e837b58a50e2c908523290a1ac25a2bc04f', archive_url='', source_kind='official'),
    Doc('iitd_owncloud_share_page.html', 'iitd',
        'https://owncloud.iitd.ac.in/nextcloud/index.php/s/wX3YLk9AetDcwGD',
        '340ff2156958fe803649974ae5ebcd03adf9644bf453ffe55d1fd31b79eaaf9a', archive_url='', source_kind='official'),
    Doc('iitdh_2025-08_2022-23_M.Tech_._Admissions_Cutoffs.pdf', 'iitdh',
        'https://www.iitdh.ac.in/sites/default/files/2025-08/2022-23%20M.Tech_.%20Admissions_Cutoffs.pdf',
        '3f4628fde5e589e03d09b9c0fbae2cc6c9fb27bc3b365c5e7ddd746afd6c1cb5', archive_url='', source_kind='official'),
    Doc('iitdh_2025-08_2023-24_M.Tech_._Admission_cutoffs.pdf', 'iitdh',
        'https://www.iitdh.ac.in/sites/default/files/2025-08/2023-24%20M.Tech_.%20Admission_cutoffs.pdf',
        '074ea8c9e04ced19e1f28853a7409a35dd8f70d17486ebc840b3eed21e3fb388', archive_url='', source_kind='official'),
    Doc('iitdh_2025-08_2024-25_M.Tech_Admissions_Cutoffs.pdf', 'iitdh',
        'https://www.iitdh.ac.in/sites/default/files/2025-08/2024-25%20M.Tech%20Admissions_Cutoffs.pdf',
        'f1b52a095735e3c8978b030ae6b818c7a4ef5f40117eaa8f9b71b883de1c5b79', archive_url='', source_kind='official'),
    Doc('iitdh_2025-08_M.Tech_2025-26_Admissions_cutoffs_Final.pdf', 'iitdh',
        'https://www.iitdh.ac.in/sites/default/files/2025-08/M.Tech%202025-26%20Admissions_cutoffs_Final.pdf',
        'db10dc5d247acb8de66a43730f6f052de75f24d08b19e46bd8225cb755bbdd84', archive_url='', source_kind='official'),
    Doc('iitdh_2026-08_M.tech_._Cutoffs-_Autumn_2026-27_(1).pdf', 'iitdh',
        'https://www.iitdh.ac.in/sites/default/files/2026-08/M.tech_.%20Cutoffs-%20Autumn%202026-27%20%281%29.pdf',
        '1832f0f5696fe01b09eb99eb87382a2fd1ff12f0694870b0b48ea9b9910b5d54', archive_url='', source_kind='official'),
    Doc('iitdh_admission-cutoff-history.html', 'iitdh',
        'https://www.iitdh.ac.in/admission-cutoff-history',
        '2f4ed537baf1766edaff83c39f5dbc847db3887fcbbf41d66617adc73cb255af', archive_url='', source_kind='official'),
    Doc('iitg_COAP_IITG_2025.pdf', 'iitg',
        'https://academic.iitg.ac.in/acad/Notice/COAP_IITG_2025.pdf',
        '73e7142fb5c30f43fd747fd045f2f9f328ea773deaf4507a5efea66cb5bf1ca9', archive_url='', source_kind='official'),
    Doc('iitgn_GATE_coap_cutoff.pdf', 'iitgn',
        'https://iitgn.ac.in/assets/pdfs/GATE_coap_cutoff.pdf',
        '32b6d76e62f3e6737fb316cff33f283deced7a7abfee38904b912c9ed7d39236', archive_url='', source_kind='official'),
    Doc('iitgoa_GATE-Cut-off-2026.pdf', 'iitgoa',
        'https://iitgoa.ac.in/wp-content/uploads/GATE-Cut-off-2026.pdf',
        'a5ebe1ed9bcbb8f41d351acbb60c7554f21a3308b75b95fe62edf7035f55d473', archive_url='', source_kind='official'),
    Doc('iitgoa_GATE-Cut-off.pdf', 'iitgoa',
        'https://iitgoa.ac.in/wp-content/uploads/GATE-Cut-off.pdf',
        '66613238ea8c73ef7670f5e8ba9b0ba40d24c52eca7c92d4a994bbb81df97aa1', archive_url='', source_kind='official'),
    Doc('iitgoa_post-graduate.html', 'iitgoa',
        'https://iitgoa.ac.in/post-graduate/',
        '7da5fcca8a2b276980004255fa462e21f00ff400fd645f6f8e7294299afd720e', archive_url='', source_kind='official'),
    Doc('iith_COAP-Round-wise-GATE-data.pdf', 'iith',
        'https://iith.ac.in/assets/files/others/COAP-Round-wise-GATE-data.pdf',
        '89adf8ffb99548529070dce2d225a8e1478273d29eb7db02e05f2cd326794f06', archive_url='', source_kind='official'),
    Doc('iitj_Round-wise-GATE-Cutoff-COAP-2025.pdf', 'iitj',
        'https://www.iitj.ac.in/PageImages/Gallery/09-2025/Round-wise-GATE-Cutoff-COAP-2025-638929382412789540.pdf',
        'd77e2af88291d20b4d1903ac60e3018de36b6dd7085384993e022a5089c762eb', archive_url='', source_kind='official'),
    Doc('iitjammu_MTech_Adm_2025_Cut_off.pdf', 'iitjammu',
        'https://iitjammu.ac.in/Programme/pgadmissions/2025/MTech%20Adm%202025%20Cut%20off.pdf',
        '414750a538d15c4daf011ec931e22630e3a275e846dcdb1deab3758f8218a022', archive_url='', source_kind='official'),
    Doc('iitk_che_mtech_coap.html', 'iitk',
        'https://www.iitk.ac.in/che/mtech_coap.html',
        '04926604e31cd4abe6409c50964011adaf9b6314536aa3eb706b0df4c8e76552', archive_url='', source_kind='official'),
    Doc('iitk_che_mtech_coap26.html', 'iitk',
        'https://www.iitk.ac.in/che/mtech_coap26.html',
        '0a7bb8cdad3d1f6a68f494a09cf48da59ac6afa0ff3ce0f38ae8ddc304237cdf', archive_url='', source_kind='official'),
    Doc('iitk_doaa_New_PG_students_25-26_Sem_I.pdf', 'iitk',
        'https://iitk.ac.in/doaa/data/New_PG_students_25-26_Sem%20I.pdf',
        '3fb68a877d3c2a67ddf3effdcb1dbaffdc728d45f7960ab930d5adb1e8a058bf', archive_url='', source_kind='official'),
    Doc('iitk_see_COAP-2024-Category-wise-cutoff-for-M.Tech_Students.pdf', 'iitk',
        'https://iitk.ac.in/see/data/COAP-2024-Category-wise-cutoff-for-M.Tech_Students.pdf',
        '078b8d84c8148f263482b639516c0ec58683c15f8e4774ac126a4ac180037ddb', archive_url='', source_kind='official'),
    Doc('iitkgp_JMP2021_Cutoff_marks.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2021_Cutoff_marks.pdf',
        'c895e2902cedfc7b9cbbf17e3d7d70b600d22dcd61b51767bd9b0800d23e88fe', archive_url='https://web.archive.org/web/20251113170852/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2021_Cutoff_marks.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP2022_Cutoff_score.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2022_Cutoff_score.pdf',
        'b7e5f7f0562e43086ff460ffb977b8e6c232e65fd677559e705aa2b6f245bb66', archive_url='https://web.archive.org/web/20251113165701/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2022_Cutoff_score.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP2025_cutoff.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2025_cutoff.pdf',
        'cc75b9b9a834f80dad5daff5b15d3874b85b5ac4cb1ef414edac3e425f9399f9', archive_url='https://web.archive.org/web/20251104171125/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP2025_cutoff.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_2023_Cutoff_score.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_2023_Cutoff_score.pdf',
        '5df6cdb42f50e41f9330de2466056b261b6d9445209828178344bfcd749e6b65', archive_url='https://web.archive.org/web/20251113182803/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_2023_Cutoff_score.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_Cut-off_2024.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_Cut-off_2024.pdf',
        'c324242a0974b8fd31feb03a14cc739558ccf93e66609a1e1b6111ac99b5590a', archive_url='https://web.archive.org/web/20251113164500/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_Cut-off_2024.pdf', source_kind='official_via_archive'),
    Doc('iitm_M.Tech.2024_Cutoff.pdf', 'iitm',
        'https://mtechadm.iitm.ac.in/pdfs/M.Tech.2024_Cutoff.pdf',
        '725e7530aa47a24421755f5fb13f514cc0901cc39a4de806bafe31dbbe5f672a', archive_url='', source_kind='official'),
    Doc('iitm_M.Tech.2025_Cutoff.pdf', 'iitm',
        'https://mtechadm.iitm.ac.in/pdfs/M.Tech.2025_Cutoff.pdf',
        '700a990569dcc9e9a0c24891902923c18c41192b7a8cad009efe730c6a941e10', archive_url='', source_kind='official'),
    Doc('iitm_M.Tech.2026_Cutoff.pdf', 'iitm',
        'https://mtechadm.iitm.ac.in/pdfs/M.Tech.2026_Cutoff.pdf',
        'a1c748076fbb077258fe9ab05452c6ad9f5354e64c871a27a91b9e8634e574c6', archive_url='', source_kind='official'),
    Doc('iitm_Mtech_IB_2026.pdf', 'iitm',
        'https://mtechadm.iitm.ac.in/pdfs/Mtech_IB_2026.pdf',
        '48e1af1f8e48f973328d457a8e4b54a48ffe42298ce2e81149f020bfc2ba5b51', archive_url='', source_kind='official'),
    Doc('iitmandi_Annexure_A_Opening_Closing_Score_offered_Round_wise.pdf', 'iitmandi',
        'https://iitmandi.ac.in/pdf/admissions/Annexure_A_Opening_Closing_Score_offered_Round_wise.pdf',
        '0542453a30694dcd37e05568809c5d01c92c7cf0f25ae206407defbb85778dbd', archive_url='', source_kind='official'),
    Doc('iitmandi_Annexure_B_Cutt_Off_Score_COAP_2026_27.pdf', 'iitmandi',
        'https://iitmandi.ac.in/pdf/admissions/Annexure_B_Cutt_Off_Score_COAP_2026_27.pdf',
        'a6d9a994f04c40f139b39c991b6edb88e39a1ae7e2dc3d37f47b731eab5bd164', archive_url='', source_kind='official'),
    Doc('iitmandi_pg-admissions.html', 'iitmandi',
        'https://iitmandi.ac.in/admissions/pg-admissions',
        'f0bde2294e0b7b06d9f1d6094cdd64422d09e3b82f99469ae1e05aab8308656a', archive_url='', source_kind='official'),
    Doc('iitp_gate-category-wise-cut-off-score-2025-2026.html', 'iitp',
        'https://www.iitp.ac.in/?view=article&id=2564:gate-category-wise-cut-off-score-2025-2026&catid=18',
        '53950a3a31f9a69650cc1edb7cf85cb8a9e3ee1e3d03d006a41b9a57f7fea4e4', archive_url='', source_kind='official'),
    Doc('iitpkd_M.Tech_GATE_Cut_off_AY_2026-27.pdf', 'iitpkd',
        'https://pgadmit.iitpkd.ac.in/sites/pg-admission.iitp-portal.local/files/2026-08/M.%20Tech.%20GATE%20Cut%20off%20%28AY%202026-27%29.pdf',
        '546e1e98f73c1b12710db25516a20c9d85107ba7a183f66ee276725224e99d7c', archive_url='', source_kind='official'),
    Doc('iitpkd_mtech-cut.html', 'iitpkd',
        'https://pgadmit.iitpkd.ac.in/mtech-cut',
        '95fe74b1de2074071e5be3fde521ce6c28da355b6a15e52690c519d7ff5c2fbb', archive_url='', source_kind='official'),
    Doc('iitr_Normalized_GATE_marks_of_Last_offered_candidate_in_2025.pdf', 'iitr',
        'https://iitr.ac.in/Academics/static/Admission/PG/M.Tech/2025/Normalized_GATE_marks_of_Last_offered_candidate_in_2025.pdf',
        '5a041d13647ab90f4b2dc34498fb1a2cf3a005d423e4c33e2c5b05445ef7f8ca', archive_url='', source_kind='official'),
    Doc('iitkgp_Brochure_2021.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/docs/Brochure_2021.pdf',
        'a726a95c6c0e61d9ebd14752b31f0ddba0aaeb27c1362144e86fd4ad11c0bfc3', archive_url='https://web.archive.org/web/20240615203010/https://gateoffice.iitkgp.ac.in/jmp/docs/Brochure_2021.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_Brochure_Final.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_Final.pdf',
        'e683ffebad8869ab7c6e5ce0fa1af01a92aa8468ec25f4c2c89c9f7e61c2186e', archive_url='https://web.archive.org/web/20220404044307/https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_Final.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_Brochure_2023_24_v4.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_2023_24_v4.pdf',
        '01a387a3c8e99d7b99c95b0af3c06b2ce720292a1d25388941f472b70569fc3b', archive_url='https://web.archive.org/web/20240705122623/https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_2023_24_v4.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_Brochure_2024_25_Final.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_2024_25_Final.pdf',
        '8c280a2f26338ef9bff23c5273e5512566468a2b30145a864b80fd2d225bf73f', archive_url='https://web.archive.org/web/20240327014306/https://gateoffice.iitkgp.ac.in/jmp/docs/JMP_Brochure_2024_25_Final.pdf', source_kind='official_via_archive'),
    Doc('iitkgp_JMP_Brochure_2025_26.pdf', 'iitkgp',
        'https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_Brochure_2025_26.pdf',
        'd50f32a709563b95aca0a95b7607c0dde4fe06da3045b8520dfae3ff85dc81a1', archive_url='https://web.archive.org/web/20250428193242/https://gateoffice.iitkgp.ac.in/jmp/d/docs/JMP_Brochure_2025_26.pdf', source_kind='official_via_archive'),
    Doc('iitd_CoS-2025-26_General-Rules.pdf', 'iitd',
        'https://home.iitd.ac.in/uploads/General%20Information/CoS-02025-56__General-Rules__03-02-2026.pdf',
        '45d1e2fcf24d7f122a83540d78d409c63d76e64fda11c7532a538658212423bf'),
]
DOC_BY_FILE = {d.file: d for d in DOCS}

# Why a registered document has no rows (has_values False). Checked by build_clean.py.
NOT_LOADED = {
    "Information-Brochure-COAP2025.pdf": "COAP 2025 brochure: rules of the offer portal, no cut-offs.",
    "coap2025_iisc_downloads_page.html": "COAP 2025 downloads page: the official list of institute-wise cut-off links.",
    "iisc_cut-off-report-and-gate-score-of-previous-years.html": "IISc index page linking the cut-off PDFs.",
    "iitbbs_list-of-selected-and-wait-listed-2025-26.html": "IIT Bhubaneswar 2025: only named selected / wait-listed lists (personal data, not downloaded).",
    "iitd_owncloud_share_page.html": "IIT Delhi share page for the GATE Score workbook.",
    "iitdh_admission-cutoff-history.html": "IIT Dharwad index page.",
    "iitgoa_post-graduate.html": "IIT Goa index page.",
    "iitk_doaa_New_PG_students_25-26_Sem_I.pdf": "Linked as IIT Kanpur's COAP 2025 entry but it is a PG orientation notice, not cut-offs.",
    "iitm_Mtech_IB_2026.pdf": "IIT Madras 2026 brochure: source of programme names for the IITM code columns.",
    "iitmandi_pg-admissions.html": "IIT Mandi index page.",
    "iitp_gate-category-wise-cut-off-score-2025-2026.html": "IIT Patna article is JavaScript-rendered; the saved HTML has no table.",
    "iitpkd_mtech-cut.html": "IIT Palakkad index page.",
    "iitkgp_Brochure_2021.pdf": "IIT KGP JMP 2021 brochure: programme names for the cut-off codes; Major/Minor seat matrix.",
    "iitkgp_JMP_Brochure_Final.pdf": "IIT KGP JMP 2022 brochure: programme names for the cut-off codes.",
    "iitkgp_JMP_Brochure_2023_24_v4.pdf": "IIT KGP JMP 2023 brochure: programme names for the cut-off codes.",
    "iitkgp_JMP_Brochure_2024_25_Final.pdf": "IIT KGP JMP 2024 brochure: programme names for the cut-off codes.",
    "iitkgp_JMP_Brochure_2025_26.pdf": "IIT KGP JMP 2025 brochure: programme names for the cut-off codes.",
    "iitd_CoS-2025-26_General-Rules.pdf": "IIT Delhi Courses of Study 2025-26: M.Tech programme codes -> names (for the held-back workbook).",
    "iitd_GATE_Score.xlsm": ("HELD BACK (transcribed/held_back/iitd_GATE_Score.csv, 232 rows): the workbook prints no year "
                             "or title, IIT Delhi's own brochures use this exact layout for shortlisting cut-offs ('As per "
                             "shortlisting criteria') while many cells look like last-offer scores, and several rows are "
                             "misaligned. Stage cannot be stated honestly, so it is not loaded."),
}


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
    Table("coap_fact_cutoffs", "coap_fact_cutoffs.parquet",
          ("institute_code", "year", "stage", "round", "department", "program_name", "program_code",
           "specialisation", "applicant_pool", "gate_paper", "category_raw", "value_label")),
]

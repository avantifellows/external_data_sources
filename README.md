# external_data_sources

Ingestion pipelines for external (non-Avanti) public datasets that we load into
BigQuery for analysis. One folder per upstream source.

## Sources

| Source | Folder | Status | Description |
|---|---|---|---|
| PLFS (India) | [`plfs/`](plfs/) | Active | Periodic Labour Force Survey — MoSPI unit-level microdata across 11 releases (2018-19 → CY2025). Heavy local parsing → 6 `plfs_*` tables. |
| NIRF (India) | [`nirf/`](nirf/) | Active ⚠️ | National Institutional Ranking Framework — rankings + admissions/placements/strength data, top-200 institutes across 9 disciplines, 2016-2025. Engineering, Medical, University and College come first-party from nirfindia.org (ranking pages + per-institute DCS PDFs); the other categories are a Dataful parquet → dedup/rebuild. → GCS → BQ → 9 `nirf_*` tables. **⚠️ The Dataful half (a paid Factly product, not NIRF directly) has known coverage limits — read [`nirf/README.md`](nirf/README.md#known-limitations) before analysing.** |
| JNV (entrance + board) | [`jnv/`](jnv/) | Active | JEE Mains + Advanced, NEET, JNVST selection test (2018), EI Asset Test, and CBSE 10th/12th board results for Jawahar Navodaya Vidyalaya students. → 6 tables: `jnv_fact_jee_results`, `jnv_fact_neet_results`, `jnv_fact_selection_test_results`, `jnv_fact_ei_asset_test_results`, `jnv_fact_board_results_10th`, `jnv_fact_board_results_12th`. |
| UDISE+ (India) | [`udise/`](udise/) | Active | Unified District Information System for Education — school enrolment by state × management × category × location × class × gender, AY 2024-25 (dashboard export, reshaped wide→long). Parse → GCS → BQ → 1 `udise_fact_enrolment` table. |
| Dakshana | [`dakshana/`](dakshana/) | Active | (1) Navodaya CoE Selection Test (NCST) results — scores, demographics, and coaching preferences for JNV students across 2022–2025, conducted jointly by Dakshana Foundation, ENF, and Avanti; (2) Dakshana's self-reported JEE-Main + NEET result sheets — the authoritative record of who was a Dakshana student and at which CoE. → 2 tables: `dakshana_fact_ncst_results`, `dakshana_fact_reported_results`. |
| NVS NCST | [`nvs/`](nvs/) | Active | NCST results from 2026 onward — first year the test was conducted at national scale by NVS directly (Dakshana set the paper). ~43k students with richer data: per-subject raw scores, household wealth, academic history. Block 1 columns match `dakshana_fact_ncst_results` for cross-year UNIONs. From the 2027 cycle also the Screening stage (4 Oct 2026, 46,191 registered) with the three agencies' shortlist for the main test. → 2 tables: `nvs_fact_ncst_results`, `nvs_fact_ncst_screening`. |
| UBSE (Uttarakhand) | [`ubse/`](ubse/) | Active | Uttarakhand Board of School Education Grade 10 and Grade 12 board exam results (2026+). Long format — one row per student per subject. → 2 tables: `ubse_fact_grade10_results`, `ubse_fact_grade12_results`. |
| Punjab SCERT | [`pb_scert/`](pb_scert/) | Active | SOE & RSMS Admission Test merit list for Punjab Schools of Eminence and Meritorious Schools (Class 11 admissions, AY 2024-25 to 2026-27, ~326k records). → 1 table: `pb_scert_fact_soe_rsms_admission_merit_list`. |
| JoSAA | [`josaa/`](josaa/) | Active | JoSAA engineering seat-allotment cutoffs — opening and closing ranks for every IIT/NIT/IIIT/GFTI seat bucket, all rounds, 2016 → latest (464,496 rows). → 1 table: `josaa_fact_cutoffs`. |
| NAS (India) | [`nas/`](nas/) | Active | National Achievement Survey 2021 (NCERT) — student achievement performance and proficiency for grades 3/5/8/10 at state level, by management and location. Student-weighted national rollup included as `state='All India'`. → 1 table: `nas_fact_state_proficiency`. |
| AICTE (India) | [`aicte/`](aicte/) | Active | AICTE technical-education intake data — approved intake, enrolment, passouts, placements, and institution counts for 6 streams (Engineering, Management, MCA, Pharmacy, Architecture, Hotel Management), AY 2012-13 → 2022-23. Three cuts: national, state, institution-type. → 1 table: `aicte_fact_intake`. |
| NMC (India) | [`nmc/`](nmc/) | Active | National Medical Commission MBBS seat matrix 2024-25 — all ~780 MBBS medical colleges (incl. AIIMS & JIPMER) with state, district, university, management, year of inception, and annual UG seat intake. PDF parse → GCS → BQ. → 1 table: `nmc_fact_mbbs_seats`. |
| NDC (India) | [`ndc/`](ndc/) | Active | National Dental Commission college search — all 330 BDS dental colleges with address, year established, Govt/Private, administering body, attached hospital, website, 2025-26 BDS seats, and 2026-27 seats by course × speciality from each college's details page. Web fetch → GCS → BQ. → 2 tables: `ndc_dim_dental_colleges`, `ndc_fact_dental_seats`. |
| ACPMEC (Gujarat) | [`acpmec/`](acpmec/) | Active | Gujarat admission committees (medadmgujarat.org) — 2026-27 institute lists for BDS, BAMS, BHMS, B.Sc. Nursing and allied health degrees (physiotherapy, optometry, OT, P&O, audiology, naturopathy): type, university, intake, tuition fee; and 2025-26 last ranks (nursing & allied merit rank by round 1-8; MBBS / BDS / BAMS / BHMS NEET score, rank, percentile). PDF tables → GCS → BQ. → 2 tables: `acpmec_dim_institutes`, `acpmec_fact_last_ranks`. |
| MoE Board Results | [`moe/`](moe/) | Active | Indian school board exam results (Class X + XII) from MoE RSHSE PDFs — pass figures across all 41–58 boards by year, gender, social category, and Class XII stream (2020–2024, no 2023 edition). PDF parse → GCS → BQ. → 1 table: `moe_fact_board_exam_results`. |
| AISHE (India) | [`aishe/`](aishe/) | Active | All India Survey on Higher Education (MoE). Two pipelines: (1) Student enrolment + graduates from the Final Reports, 2015-16 → 2021-22, parsed from BOTH the Excel editions (2019-20 on) and the PDF editions (the only edition before that) → `aishe_fact_higher_ed_students`; (2) Live institution directory from the AISHE HE Directory dashboard → 5 dim tables: `aishe_dim_colleges` (53k), `aishe_dim_universities` (1.4k), `aishe_dim_standalone_institutions` (17k), `aishe_dim_research_institutions` (279), `aishe_dim_pm_vidyalaxmi_eligible_institutions` (1k). |
| Jamia UG (CUET) | [`jamiaug/`](jamiaug/) | Active | Jamia Millia Islamia 2025-26 — cut-off marks (of 250, one CUET paper) per programme × selection list × JMI category, 9 CUET programmes. pdfplumber → GCS → BQ → 1 `jamiaug_fact_cutoffs` table. 118 rows. |
| JNU UG (CUET) | [`jnuug/`](jnuug/) | Active | JNU B.A. (Hons.) foreign languages 2025-26 — cut-off rank and marks (of 100) per list × seat code (Code-I/II) × programme × category, 10 programmes, 4 lists. pdfplumber → GCS → BQ → 1 `jnuug_fact_cutoffs` table. 279 rows. |
| KCET (Karnataka) | [`kcet/`](kcet/) | Active | Karnataka CET cutoffs — closing ranks for every (college, course, category) seat bucket, engineering + pharmacy + agriculture. 14 KEA PDFs → parse → GCS → BQ → 1 `kcet_fact_cutoffs` table. 15,372 rows, 2025 Round 3. |
| MHT-CET (Maharashtra) | [`mhtcet/`](mhtcet/) | Active | Maharashtra CAP cutoffs — closing ranks and the percentile / score printed with them, per (college, choice code, domicile pool, category) across 4 streams (engineering, pharmacy, architecture, B.Design), state-quota and All India seats. CET Cell CAP PDFs → fetch + parse (in-repo) → GCS → BQ → 1 `mhtcet_fact_cutoffs` table. 62,410 rows, 948 colleges, 2025-26. |
| GUJCET / ACPC (Gujarat) | [`gujcet/`](gujcet/) | Active | Gujarat ACPC admission cutoffs — last admitted rank **and** percentile-equivalent composite score per (institute, course, category), for engineering (2025-26) and pharmacy (2024-25). ACPC closure PDFs → parse → GCS → BQ → 1 `gujcet_fact_cutoffs` table. 2,487 rows, 133 + 118 institutes. |
| IISER (IAT) | [`iiser/`](iiser/) | Active | IISER round-wise closing ranks — IAT **overall** rank per (round, programme, category) incl. PwD columns, 9 rounds, 13 programmes across 7 IISERs. Admissions-site PDF → parse → GCS → BQ → 1 `iiser_fact_cutoffs` table. 495 rows. |
| JAC Chandigarh | [`jacchd/`](jacchd/) | Active | JAC Chandigarh first-year B.E./B.Arch opening and closing ranks, 2026 (Rounds 1-3, Special, SPOT) — CCET, CCA and Panjab University's UIET, Dr. SSB UICET, UIET Hoshiarpur. Team-transcribed sheet of the JAC portal → normalise → GCS → BQ → 1 `jacchd_fact_cutoffs` table. 787 rows; `rank_basis` separates JEE Main Paper 1 / Paper 2 / Defence-Sports merit positions. |
| JAC Delhi | [`jacdelhi/`](jacdelhi/) | Active | JAC Delhi B.Tech / B.Arch closing JEE Main ranks, 2024-2026 (Rounds 1-5; 2026 Rounds 1-4) — DTU, NSUT, IGDTUW, IIIT-Delhi, DSEU (no DSEU for 2025), split Delhi / Outside Delhi (the ~15% of DTU/NSUT/IGDTUW/DSEU seats open to other states) with GL (female) / PwD / Defence / KM / single-girl pools. One OR-CR PDF per institute per round from the official site → position-based parse → GCS → BQ → 1 `jacdelhi_fact_cutoffs` table. 15,395 rows; closing ranks only (no opening rank published); IIIT-Delhi's own merit rank in `iiitd_rank`. |
| AIIMS B.Sc. Nursing | [`aiimsnursing/`](aiimsnursing/) | Active | AIIMS B.Sc. (Hons.) Nursing seat allocation 2025, Rounds 1-2, 18 AIIMS — every eligible candidate's overall rank, category, PwBD and allotment (roll numbers dropped), plus opening/closing rank per round × institute × seat category. Result-notification PDFs → parse (checked against each PDF's last-rank table) → GCS → BQ → `aiimsnursing_fact_allotments` (27,274 rows), `aiimsnursing_fact_cutoffs` (188 rows). |
| ICAR-UG (CUET) | [`icarug/`](icarug/) | Active | ICAR-UG counselling cutoffs 2025 — CUET marks (three subjects, of 750) and ICAR rank per round × allottees' home state × course × university × category, 72 agricultural universities, 13 courses, 5 rounds. ICAR PDF + team CSV → build from CSV, checked number-for-number against the PDF → GCS → BQ → 1 `icarug_fact_cutoffs` table. 10,496 rows. |
| Allahabad UG (CUET) | [`allahabadug/`](allahabadug/) | Active | University of Allahabad UG admission 2025-26 — cut-off marks per programme × round × category from 90 notices (B.A., B.Com, B.Sc. Bio/Maths, BBA-MBA, Disaster Management, B.Voc., B.P.A., Family & Community Sciences). Text notices parsed + scanned ones transcribed by eye → GCS → BQ → 1 `allahabadug_fact_cutoffs` table. 312 rows. |
| BITSAT | [`bitsat/`](bitsat/) | Active | BITS Pilani / Goa / Hyderabad final BITSAT cut-off score per year × campus × programme, 2017-18 to 2026-27 (max marks 450 → 390 from 2022). BITS page snapshot → GCS → BQ → 1 `bitsat_fact_cutoffs` table. 402 rows. |
| Entrance-exam participation by gender | [`exams/`](exams/) | Active | Registered / appeared / qualified by gender (and category where printed) for JEE (Main), JEE (Advanced), NEET (UG), CUET (UG), MHT-CET and MH-Nursing CET, 2011–2026, one row per number printed in the official release, each checked against its page. Releases archived once in `gs://avantifellows-research-sources/exam-releases/`. 1 `exams_fact_participation` table. |
| JEE (Advanced) marks↔rank | [`jeeadv/`](jeeadv/) | Active | Aggregate marks (out of 360) at ranks 1, 101, 201, … of each JEE (Advanced) rank list (CRL, GEN-EWS, OBC-NCL, SC, ST, CRL-PwD), 2025-2026, from the JIC reports. PDFs → GCS → BQ → 1 `jeeadv_fact_marks_at_rank` table. 1,200 rows. |
| BHU UG (CUET) | [`bhuug/`](bhuug/) | Active | Banaras Hindu University UG admission 2025, Round 1 + Spot Round 2 — minimum merit score per programme × faculty/college × category, 15 faculties and admitted colleges, 351 programmes; paid/special fee seats split out. BHU PDFs + team CSV → build from CSV, checked row-for-row against the PDFs → GCS → BQ → 1 `bhuug_fact_cutoffs` table. 4,629 rows. |
| UPTAC (Uttar Pradesh) | [`uptac/`](uptac/) | Active | UPTAC (AKTU) counselling OR-CR 2026 — opening/closing rank per round × institute × programme × branch × category × seat gender, 234 institutes, B.Tech on JEE Main plus B.Arch/BBA/BCA/B.Des/MBA/MCA. Public Samarth grid → HTML pages (raw) → parse + label (categories per the UPTAC brochure, rank_basis) → GCS → BQ → 1 `uptac_fact_cutoffs` table. 27,047 rows. |
| NIC OR-CR (HBTU) | [`nicorcr/`](nicorcr/) | Active | Opening/closing JEE Main CRL rank from universities that run their own counselling on NIC's system — HBTU Kanpur B.Tech 2024-2026 (MMMUT pending: its reports return HTTP 500). Report HTML (via the board portal) → parse + label → GCS → BQ → 1 `nicorcr_fact_cutoffs` table. 2,183 rows. |
| MP DTE (Madhya Pradesh) | [`mpdte/`](mpdte/) | Active | DTE Madhya Pradesh B.E./B.Tech opening/closing ranks 2024-2026, every published round (first, upgrade, second on JEE Main CRL; qualifying round on Class 12 marks; internal branch change), per institute × branch × category × domicile, 143 institutes. Official text PDFs → pdfplumber parse + label (rank_basis, quota from domicile, DTE branch-code list) → GCS → BQ → 1 `mpdte_fact_cutoffs` table. 23,401 rows. |
| GGSIPU (Delhi) | [`ipucet/`](ipucet/) | Active | GGSIPU B.Tech (programme 131) counselling cut-offs on JEE Main CRL rank, 2024 R1-2, 2025 R1, 2026 R1-3 — opening/closing rank per institute × programme × category code (Delhi / Outside Delhi / All India region; GEN/OBC/SC/ST/EWS; Defence, PwD, Jain/Sikh minority, Kashmiri migrant pools), 25 institutes with GGSIPU's own university schools (USICT, USAR, USCT, USBAS) flagged `is_ggsipu_school`. Official cut-off PDFs → table parse → GCS → BQ → 1 `ipucet_fact_cutoffs` table. 4,394 rows; the scanned reports (2024 R3, 2025 R2-3) are archived in raw but not parsed. |
| CSAB-NEUT | [`csabneut/`](csabneut/) | Active | CSAB special counselling for the North-East and the UTs (NEUT) — B.E./B.Tech and B.Arch seats reserved for residents of a given NE state or UT, 2024 R1 and 2025 R1-2. Opening/closing JEE Main CRL rank per institute × programme × `home_state` × state category × seat gender (`rank_basis` says Paper 1 / Paper 2; the 2024 Andaman, DNH and Daman & Diu rows are UT merit positions, not CRL). NIC OR-CR HTML (via the board portal) → parse + label → GCS → BQ → 1 `csabneut_fact_cutoffs` table. 1,194 rows; 2026 has no OR-CR report yet; pharmacy (Class XII %) not loaded. |
| BCECEB (Bihar) | [`bceceb/`](bceceb/) | Active | Bihar counselling opening/closing ranks per round × institute × course × seat type (General / Female) × category: UGEAC B.Tech at 41 government engineering colleges 2024-2026, BCECE PCM leftover B.Tech 2025-2026, BCECE Joint (B.Sc. Nursing, B.Pharm, paramedical degrees, half the agriculture seats) 2026, BCECE Agriculture 2025-2026. Board PDFs → text-run parse (cell overflow safe) + label → GCS → BQ → 1 `bceceb_fact_cutoffs` table. 23,680 rows. Ranks are UGEAC / BCECE merit ranks, never JEE ranks: `rank_basis` names the list and `rank_list` separates common (UR-column) from category ranks. Bihar residents only. |
| CCMT (M.Tech / M.Arch / M.Plan) | [`ccmt/`](ccmt/) | Active | CCMT PG counselling at NITs, IIITs, IIEST and other centrally funded institutes — max and min **GATE score** (0-1000) allotted per round × institute × programme × eligibility group × category (+ PwD), 2021-2026, all six rounds each year. NIC OR-CR API JSON + the 2021 special-round PDFs → parse + label (institute codes from the 2026 seat matrix) → GCS → BQ → 1 `ccmt_fact_cutoffs` table. 57,752 rows, 90 institutes. One score cell can mix candidates from three GATE years. |
| TG-EAPCET (Telangana) | [`tgeapcet/`](tgeapcet/) | Active | Telangana EAPCET engineering cutoffs — last admitted state rank per (institute, branch, category, **gender**) seat bucket. Convener last-rank PDFs (3 phases) → parse → GCS → BQ → 1 `tgeapcet_fact_cutoffs` table. 20,449 rows, 162 institutes, 2025-26. |
| CMS-E (India) | [`cmse/`](cmse/) | Active | Comprehensive Modular Survey: Education (MoSPI, NSS 80th Round, Apr–Jun 2025) — household expenditure on **school education only** (pre-primary → Class XII), by state, gender, class, school type and social group, with private-coaching spend itemised separately. Plus the household **roster** — every surveyed member, enrolled or not — which is the only way to ask **who is not in school**: 14.6% at ages 15–17, running 28.1% in the poorest consumption decile against 3.7% in the richest (deciles over households, weighted, hostel households excluded). 52,085 households / 221,617 members / 59,417 students, weighted to 242.3m students. Unit-level CSV → parse → GCS → BQ. → 3 tables: `cmse_fact_student`, `cmse_fact_household`, `cmse_fact_person`. **Read [`schemas/README.md`](cmse/schemas/README.md) first — four documented traps (government in-kind valued at zero, integrated coaching invisible to the coaching columns, state fee regulation confounding rupee thresholds, hostel single-member households inverting per-capita ranks) change results materially.** |
| CUET merit rules | [`cuet/`](cuet/) | Active | Which CUET (UG) papers each DU / BHU course adds up into its merit score, and out of what, read from the 2025 bulletins (page cited per rule); every course string of `ducuet` / `bhuug` mapped to its rule. Bulletins → rules in code → GCS → BQ → `cuet_dim_merit_rules` (33) + `cuet_dim_program_rules` (685). |
| CUSB UG (CUET) | [`cusbug/`](cusbug/) | Active | Central University of South Bihar (Gaya) UG admission 2025-26 — cut-off score per round × programme × category, 23 programmes, 6 rounds. Text rounds parsed + scans transcribed → GCS → BQ → 1 `cusbug_fact_cutoffs` table. 230 rows. |
| DU CUET (Delhi) | [`ducuet/`](ducuet/) | Active | University of Delhi UG admission cutoffs, CUET-based CSAS 2025-26 — minimum allocation score per (college, program, category), MIN across the 3 published allocation-round PDFs (rounds are **not** cumulative; a later round can quote a lower score than an earlier one for the same seat). PDF parse → GCS → BQ → 1 `ducuet_fact_cutoffs` table. 7,547 rows, 1,652 programs, 67 colleges. |
| CAT (IIM shortlisting) | [`cat/`](cat/) | Active | Minimum CAT percentiles (sectional VARC/DILR/QA and overall) each IIM requires to consider a candidate for its PI shortlist, per admission cycle × IIM (or joint CAP/JAP table) × category, 2023-25 to 2027-29 — eligibility minimums, not admits' cut-offs. Official IIM PDFs/pages (and Wayback captures of them) → hand transcription with file+page, independently re-extracted → GCS → BQ → 1 `cat_fact_cutoffs` table. 758 rows. |
| COAP (IIT/IISc M.Tech) | [`coap/`](coap/) | Active | IIT / IISc M.Tech admission GATE cut-offs, from each institute's own document (COAP is only the offer portal; there is no central dataset): offer / shortlist / last-admitted GATE scores per institute × year × round × programme × GATE paper × category. Every value checked against its source page. → 1 `coap_fact_cutoffs` table. See [`coap/README.md`](coap/README.md) for which institutes/years are in and why others are not. |
| PSU GATE recruitment | [`psu/`](psu/) | Active | PSU recruitment-through-GATE cut-offs (POWERGRID 2023-25, NHPC 2022-26, ONGC 2019 + 2021, BHEL 2016) from the companies' own notices: GATE marks/score to be called for interview, or of the last selected candidate, per post × category. Hand transcription + page-level machine check → 1 `psu_fact_gate_cutoffs` table, 379 rows. |
| GATE qualifying marks | [`gate/`](gate/) | Active | GATE pass (qualifying) marks of 100 per year × paper (incl. GG / XH sub-papers) × category group (GEN, OBC-NCL/EWS, SC/ST/PwD), 2021 and 2023-2026 (2022: no official per-paper document), with each paper's registered / appeared / qualified, mean, SD, Mt and qualifying GATE scores, and a per-row check against the published formula. Organisers' reports + cut-off pages → parse (HTML vs PDF and category counts reconciled) → GCS → BQ → 1 `gate_fact_qualifying_marks` table. 528 rows. |
| IPM (IIMs) | [`ipm/`](ipm/) | Active | IIM 5-year IPM cut-offs, long format: IPMAT Indore sectional raw minima + ATS range of the PI pool (2023, 2025, 2026), IPMAT Rohtak overall PI-shortlist minimum of 480 (2023-2026), JIPMAT at IIM Bodh Gaya sectional + offer / waitlist total-score cut-offs with gender-neutral vs girls-only seats (2023-2026), and the IPMAT-score PI shortlists of IIM Ranchi (2024) and IIM Sirmaur's BMS (2026). `score_type` separates raw marks, scaled ATS, percentiles and weighted raw sums. Institutes' PDFs / pages → parse (Indore/Rohtak matched to a hand transcription) → GCS → BQ → 1 `ipm_fact_cutoffs` table. 329 rows. |

All sources write into a single BigQuery dataset
`avantifellows.external_data_sources` (region `asia-south1`), with tables
prefixed by source: `plfs_*`, `nirf_*`, etc.

Future candidates: NFHS (health), ASER (learning levels),
Census 2011 (and 2021 when released). Add a new folder per source.

## Conventions for adding a new source

Each `<source>/` folder is self-contained: its own README, its own `CLAUDE.md`,
its own scripts, its own raw + clean data. No shared code across sources —
they vary too much for that to be useful at this scale.

Pick the closer skeleton:

- `plfs/` — if upstream is custom-format and needs real parsing logic in
  this repo. Has `raw/`, `clean/`, `codemaps/`, parsing scripts.
- `nirf/` — if upstream is already analyst-clean (parquet/CSV) and mostly
  needs staging through GCS. Smaller: `raw/`, `clean/`, `schemas/`, `scripts/`.
  Note it still has a `build_clean.py`: "analyst-clean upstream" turned out to
  mean duplicate rows and silent coverage gaps, so **every** source gets a clean
  step that owns dedup and grain enforcement.

### Defaults worth keeping consistent

- **One shared BigQuery dataset.** All sources write into
  `avantifellows.external_data_sources.*` (region `asia-south1`), with
  tables prefixed by source: `<source>_fact_*`, `<source>_dim_*`.
- **GCS staging** at `gs://avantifellows-external-data/<source>/` for
  sources whose raw is already in a BQ-loadable format. Other sources
  keep raw + clean on local disk and load via pandas.
- **One-shot loader** (`scripts/load_bq.py`) — no orchestrator, no scheduler.
  These pipelines run on demand when upstream publishes a new release.
- **Raw data gitignored, reference docs committed.** Public manuals/layouts
  belong in git; data files don't.
- **Codemaps committed as CSV** (when applicable). Even if generated by a
  script, the CSV is the consumed artifact and the common interface across
  sources.
- **Schemas as YAML** in `<source>/schemas/`, one file per output table,
  named to match (`nirf_fact_rankings.yaml` → `nirf_fact_rankings`).
- **Python via `uv` or `venv` per source.** Each source has its own
  dependencies; don't share a root `.venv`.

### Top-level only

The repo root holds:
- this README,
- `CLAUDE.md` (Claude orientation across the monorepo),
- a thin `.gitignore` for cross-cutting noise (`.DS_Store`, `__pycache__/`,
  `.venv/`, `.claude/`).

Everything else lives under a source folder.

## Reference implementations

- [`plfs/`](plfs/) — heavy-transform reference. See its
  [`README.md`](plfs/README.md) and [`CLAUDE.md`](plfs/CLAUDE.md).
- [`nirf/`](nirf/) — light pass-through reference. See its
  [`README.md`](nirf/README.md) and [`CLAUDE.md`](nirf/CLAUDE.md).

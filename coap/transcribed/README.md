# coap/transcribed — one CSV per source document

Each CSV here is the faithful long-format transcription of ONE raw document in
`coap/raw/` (same stem: `iitgoa_GATE-Cut-off.pdf` → `iitgoa_GATE-Cut-off.csv`).
`scripts/build_clean.py` reads these, adds institute / category / provenance
columns, and `scripts/verify.py` re-extracts every PDF with `pdftotext -layout`
(HTML: tag-stripped text; XLSM: cell values) and checks every number here
against its page.

Values are copied as printed. One row = one printed value (or one printed
low/high or opening/closing pair) for one category column. Cells printed as
`-`, `NA`, `NS`, `NW`, `No selection`, `CFTI`, blank etc. produce **no row**.

## Columns (exactly these, in this order)

| column | required | meaning |
|---|---|---|
| source_file | yes | raw file name, e.g. `iitgoa_GATE-Cut-off.pdf` |
| source_page | yes | 1-based PDF page; HTML = 1; XLSM = sheet name |
| year | yes | admission year (COAP year). "2025-26" → 2025; "2020-21" → 2020 |
| department | no | department / school as printed (blank if not printed) |
| program_name | yes | programme / discipline / specialisation name as printed (a code only when the document prints nothing else) |
| program_code | no | programme code as printed (e.g. `CE-HWR`, `M0101`, `AG1`) |
| specialisation | no | specialisation, when printed separately from the programme |
| applicant_pool | no | sub-pool a value applies to beyond category: e.g. `Major` / `Minor` (IIT KGP), the qualifying-degree discipline (IIT Madras), `Main GATE disciplines` / `Other GATE disciplines` (IIT Roorkee), `B.Tech/B.E` / `MSC` |
| gate_paper | no | GATE paper(s) as printed (`CS`, `EE,EC,IN`, `CS/MA`) |
| stage | yes | `application` (minimum to apply / be considered), `shortlist` (cut-off for a test / interview call), `offer` (score(s) of candidates offered a seat through COAP), `final_admit` (last candidate actually admitted) |
| round | no | as printed: `Round 1`, `Additional Round`, `Spot`, `COAP R1-R5` … blank when the document is not round-wise |
| category_raw | yes | the category column header exactly as printed (`OBC(NCL)-PWD`, `GN`, `PH`, `UR (PwD)`); if a cell carries its own qualifier (e.g. `605 (GN)` under PwD) write `PwD (GN)` |
| min_score | yes | the lower / single value: `Low`, `Min`, `Closing`, `Lowest`, `Cut off`, `Last admitted` |
| max_score | no | `High`, `Max`, `Opening` when printed |
| score_type | yes | `gate_score` (out of 1000), `gate_marks` (out of 100), `normalised_gate_marks` (out of 100, IIT Roorkee) |
| value_label | yes | the document's own words for the value(s): `Operated GATE score (Low/High)`, `Opening/Closing score`, `Lowest GS`, `GATE score of last candidate offered` |
| note | no | anything odd in the source (min > max as printed, a value printed in the wrong column, etc.) |

Rules:
- Only GATE-based values. CEED / CAT / JAM / interview-only rows are skipped.
- Never a candidate name, roll number or application number.
- Min/max follow the printed label, even when the printed min is larger
  (record it in `note`; the build lists such rows as source anomalies).

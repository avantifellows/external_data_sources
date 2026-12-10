# CLAUDE.md — ipm

Orientation for the IPM cut-offs pipeline (IPMAT Indore, IPMAT Rohtak,
JIPMAT at IIM Bodh Gaya, and the IPMAT-score shortlists of IIM Ranchi and
IIM Sirmaur's BMS). Read `../CLAUDE.md` first, then `README.md`.

- `scripts/sources.py` is the provenance registry: one `Doc` per cut-off
  document (exam, year, batch, file, official URL, archive URL,
  `source_kind`) and the test maxima behind `out_of`.
- `scripts/build_clean.py` reads each PDF with pdfplumber. Indore and Rohtak
  are generic line parsers cross-checked against
  `transcribed/indore_rohtak_cutoffs_transcribed.csv` (committed; built by
  hand from the PDFs). Bodh Gaya changes its table every year, so each year
  has its own parser that asserts the exact tokens it expects — merged PwD
  cells, '**' and '0' are handled there, not guessed. Ranchi and Sirmaur are
  HTML tables read by `parse_weighted()` (`WEIGHTED` holds each formula).
- Keep the units honest: a new year must say which `score_type` its numbers
  are; never mix percentiles, ATS and raw marks in one comparison.
- raw/ mirrors the intake folder `~/futures-data/ipm/raw` (all institutes,
  MANIFEST.csv, GAPS.md); gitignored, canonical copy on GCS (`fetch_raw()`
  pulls what's missing).

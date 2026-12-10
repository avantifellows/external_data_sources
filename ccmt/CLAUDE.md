# CLAUDE.md — ccmt

Orientation for the CCMT (M.Tech/M.Arch/M.Plan, GATE score) pipeline. Read
`../CLAUDE.md` first, then `README.md` ("What to know before querying").

- `scripts/sources.py` is the provenance registry: every raw file with its
  official URL, sha256 and role. Add a year = one `orcr_json` line (board id
  `10501<YY>21`); `build_clean.py` refuses any file whose hash changed.
- `build_clean.py` reads the API JSON (decode `d` twice; OpeningRank/ClosingRank
  are really max/min GATE **score**) and the three 2021 special-round PDFs
  (pdfplumber tables, names resolved by code across all three PDFs).
- Institute codes come from the 2026 seat matrix + 2021 PDFs by exact cleaned
  name. A new year with a new spelling of a known institute shows up as a new
  uncoded name in the build log — add it to `ALIASES` only if it is clearly
  the same institute.
- Raw + clean gitignored; GCS canonical (`fetch_raw()` pulls what is missing).

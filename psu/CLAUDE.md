# CLAUDE.md — psu

Orientation for the PSU recruitment-through-GATE cut-off pipeline. Read `../CLAUDE.md` first.

- Tiny, hand-made table: `scripts/transcribe_notices.py` holds every value, typed from the
  notice (one `block(...)` per printed table) and writes `transcribed/psu_gate_cutoffs.csv`.
  Edit values there, never in the CSV.
- `scripts/build_clean.py` is the second pass: sha256 of each raw notice, every value must
  be printed on its page (`pdftotext -layout`), POWERGRID/ONGC labels must sit beside their
  value, grain unique. It fails rather than emit an unverified number.
- `scripts/sources.py` registers every notice read, including ones with no values
  (advertisements, ID-only lists) — keep that list honest when adding a company.
- Raw notices carry candidate names / registration IDs / a date of birth: raw stays in the
  private bucket and gitignored; only cut-off values are transcribed.
- Redacted copies (IDs, names, DOBs truly removed) live in `psu/raw_redacted/` and are the only
  form of those notices that `open_data/publish.py` may publish. Rebuild with
  `scripts/redact_notices.py`, and never upload one that `scripts/verify_redacted.py` fails.

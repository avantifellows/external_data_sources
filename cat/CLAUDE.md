# CLAUDE.md — cat

Orientation for the IIM CAT shortlisting-minimums pipeline. Read `../CLAUDE.md`
and `README.md` first.

- **No parser.** The tables are tiny and every IIM lays them out differently, so
  `data/cutoffs_transcribed.csv` (committed) is the hand-typed source of truth,
  one row per printed table row × category, with file / page / table caption.
  Edit numbers there, never in code.
- **Every change is re-verified.** After editing the CSV, add or update the
  matching key in `data/verification_second_pass.csv` from an independent
  re-read of the document (pdftotext -layout / the saved HTML), then run
  `scripts/check_verification.py`. `build_clean.py` refuses unverified rows,
  grain duplicates, unregistered sources, sha256 drift, and fails if IIMA
  General is not 70/80 (2025-27) and 85/95 (2026-28).
- **Check which cycle a table belongs to** before transcribing: read the
  collector's `raw/MANIFEST.csv` notes. Bangalore (first file each year),
  Kashipur (2024-26 on), Sirmaur 2024-26 and Jammu's policy page print an older
  cycle's table. See README "Traps handled".
- **Joint processes**: CAP/JAP tables are rows with `institute_code = 'cap'/'jap'`
  and `joint_members`; membership lives in `sources.JOINT_MEMBERS` and is checked.
  An IIM's own copy takes precedence; IIMs with no usable own table fall back to
  the joint rows.
- **Provenance is code**: `scripts/sources.py` SOURCES lists every cited file with
  official URL, Wayback snapshot (`archive_url`), `source_kind` and sha256. A new
  file must be registered there first.
- `raw/` is gitignored (canonical copy: gs://avantifellows-external-data/cat/raw/).
  Never commit credentials (the repo root holds a service-account key).

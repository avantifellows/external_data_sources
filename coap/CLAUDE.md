# CLAUDE.md — coap

Orientation for the IIT / IISc M.Tech GATE cut-off pipeline. Read `../CLAUDE.md` first.

- No central source exists: each institute publishes its own document in its own layout.
  Each document is transcribed ONCE into `transcribed/<raw stem>.csv` (contract in
  `transcribed/README.md`). Fix values there, by hand, against the rendered page.
- `scripts/verify.py` is the gate: every number in a CSV must be printed on its stated
  page (pdftotext -layout / HTML text / XLSM cells), with multiplicity; it also counts
  printed score-like numbers left unused (`verification_counts.csv`). `build_clean.py`
  calls it and fails on any shortfall, unmapped category, out-of-range value or grain clash.
- `scripts/sources.py` registers EVERY raw file (sha256, official URL, Wayback URL when
  the official host was unreachable). A registered file with no CSV needs a reason in
  `NOT_LOADED`. Impossible printed values are dropped only via `DROP` in build_clean.py.
- Stages differ by institute ('shortlist' = IISc test/interview call; 'offer' = COAP
  offers; 'final_admit'; 'application'). Never compare across stages or score types.
- Some institutes link named selection lists (IIT Bhubaneswar 2025): never download them.

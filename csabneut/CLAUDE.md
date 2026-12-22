# CLAUDE.md — csabneut

Orientation for the CSAB-NEUT OR-CR pipeline. Read `../CLAUDE.md` first;
same shape as `nicorcr/`.

- `scripts/sources.py` lists each yearly report by its exact link title on
  https://csab.nic.in/csab-neut/; `fetch_reports.py` follows it from the
  portal (a direct link lands on NIC's error page).
- `scripts/build_clean.py`: the 2024 report's A&N / DNH / Daman & Diu rows
  are UT merit positions (UT_MERIT), not JEE ranks; 2025 ranks ≥ 1e6 come in
  scientific notation (rounded + flagged). A new Quota spelling fails the
  build until `home_state()` knows it.
- Raw HTML gitignored; GCS canonical (`fetch_raw()`).

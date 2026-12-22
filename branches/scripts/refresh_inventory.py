"""
Refresh the per-exam string inventory (evidence/branches_from_cutoff_tables.csv)
for the sources listed in SOURCES, straight from their BigQuery fact tables.

For each source it pulls every distinct programme string with its row and
college counts, and replaces that exam's rows in the inventory. Other
exams' rows are left exactly as they are (the earlier sources were added
by hand; their table/column list is in evidence/branches_to_map_notes.md).

Each string is classified the way the earlier rows were:
  already in branch sheet              the cleaned string is a taxonomy alias row
                                       (existing_branch_id = that alias id)
  taxonomy parent by name              it is a parent's own name
  same string mapped for another exam  another exam already maps it
  curated mapping (Dec 2026)           none of these: the parent comes from
                                       evidence/branches_pg_curated_2026_12.csv
                                       (PG / IIM strings; MP-DTE's, GGSIPU's, CSAB-NEUT's and BCECEB's)
A curated string missing from that CSV is listed and the script exits 1,
so a new programme can't slip in unmapped.

Usage:  python3 scripts/refresh_inventory.py [--check]
  --check  print what would change; write nothing
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence/branches_from_cutoff_tables.csv"
CURATED = ROOT / "evidence/branches_pg_curated_2026_12.csv"
BQ = "avantifellows.external_data_sources"
CURATED_STATUS = "curated mapping (Dec 2026)"

# exam label -> (fact table, programme column, college column)
SOURCES = {
    "CCMT": ("ccmt_fact_cutoffs", "program_name", "institute_name"),
    "COAP": ("coap_fact_cutoffs", "program_name", "institute_name"),
    "IPM": ("ipm_fact_cutoffs", "programme", "institute_name"),
    "CAT": ("cat_fact_cutoffs", "programme", "institute_name"),
    # Dec 2026: MP DTE B.Tech; `branch` is the name from DTE's own code list
    # (NULL for four retired codes, which stay unmapped)
    "MP-DTE": ("mpdte_fact_cutoffs", "branch", "institute"),
    # Dec 2026: GGSIPU B.Tech; programme as the fact table holds it
    "GGSIPU": ("ipucet_fact_cutoffs", "programme", "institute"),
    # Dec 2026: CSAB-NEUT B.E./B.Tech + B.Arch; programme as the fact table holds it
    "CSAB-NEUT": ("csabneut_fact_cutoffs", "programme", "institute"),
    # Dec 2026: Bihar BCECEB (UGEAC B.Tech, BCECE PCM / Joint / Agriculture);
    # `course` = the printed course with one truncated 2024 name restored
    "BCECEB": ("bceceb_fact_cutoffs", "course", "institute"),
}


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def clean(s: str) -> str:
    # COAP repeats some IISc names with a degree tag; the tag isn't a branch
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"\s*\((M\.Tech|M\.Des)\)$", "", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    bq = bigquery.Client(project="avantifellows")

    def q(sql):
        return pd.DataFrame([dict(r) for r in bq.query(sql).result()])

    dim = q(f"SELECT branch_id, branch_name, primary_branch_id, is_parent FROM `{BQ}.branch_dim`")
    alias = {}
    for r in dim[~dim.is_parent].itertuples():
        alias.setdefault(norm(r.branch_name), r.branch_id)
    parent = {norm(r.branch_name): r.branch_id for r in dim[dim.is_parent].itertuples()}

    ev = pd.read_csv(EVIDENCE, dtype=str, keep_default_na=False)
    mine = ev[~ev.exam.isin(SOURCES)]
    same = {}
    for r in q(f"SELECT branch_clean, branch_id FROM `{BQ}.exam_branch_mapping`"
               f" WHERE exam NOT IN ({','.join(repr(e) for e in SOURCES)})").itertuples():
        same.setdefault(norm(r.branch_clean), set()).add(r.branch_id)
    curated = pd.read_csv(CURATED, dtype=str, keep_default_na=False)
    cur = {(r.exam, r.branch_raw): r for r in curated.itertuples()}

    rows, missing = [], []
    for exam, (table, col, coll) in SOURCES.items():
        got = q(f"SELECT {col} AS s, COUNT(*) n_rows, COUNT(DISTINCT {coll}) n_colleges"
                f" FROM `{BQ}.{table}` WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 1")
        for r in got.itertuples():
            bc = clean(r.s)
            k = norm(bc)
            status, eid, note = CURATED_STATUS, "", ""
            if k in alias:
                status, eid = "already in branch sheet", alias[k]
            elif k in parent:
                status, eid = "taxonomy parent by name", parent[k]
            elif len(same.get(k, ())) == 1:
                status, eid = "same string mapped for another exam", next(iter(same[k]))
            elif (exam, r.s) not in cur:
                missing.append((exam, r.s))
            if status == CURATED_STATUS and (exam, r.s) in cur:
                note = cur[(exam, r.s)].doubt
            rows.append(dict(exam=exam, branch_raw=r.s, branch_clean=bc,
                             n_rows=str(r.n_rows), n_colleges=str(r.n_colleges),
                             status=status, existing_branch_id=eid,
                             suggested_primary_branch="", note=note))
    new = pd.DataFrame(rows)
    stale = set(cur) - {(r["exam"], r["branch_raw"]) for r in rows
                        if r["status"] == CURATED_STATUS}
    for exam in SOURCES:
        n = new[new.exam == exam]
        print(f"{exam}: {len(n)} strings  " +
              ", ".join(f"{s}={c}" for s, c in n.status.value_counts().items()))
    if stale:
        print(f"note: {len(stale)} curated rows no longer needed (string gone or now "
              f"matched by the taxonomy): {sorted(stale)[:10]}")
    if missing:
        print(f"{len(missing)} strings need a row in {CURATED.name}:")
        for m in missing:
            print("  ", m)
        return 1
    if args.check:
        return 0
    out = pd.concat([mine, new], ignore_index=True)
    out.to_csv(EVIDENCE, index=False)
    print(f"wrote {EVIDENCE.name}: {len(out)} rows ({len(new)} from {', '.join(SOURCES)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

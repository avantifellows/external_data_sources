#!/usr/bin/env python3
"""
Build cat_fact_cutoffs from the hand transcription (data/cutoffs_transcribed.csv).

One row per admission cycle x institute (or joint process) x process x
programme x stage x category x PwD x gender pool x sub-pool, with the minimum
CAT percentiles (VARC / DILR / QA / overall; NULL when that IIM sets none) and
any school/graduation floors printed in the same table. Provenance (official
URL, Wayback snapshot, sha256) is joined from sources.SOURCES.

The build FAILS on:
  - a duplicate grain row, or a value outside the vocabularies below
  - a row whose source file is not registered in sources.SOURCES, or whose
    local raw file (when present) does not match the registered sha256
  - a row with no CAT number, or a number outside 0-100
  - a joint row whose member list differs from sources.JOINT_MEMBERS, or an
    IIM row tagged with a joint process the IIM is not a member of
  - any row not marked verified=true by scripts/check_verification.py
    (override with --allow-unverified while transcribing)
  - the anchor checks (IIM Ahmedabad General: 80/70 in 2025-27 -> 95/85 in 2026-28)

Usage:
  python3 scripts/build_clean.py            # validate + write clean/cat_fact_cutoffs.{parquet,csv}
  python3 scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (CLEAN, CYCLES, INSTITUTES, JOINT_MEMBERS, RAW, SOURCE_BY_PATH, TABLES,
                     TRANSCRIBED)

NUM = ["varc_min_pct", "dilr_min_pct", "qa_min_pct", "overall_min_pct",
       "class10_min_pct", "class12_min_pct", "graduation_min_pct"]
CAT_NUM = NUM[:4]
VOCAB = {
    "process": {"own", "CAP", "JAP", "SAP"},
    "stage": {"first_screen", "pi_shortlist"},
    "category": {"GEN", "EWS", "NC-OBC", "SC", "ST", "PwD"},
    "gender_pool": {"all", "male", "female", "transgender", "female_transgender"},
    "sub_pool": {None, "supernumerary_girls", "work_experience_1yr"},
    "programme": {"MBA", "MBA-ABM", "MBA-SM"},
}
OUT_COLS = [
    "admission_cycle", "cat_year", "institute_code", "institute_name", "process", "joint_process",
    "joint_members", "programme", "programme_raw", "stage", "stage_raw", "category", "category_raw",
    "pwd", "gender_pool", "sub_pool", *NUM, "other_criteria", "notes",
    "source_file", "source_page", "source_table", "source_url", "archive_url", "source_kind",
    "source_sha256", "source_note", "verified", "verification_note",
]


def load() -> pd.DataFrame:
    df = pd.read_csv(TRANSCRIBED, dtype=str, keep_default_na=False)
    df = df.replace({"": None})
    for c in NUM:
        df[c] = pd.to_numeric(df[c], errors="raise").astype("float64")
    for c in ("pwd", "verified"):
        bad = set(df[c]) - {"true", "false"}
        if bad:
            raise SystemExit(f"{c}: non-boolean values {bad}")
        df[c] = df[c].eq("true")
    return df


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(df: pd.DataFrame, allow_unverified: bool) -> None:
    errors: list[str] = []
    for col, allowed in VOCAB.items():
        bad = set(df[col]) - allowed
        if bad:
            errors.append(f"{col}: unexpected values {sorted(map(str, bad))}")
    if bad := set(df.admission_cycle) - set(CYCLES):
        errors.append(f"unknown admission_cycle {bad}")
    if bad := set(df.institute_code) - set(INSTITUTES):
        errors.append(f"unknown institute_code {bad}")
    grain = list(TABLES[0].grain)
    dup = df[df.duplicated(grain, keep=False)]
    if len(dup):
        errors.append(f"{len(dup)} rows share a grain key:\n{dup[grain].to_string()}")
    if (df.category.eq("PwD") & ~df.pwd).any():
        errors.append("category PwD without pwd=true")
    if (df.pwd & ~df.category_raw.str.contains("PwD|PWD|DAP|DA \\(D\\)", regex=True)).any():
        errors.append("pwd=true on a row whose printed label does not name PwD/DAP")
    if df[CAT_NUM].isna().all(axis=1).any():
        errors.append("rows with no CAT percentile at all")
    vals = df[NUM].stack()
    if ((vals < 0) | (vals > 100)).any():
        errors.append("numbers outside 0-100")

    # provenance
    for f in sorted(set(df.source_file)):
        src = SOURCE_BY_PATH.get(f)
        if src is None:
            errors.append(f"source not registered in sources.SOURCES: {f}")
            continue
        local = RAW / f
        if local.exists() and sha256(local) != src.sha256:
            errors.append(f"sha256 mismatch for {f}")
    pdf = df.source_file.str.endswith(".pdf")
    if df.loc[pdf, "source_page"].isna().any():
        errors.append("PDF rows without source_page")

    # joint processes
    joint = df.institute_code.isin(["cap", "jap"])
    for (jp, members), _ in df[joint].groupby(["joint_process", "joint_members"]):
        if sorted(members.split(",")) != sorted(JOINT_MEMBERS.get(jp, [])):
            errors.append(f"{jp}: joint_members {members} != sources.JOINT_MEMBERS")
    if df.loc[~joint, "joint_members"].notna().any():
        errors.append("joint_members set on a non-joint row")
    for r in df[~joint & df.joint_process.notna()].itertuples():
        if r.institute_code not in JOINT_MEMBERS.get(r.joint_process, []):
            errors.append(f"{r.institute_code} {r.admission_cycle} tagged {r.joint_process} but not a member")
    for r in df[df.joint_process.notna()].itertuples():
        if not r.joint_process.endswith(str(CYCLES[r.admission_cycle] + 1)):
            errors.append(f"{r.joint_process} on cycle {r.admission_cycle}")

    if not allow_unverified and not df.verified.all():
        errors.append(f"{(~df.verified).sum()} rows not verified (run scripts/check_verification.py)")

    # anchors: the IIM Ahmedabad jump the collector flagged
    def gen(cycle):
        r = df[(df.admission_cycle == cycle) & (df.institute_code == "iima") & (df.category == "GEN")
               & ~df.pwd & (df.gender_pool == "all")]
        return tuple(r[["varc_min_pct", "dilr_min_pct", "qa_min_pct", "overall_min_pct"]].iloc[0])
    if gen("2025-27") != (70, 70, 70, 80) or gen("2026-28") != (85, 85, 85, 95):
        errors.append(f"IIMA anchor failed: 2025-27 {gen('2025-27')}, 2026-28 {gen('2026-28')}")

    if errors:
        raise SystemExit("cat_fact_cutoffs checks failed:\n  - " + "\n  - ".join(errors))


def build(df: pd.DataFrame) -> pd.DataFrame:
    src = pd.DataFrame([vars(s) for s in SOURCE_BY_PATH.values()]).rename(columns={
        "path": "source_file", "official_url": "source_url", "sha256": "source_sha256", "note": "source_note"})
    out = df.merge(src, on="source_file", how="left", validate="many_to_one")
    out["cat_year"] = out.admission_cycle.map(CYCLES).astype("int64")
    out["institute_name"] = out.institute_code.map(INSTITUTES)
    order = {c: i for i, c in enumerate(sorted(CYCLES, reverse=True))}
    out = out.sort_values(["admission_cycle", "institute_code", "process", "programme", "stage", "pwd",
                           "category", "gender_pool"], key=lambda s: s.map(order) if s.name == "admission_cycle" else s)
    out = out[OUT_COLS].reset_index(drop=True)
    # explicit string dtype so an all-NULL column still loads as STRING, not INTEGER
    for c in out.columns:
        if out[c].dtype == object:
            out[c] = out[c].astype("string")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-unverified", action="store_true")
    args = ap.parse_args()
    df = load()
    check(df, args.allow_unverified)
    out = build(df)
    print(f"cat_fact_cutoffs: {len(out):,} rows")
    print(out.groupby("admission_cycle").agg(rows=("category", "size"),
                                             institutes=("institute_code", "nunique")).to_string())
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    out.to_csv(t.local_path.with_suffix(".csv"), index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)} (+ .csv)")


if __name__ == "__main__":
    main()

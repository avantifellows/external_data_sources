#!/usr/bin/env python3
"""
Parse the IPM cut-off documents into ipm_fact_cutoffs (long format).

One row per exam x year x stage x category (as printed) x seat pool x
section, with the minimum (`min_marks`), the units (`score_type`, `out_of`)
and the counts the source prints next to it.

Stages:
- IPMAT Indore 'pi_eligible_pool': sectional minimum raw marks (quant_sa,
  quant_mcq, verbal) to enter the PI eligible pool, and the lowest / highest
  ATS in that pool (section 'aptitude_score', scaled 0-100, min-max
  normalised within each year: NOT comparable across years).
- IPMAT Rohtak 'pi_shortlist': one overall raw-mark minimum (of 480).
- IIM Ranchi (2024) / IIM Sirmaur BMS (2026) 'pi_shortlist': one cut-off on
  the institute's own weighted sum of IPMAT Indore raw section marks
  (score_type 'weighted_raw_marks', formula in `notes`), from HTML tables.
- JIPMAT (IIM Bodh Gaya) 'type_iii_pool' (cleared the sectional cut-offs;
  2025 adds an overall percentile, 2026 a total-score cut-off),
  'type_ii_waitlist' (waitlist EoI), 'type_i_offer' (provisional admission
  offer). From 2025 Types I-III split by seat pool: 'gender_neutral' vs
  'supernumerary_girls' (SNG); earlier and sectional rows are pool 'all'.

Parse quirks (each Bodh Gaya layout is handled explicitly, and the token
lists asserted, so a changed file fails loudly):
- Bodh Gaya 2024 and 2025 print one MERGED cell for all five PwD
  sub-categories (sectional cut-offs; 2025 Type II too): the value is
  repeated on each PwD sub-category row, noted in `notes`.
- Bodh Gaya prints '**' (2024) or '0' (2025, Type I PwD-NCOBC / PwD-ST) where
  no cut-off exists; `min_marks` is NULL and `value_raw` keeps the print.
- 2026's Type II girls column is headed 'SGN*' (a typo for SNG).
- Rohtak wraps 'DAP-NC-OBC' over three lines in 2025; Rohtak spells NC-OBC
  'NCOBC' in 2023-24. `category_raw` is as printed.
- Indore 2023 and 2025 RTI files were removed from iimidr.ac.in; the bytes
  are archive.org raw captures of the official URLs (source_kind 'wayback').

Checks: Indore and Rohtak numbers equal the hand transcription
(transcribed/indore_rohtak_cutoffs_transcribed.csv, 128 values incl. counts);
Rohtak per-category counts sum to the printed Total and to the PI-shortlist
table; Indore ATS counts equal the sectional-pool counts and sum to the
printed total; Bodh Gaya 2023 sectional and offer counts sum to the printed
totals, 2024 sectional counts sum to the printed Total; min <= out_of;
unique grain.

Usage:
  python3 scripts/build_clean.py            # parse + write parquet (+ csv)
  python3 scripts/build_clean.py --dry-run
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (CLEAN, DOCS, GCS_BUCKET, GCS_PREFIX, JIPMAT_MAX, RAW, ROHTAK_MAX, TABLES,
                     TRANSCRIBED, Doc)

# category_raw -> (category, pwd_base_category)
BASE = {"GEN": "GEN", "GENERAL": "GEN", "EWS": "EWS", "NC-OBC": "OBC-NCL", "NCOBC": "OBC-NCL",
        "SC": "SC", "ST": "ST"}


def categorise(raw: str) -> tuple[str, str | None]:
    s = raw.replace("*", "").strip()
    if s.upper() == "INTERNATIONAL":
        return "International", None
    if s.upper() in ("PWD", "DAP (PWD)"):
        return "PwD", None
    if m := re.match(r"^(?:DAP|PwD)\s*-\s*(.+)$", s):
        return "PwD", BASE[m.group(1).upper().replace(" ", "")]
    return BASE[s.upper()], None


def fetch_raw() -> None:
    missing = [d.file for d in DOCS if not (RAW / d.file).exists()]
    if not missing:
        return
    from google.cloud import storage
    bucket = storage.Client().bucket(GCS_BUCKET)
    for p in missing:
        (RAW / p).parent.mkdir(parents=True, exist_ok=True)
        bucket.blob(f"{GCS_PREFIX}/raw/{p}").download_to_filename(str(RAW / p))
        print(f"  fetched {p} from GCS")


def lines_of(d: Doc) -> list[str]:
    with pdfplumber.open(RAW / d.file) as pdf:
        return [ln.strip() for p in pdf.pages for ln in (p.extract_text() or "").splitlines()]


def between(lines: list[str], start: str, end: str) -> list[str]:
    i = next(k for k, ln in enumerate(lines) if re.search(start, ln, re.I))
    j = next(k for k, ln in enumerate(lines[i + 1:], i + 1) if re.search(end, ln, re.I))
    return lines[i + 1:j]


def row(d: Doc, stage: str, category_raw: str, section: str, value: str | None, *, pool: str = "all",
        score_type: str = "raw_marks", out_of: float | None = None, pool_max: float | None = None,
        n: tuple | None = None, column_raw: str, notes: str) -> dict:
    cat, base = categorise(category_raw)
    num = None
    if value is not None and re.fullmatch(r"-?\d+(?:\.\d+)?", value) and not (
            d.exam == "JIPMAT" and stage != "type_iii_pool" and value == "0"):
        num = float(value)
    n_female, n_male, n_total = n or (None, None, None)
    return {"institute_name": d.institute_name, "exam": d.exam, "programme": d.programme,
            "year": d.year, "batch": d.batch,
            "stage": stage, "category": cat, "pwd_base_category": base, "category_raw": category_raw,
            "pool": pool, "section": section, "min_marks": num, "pool_max_marks": pool_max,
            "out_of": out_of, "score_type": score_type, "value_raw": value, "column_raw": column_raw,
            "n_female": n_female, "n_male": n_male, "n_candidates": n_total, "notes": notes,
            "source_url": d.source_url, "archive_url": d.archive_url, "source_kind": d.source_kind,
            "source_file": d.file, "source_page": 1 if d.file.endswith(".pdf") else None}


# ---------------------------------------------------------------- IPMAT Indore
INDORE_CAT = r"(EWS|General|NC-OBC|PwD|SC|ST)"
INDORE_SECTIONS = [("quant_sa", "Quantitative Ability SA"), ("quant_mcq", "Quantitative Ability MCQ"),
                   ("verbal", "Verbal Ability")]
INDORE_SEC_NOTE = ("Sectional minimum raw marks to enter the PI eligible pool; a candidate must clear all three "
                   "(and score >= 1 in each). Counts = applicants meeting all three sectional cut-offs.")
INDORE_ATS_NOTE = ("Lowest (min_marks) and highest (pool_max_marks) Aptitude Test Score among candidates who "
                   "cleared the sectional cut-offs. ATS = 25/25/50 min-max-normalised QA MCQ / QA SA / VA, "
                   "scaled 0-100 within each year's pool: NOT comparable across years, and NOT stated to be the "
                   "PI-call cut-off.")


def parse_indore(d: Doc) -> list[dict]:
    ls = lines_of(d)
    sec = between(ls, r"Minimum Cut-off marks", r"Aptitude Test Score \(ATS\)")
    ats = between(ls, r"Aptitude Test Score \(ATS\)", r"^(Grand )?Total \d+$")
    out, pool_n = [], {}
    for ln in sec:
        if m := re.fullmatch(INDORE_CAT + r"((?:\s+\d+){6})", ln):
            cat, v = m.group(1), m.group(2).split()
            assert int(v[3]) + int(v[4]) == int(v[5]), ln
            pool_n[cat] = int(v[5])
            for (section, label), val in zip(INDORE_SECTIONS, v[:3]):
                out.append(row(d, "pi_eligible_pool", cat, section, val, n=tuple(map(int, v[3:6])),
                               column_raw=label, notes=INDORE_SEC_NOTE))
    for ln in ats:
        if m := re.fullmatch(INDORE_CAT + r"\s+(\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)", ln):
            cat, cnt, lo, hi = m.groups()
            assert int(cnt) == pool_n[cat], f"{d.year} {cat}: ATS count {cnt} != pool {pool_n[cat]}"
            out.append(row(d, "pi_eligible_pool", cat, "aptitude_score", lo, pool_max=float(hi),
                           score_type="scaled_score", out_of=100.0, n=(None, None, int(cnt)),
                           column_raw="Minimum / Maximum of Aptitude Test Score (ATS)", notes=INDORE_ATS_NOTE))
    total = int(next(re.fullmatch(r"(?:Grand )?Total (\d+)", ln).group(1)
                     for ln in ls if re.fullmatch(r"(?:Grand )?Total \d+", ln)))
    assert len(pool_n) == 6 and sum(pool_n.values()) == total, f"{d.year}: pool {pool_n} vs total {total}"
    assert len(out) == 24, f"{d.year}: {len(out)} Indore rows"
    return out


# ---------------------------------------------------------------- IPMAT Rohtak
ROHTAK_NOTE = ("Overall raw-mark minimum (of 480: 120 MCQ, +4/-1) for the PI shortlist; IIM Rohtak has no "
               "sectional cut-off. Counts = applicants meeting the cut-off (= shortlisted for PI).")


def parse_rohtak(d: Doc) -> list[dict]:
    ls = lines_of(d)
    tab = between(ls, r"Minimum Cut-off Marks and No\. of Applicants", r"shortlisted for")
    out, i, total = [], 0, None
    while i < len(tab):
        ln = tab[i]
        if m := re.fullmatch(r"Total (\d+) (\d+) (\d+)", ln):
            total = tuple(map(int, m.groups()))
        elif m := re.fullmatch(r"([A-Za-z][A-Za-z-]*?)?\s*(\d+) (\d+) (\d+) (\d+)", ln):
            label = m.group(1)
            if label is None:  # wrapped label: "DAP-NC-" / numbers / "OBC"
                label = tab[i - 1] + tab[i + 1]
                i += 1
            cut, f, mm, t = map(int, m.groups()[1:])
            assert f + mm == t, ln
            out.append(row(d, "pi_shortlist", label, "overall", str(cut), out_of=ROHTAK_MAX, n=(f, mm, t),
                           column_raw="Minimum Cut-off Marks",
                           notes=ROHTAK_NOTE + ("" if d.year == 2026 else
                                                " Max 480 is from the 2026 rules; earlier years' pattern assumed.")))
        i += 1
    shortlisted = int(next(re.fullmatch(r"Total (\d+)", ln).group(1)
                           for ln in ls[ls.index(next(x for x in ls if "shortlisted for" in x)):]
                           if re.fullmatch(r"Total \d+", ln)))
    sums = (sum(r["n_female"] for r in out), sum(r["n_male"] for r in out), sum(r["n_candidates"] for r in out))
    assert total == sums and total[2] == shortlisted, f"{d.year}: {sums} vs Total {total} / {shortlisted}"
    return out


# ---------------------------------------------------------------- JIPMAT (Bodh Gaya)
BG_SECTIONS = [("quant", "QA"), ("di_lr", "DI"), ("verbal", "VA")]
BG_T3 = "Type III pool: cleared the sectional cut-offs (considered for waitlist EoI later, if required)."
BG_T2 = "Type II: waitlist EoI (offers made against vacant seats)."
BG_T1 = "Type I: provisional admission offer (2023: 'confirmed EoI')."
TOTAL_NOTE = ("Total JIPMAT score cut-off; the unit is not printed - read as raw total marks of 400 "
              "(values exceed 100, so not a percentile).")
PWD_SUBS_2024 = ["PwD -GEN", "PwD -EWS", "PwD -NCOBC", "PwD -SC", "PwD -ST"]
PWD_SUBS_2025 = ["PwD -GEN", "PwD -EWS", "PwD-NCOBC", "PwD -SC", "PwD -ST"]
MERGED = " Source prints one merged cell for all five PwD sub-categories; value repeated per sub-category."


def bg_sections(d, cat, vals, notes, n=None, score_type="raw_marks", column="Sectional cut-off"):
    return [row(d, "type_iii_pool", cat, s, v, score_type=score_type,
                out_of=100.0 if score_type == "percentile" else JIPMAT_MAX[s], n=n,
                column_raw=f"{column}: {label}", notes=notes)
            for (s, label), v in zip(BG_SECTIONS, vals)]


def bg_total(d, stage, cat, val, column, pool="all", n=None, extra=""):
    base = {"type_i_offer": BG_T1, "type_ii_waitlist": BG_T2, "type_iii_pool": BG_T3}[stage]
    if val in ("**", "0"):
        extra += f" Printed '{val}': no cut-off (no offer at this stage for this group)."
    return row(d, stage, cat, "overall", val, pool=pool, out_of=JIPMAT_MAX["overall"], n=n,
               column_raw=column, notes=f"{base} {TOTAL_NOTE}{extra}")


def parse_bg_2023(d: Doc) -> list[dict]:
    ls = lines_of(d)
    out = []
    sec = between(ls, r"Final Sectional cut-off", r"^Total \d+")
    cats = ["GENERAL", "EWS", "NCOBC", "SC", "ST", "PwD"]
    n_all = 0
    for cat, ln in zip(cats, sec[1:]):
        v = ln.split()
        assert v[0] == cat and len(v) in (7, 8), ln
        qa, di, va, n, male, female = v[1:7]
        assert int(male) + int(female) + (int(v[7]) if len(v) == 8 else 0) == int(n), ln
        n_all += int(n)
        out += bg_sections(d, cat, [qa, di, va], f"{BG_T3} Sectional raw score (table heading has no unit; "
                           "same-page score summary is in raw section marks). Counts = students clearing the "
                           "sectional cut-off (transgender counted in the total only).",
                           n=(int(female), int(male), int(n)))
    assert n_all == int(re.fullmatch(r"Total (\d+) .*", next(x for x in ls if re.fullmatch(r"Total \d+ \d+ \d+ \d+", x))).group(1))
    hdr = ["GEN", "EWS", "NCOBC", "SC", "ST", "PwD"]
    for stage, start, end in (("type_i_offer", r"Details of Confirmed Offers", r"Details of Waitlist"),
                              ("type_ii_waitlist", r"Details of Waitlist", r"Students \(Type II\)")):
        blk = between(ls, start, end)
        counts = next(list(map(int, x.split())) for x in blk if re.fullmatch(r"(\d+ ){6}\d+", x))
        cuts = next(re.findall(r"\d+", x) for x in blk if re.fullmatch(r"(Score Cut- )?(\d+ ){5}\d+", x))
        assert sum(counts[1:]) == counts[0] and len(cuts) == 6, (counts, cuts)
        for cat, c, n in zip(hdr, cuts, counts[1:]):
            out.append(bg_total(d, stage, cat, c, "Total Score Cut-off", n=(None, None, n),
                                extra=" Counts = offers made in this list. SNG offers to follow in a later list."))
    return out


def parse_bg_2024(d: Doc) -> list[dict]:
    ls = lines_of(d)
    tab = between(ls, r"^GENERAL 50", r"^Page 1 of 3")
    tab = [ls[ls.index(tab[0]) - 1]] + tab
    out, qual = [], 0
    sect_note = (f"{BG_T3} Sectional raw score (decided by the committee). Counts = total qualified students "
                 "(cleared the sectional cut-off).")
    pwd_sect = None
    for ln in tab:
        if m := re.fullmatch(r"(GENERAL|EWS|NCOBC|SC|ST) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)", ln):
            cat, qa, di, va, n, t1, t2 = m.groups()
            out += bg_sections(d, cat, [qa, di, va], sect_note, n=(None, None, int(n)))
            out.append(bg_total(d, "type_i_offer", cat, t1, "Cut-off for Type I"))
            out.append(bg_total(d, "type_ii_waitlist", cat, t2, "Cut-off for Type II"))
            qual += int(n)
        elif m := re.fullmatch(r"(PwD -\w+) ((?:\d+ ){3})?(\d+) (\d+|\*\*) (\d+|\*\*)", ln):
            cat, sect, n, t1, t2 = m.groups()
            if cat == "PwD -GEN":
                pwd_sect = sect.split()
            assert pwd_sect == ["25", "45", "50"], ln
            out += bg_sections(d, cat, pwd_sect, sect_note + MERGED, n=(None, None, int(n)))
            out.append(bg_total(d, "type_i_offer", cat, t1, "Cut-off for Type I"))
            out.append(bg_total(d, "type_ii_waitlist", cat, t2, "Cut-off for Type II"))
            qual += int(n)
        elif m := re.fullmatch(r"International\* (\d+) (\d+) (\d+) (\d+)", ln):
            qa, di, va, n = m.groups()
            out += bg_sections(d, "International*", [qa, di, va],
                               f"{BG_T3} International applicants (Admission Policy (International-JIPMAT)) are "
                               "shortlisted on the Indian GENERAL cut-offs and then interviewed. Counts = qualified.",
                               n=(None, None, int(n)))
        elif m := re.fullmatch(r"Total (\d+)", ln):
            assert int(m.group(1)) == qual, f"2024 qualified {qual} != Total {ln}"
    assert sorted({r["category_raw"] for r in out}) == sorted(
        ["GENERAL", "EWS", "NCOBC", "SC", "ST", "International*"] + PWD_SUBS_2024), out
    return out


def parse_bg_2025(d: Doc) -> list[dict]:
    ls = lines_of(d)
    tab = between(ls, r"II – GN\* SNG\*", r"^\*GN")
    out = []
    pct_note = (f"{BG_T3} JIPMAT PERCENTILE (sectional and overall), not raw marks - the only Bodh Gaya year "
                "published in percentiles.")
    cols = ["Cut-off for Type II – GN*", "Cut-off for Type II- SNG*", "Cut-off for Type I"]
    for ln in tab:
        if m := re.fullmatch(r"(GENERAL|EWS|NCOBC|SC|ST)((?: \d+){7})", ln):
            cat, v = m.group(1), m.group(2).split()
            out += bg_sections(d, cat, v[:3], pct_note, score_type="percentile", column="Percentile Cut-Off for Type -III")
            out.append(row(d, "type_iii_pool", cat, "overall", v[3], score_type="percentile", out_of=100.0,
                           column_raw="Percentile Cut-Off for Type -III: Over-all", notes=pct_note))
            out.append(bg_total(d, "type_ii_waitlist", cat, v[4], cols[0], pool="gender_neutral"))
            out.append(bg_total(d, "type_ii_waitlist", cat, v[5], cols[1], pool="supernumerary_girls"))
            out.append(bg_total(d, "type_i_offer", cat, v[6], cols[2]))
    # PwD block: merged sectional (30 25 25 36) + merged Type II (140 140) cells
    # span the five sub-rows; Type I is per sub-row.
    pwd = [ln for ln in tab if ln.startswith("PwD")]
    assert pwd == ["PwD -GEN 140 140 230", "PwD -EWS 180", "PwD-NCOBC 30 25 25 36 0", "PwD -SC 154",
                   "PwD -ST 0"], pwd
    t1 = {"PwD -GEN": "230", "PwD -EWS": "180", "PwD-NCOBC": "0", "PwD -SC": "154", "PwD -ST": "0"}
    for cat in PWD_SUBS_2025:
        out += bg_sections(d, cat, ["30", "25", "25"], pct_note + MERGED, score_type="percentile",
                           column="Percentile Cut-Off for Type -III")
        out.append(row(d, "type_iii_pool", cat, "overall", "36", score_type="percentile", out_of=100.0,
                       column_raw="Percentile Cut-Off for Type -III: Over-all", notes=pct_note + MERGED))
        out.append(bg_total(d, "type_ii_waitlist", cat, "140", cols[0], pool="gender_neutral", extra=MERGED))
        out.append(bg_total(d, "type_ii_waitlist", cat, "140", cols[1], pool="supernumerary_girls", extra=MERGED))
        out.append(bg_total(d, "type_i_offer", cat, t1[cat], cols[2]))
    assert len(out) == 70, len(out)
    return out


def parse_bg_2026(d: Doc) -> list[dict]:
    ls = lines_of(d)
    tab = between(ls, r"GN\* SNG\* GN\* SGN\* GN\* SGN\*", r"^\*GN")
    cols = [("type_i_offer", "gender_neutral", "Type I - GN*"), ("type_i_offer", "supernumerary_girls", "Type I- SNG*"),
            ("type_ii_waitlist", "gender_neutral", "Type II- GN*"),
            ("type_ii_waitlist", "supernumerary_girls", "Type II- SGN*"),
            ("type_iii_pool", "gender_neutral", "Type III- GN*"),
            ("type_iii_pool", "supernumerary_girls", "Type III- SGN*")]
    out = []
    for ln in tab:
        m = re.fullmatch(r"(GENERAL|EWS|NCOBC|SC|ST|PwD)((?: \d+){9})", ln)
        assert m, ln
        cat, v = m.group(1), m.group(2).split()
        out += bg_sections(d, cat, v[:3], f"{BG_T3} Sectional cut-off under the heading 'Score' - raw section "
                           "score (not percentile).", column="Score")
        for (stage, pool, col), val in zip(cols, v[3:]):
            extra = " Column printed 'SGN*' (typo for SNG)." if "SGN" in col else ""
            out.append(bg_total(d, stage, cat, val, f"Cut-off: {col}", pool=pool, extra=extra))
    assert len(out) == 54, len(out)
    return out


# ---------------------------------------------------------------- IPMAT-score users
# Their cut-offs are on the institute's OWN weighted sum of IPMAT Indore raw
# section marks - not IIM Indore's normalised ATS, and not comparable to it.
WEIGHTED = {
    "IIM Ranchi": (
        ["General", "EWS", "NC-OBC", "SC", "ST", "DAP (PwD)"], ("Category", "Final Score"),
        "PI shortlist cut-off on IIM Ranchi's final score = 50% of (Quant MCQ + Quant SA raw marks) + 50% of "
        "Verbal Ability raw marks, from the IPMAT Indore test. Announcement of 25 Jun 2024 (archive.org copy; "
        "the live URL now redirects to the home page)."),
    "IIM Sirmaur": (
        ["EWS", "GENERAL", "NC-OBC", "SC", "ST", "PWD"], ("Category", "IPMAT ATS"),
        "BMS (4-year, not IPM) Phase 1 interview shortlist cut-off on IIM Sirmaur's 'IPMAT ATS' = 25% of Quant MCQ "
        "+ 25% of Quant SA + 50% of Verbal Ability raw marks from the IPMAT Indore test - its own weighted raw "
        "sum, NOT IIM Indore's normalised ATS. Table embedded in the BMS Admission Policy 2026-30 page."),
}


def parse_weighted(d: Doc) -> list[dict]:
    from bs4 import BeautifulSoup
    cats, header, note = WEIGHTED[d.institute_name]
    s = BeautifulSoup((RAW / d.file).read_text(encoding="utf-8"), "html.parser")
    for t in s.find_all("table"):
        rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in t.find_all("tr")]
        if tuple(header) in [tuple(r) for r in rows]:
            body = rows[[tuple(r) for r in rows].index(tuple(header)) + 1:]
            break
    else:
        raise SystemExit(f"{d.file}: no table headed {header}")
    assert [r[0] for r in body] == cats, body
    return [row(d, "pi_shortlist", cat, "overall", val, score_type="weighted_raw_marks",
                column_raw=header[1], notes=note) for cat, val in body]


PARSERS = {"IPMAT Indore": parse_indore, "IPMAT Rohtak": parse_rohtak}
BG = {2023: parse_bg_2023, 2024: parse_bg_2024, 2025: parse_bg_2025, 2026: parse_bg_2026}


def build() -> pd.DataFrame:
    rows = []
    for d in DOCS:
        if d.institute_name in WEIGHTED:
            rows += parse_weighted(d)
        else:
            rows += (BG[d.year] if d.exam == "JIPMAT" else PARSERS[d.exam])(d)
    out = pd.DataFrame(rows)
    for c in ("n_female", "n_male", "n_candidates", "year", "source_page"):
        out[c] = pd.to_numeric(out[c]).astype("Int64")
    for c in ("min_marks", "pool_max_marks", "out_of"):
        out[c] = pd.to_numeric(out[c]).astype("float64")
    return out


def check_transcription(out: pd.DataFrame) -> int:
    """Every Indore / Rohtak number equals the independent hand transcription."""
    t = pd.read_csv(TRANSCRIBED)
    norm = lambda s: s.replace("NCOBC", "NC-OBC")  # transcription normalised this spelling
    measure = {"quant_sa": "section_min_QA_SA", "quant_mcq": "section_min_QA_MCQ", "verbal": "section_min_VA",
               "overall": "overall_min"}
    got = {}
    for r in out[out.institute_name.isin(["IIM Indore", "IIM Rohtak"])].itertuples():
        key = (r.exam, r.year, norm(r.category_raw))
        if r.section == "aptitude_score":
            got[key + ("ATS_min",)] = (r.min_marks, None, None, r.n_candidates)
            got[key + ("ATS_max",)] = (r.pool_max_marks, None, None, r.n_candidates)
        else:
            got[key + (measure[r.section],)] = (r.min_marks, r.n_female, r.n_male, r.n_candidates)
    n = 0
    for r in t.itertuples():
        g = got.pop((r.exam, r.exam_year, r.category, r.measure))
        want = (float(r.value), r.n_female, r.n_male, r.n_total)
        for a, b in zip(g, want):
            if pd.isna(a) and pd.isna(b):
                continue
            if pd.isna(a) or pd.isna(b) or abs(float(a) - float(b)) > 1e-9:
                raise SystemExit(f"transcription mismatch {r.exam} {r.exam_year} {r.category} {r.measure}: "
                                 f"parsed {g} vs transcribed {want}")
            n += 1
    assert not got, f"parsed but not transcribed: {sorted(got)}"
    return n


def check(out: pd.DataFrame) -> None:
    grain = list(TABLES[0].grain)
    dup = out[out.duplicated(grain, keep=False)]
    if len(dup):
        raise SystemExit(f"duplicate grain rows:\n{dup[grain]}")
    assert out.score_type.isin({"raw_marks", "scaled_score", "percentile", "weighted_raw_marks"}).all()
    assert out.pool.isin({"all", "gender_neutral", "supernumerary_girls"}).all()
    ok = out.out_of.isna() | out.min_marks.isna() | (out.min_marks <= out.out_of)
    assert ok.all(), out[~ok]
    assert (out.min_marks.notna() | out.value_raw.isin(["**", "0"])).all()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    fetch_raw()
    out = build()
    check(out)
    n = check_transcription(out)
    print(f"ipm_fact_cutoffs: {len(out):,} rows; {n} Indore/Rohtak values match the hand transcription")
    print(out.groupby(["institute_name", "year"]).size().unstack(0).fillna(0).astype(int).to_string())
    if args.dry_run:
        return
    t = TABLES[0]
    CLEAN.mkdir(parents=True, exist_ok=True)
    out.to_parquet(t.local_path, index=False)
    out.to_csv(t.local_path.with_suffix(".csv"), index=False)
    print(f"  wrote {t.local_path.relative_to(CLEAN.parent)} (+ .csv)")


if __name__ == "__main__":
    main()

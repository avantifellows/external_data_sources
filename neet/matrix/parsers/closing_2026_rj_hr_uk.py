#!/usr/bin/env python3
"""
Stage 2 for Rajasthan / Haryana / Uttarakhand 2026: PII-free per-allotment rows (written by
parse_rajasthan_2026.py / parse_haryana_2026.py / parse_uttarakhand_2026.py into a scratch
cache, never into git or extracted/) -> closing NEET AIR per bucket.

Outputs to extracted/ (GCS extracted/ layer), one pair per state:
    <state>_2026_by_round.csv  one row per (bucket, round) incl. stray rounds, for the record
    <state>_2026_closing.csv   one row per bucket: the closing used by neet_fact_cutoffs

CLOSING RULE (per state, decided from the lists themselves):
    Rajasthan   lists are CUMULATIVE (R2/R3 carry every seat-holder, with 'Did not opt for
                upgradation' / 'Upgraded' remarks) -> closing = R3, the last regular round.
    Haryana     lists are NOT cumulative (R2/R3 list only that round's participants; R1 holders
                who sat out are absent) -> closing = max AIR over R1, R2, R3.
    Uttarakhand broadsheets list only the round's participants -> max AIR over R1, R2, R3.
    Stray / special-stray / BDS-only extra rounds are never used for the closing.

Usage: python -I closing_2026_rj_hr_uk.py <cache dir> <extracted dir> [rj hr uk]
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

COLS = ["track", "college_state", "institute", "program", "category_raw", "category_label",
        "seat_type", "seat_gender", "closing_rank", "rank_space", "round", "exam_year", "source",
        "college_type_source", "opening_rank"]


def _read(p):
    return list(csv.DictReader(open(p)))


def _write(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["institute"], r["program"], r["seat_type"],
                                                r["category_raw"], r["round"])))


def _agg(rows_by_round, key_fn):
    """-> {round: {key: (min_air, max_air, n)}}"""
    out = {}
    for rnd, rows in rows_by_round.items():
        b = {}
        for r in rows:
            k = key_fn(r)
            if k is None:
                continue
            a = int(r["air"])
            lo, hi, n = b.get(k, (a, a, 0))
            b[k] = (min(lo, a), max(hi, a), n + 1)
        out[rnd] = b
    return out


def _emit(state, per_round, closing_rounds, closing_label, source, meta_fn, ctype_fn):
    by_round, closing = [], []
    for rnd, b in per_round.items():
        for k, (lo, hi, n) in b.items():
            by_round.append(dict(meta_fn(k), track=state, college_state=state, closing_rank=hi,
                                 opening_rank=lo, rank_space="NEET AIR", round=rnd, exam_year=2026,
                                 source=source.replace("{round}", rnd.lower().replace(" ", "_")),
                                 college_type_source=ctype_fn(k)))
    keys = set().union(*[per_round[r].keys() for r in closing_rounds])
    for k in keys:
        vals = [per_round[r][k] for r in closing_rounds if k in per_round[r]]
        closing.append(dict(meta_fn(k), track=state, college_state=state,
                            closing_rank=max(v[1] for v in vals), opening_rank=min(v[0] for v in vals),
                            rank_space="NEET AIR", round=closing_label, exam_year=2026,
                            source=source.replace("{round}", "closing"),
                            college_type_source=ctype_fn(k)))
    return by_round, closing


# ════════════════════════════════════════════════════════════ Haryana
HR_VERT = ["OPEN_CAT", "SC_DEPRIVED", "OSC", "BCA", "BCB", "EWS"]
HR_LABEL = {"OPEN_CAT": "Open Category", "OSC": "Other Scheduled Castes",
            "SC_DEPRIVED": "Deprived Scheduled Castes", "BCA": "Backward Classes Block-A",
            "BCB": "Backward Classes Block-B", "EWS": "Economically Weaker Section",
            "PWBD": "Persons with Benchmark Disabilities",
            "ESM_FF": "Ex-Servicemen / Freedom Fighter dependants (all priorities)",
            "MGT": "Management quota", "NRI": "NRI quota (Categories I-VI)",
            "MINORITY": "Minority quota"}
# Haryana Govt notification (5.PDF, Gazette 27.08.2026) para 4 names the government colleges;
# Maharaja Agrasen MC Agroha is 'Government Aided' there and is recorded as Govt.
HR_GOVT = re.compile(r"PGIMS|PGIDS|Bhagat Phool Singh|Hasan Khan Mewati|Kalpana Chawla|"
                     r"Atal Bihari Vajpayee|ESIC|Neki Ram Sharma|Maharishi Chyawan|Maharaja Agrasen", re.I)


def hr_bucket(r):
    c = r["category"].upper()
    course = {"M.B.B.S.": "MBBS", "B.D.S.": "BDS"}.get(r["course"])
    if not course:
        return None
    if c.startswith("NRI"):
        cat, seat = "NRI", "NRI"
    elif c == "MGT":
        cat, seat = "MGT", "Management"
    elif c == "MINORITY":
        cat, seat = "MINORITY", "Minority"
    else:
        v = next((x for x in HR_VERT if c == x or c.startswith(x + "_")), None)
        if not v:
            raise ValueError(f"unknown Haryana category {c!r}")
        rest = c[len(v):]
        h = "PWBD" if "PWBD" in rest else "ESM_FF" if "ESM" in rest else ""
        cat, seat = (f"{v} ({h})" if h else v), "State Quota"
    return (r["institute"], course, cat, seat)


def hr_meta(k):
    inst, prog, cat, seat = k
    base, _, h = cat.partition(" (")
    lab = HR_LABEL.get(base, "") + (f" - {HR_LABEL[h.rstrip(')')]}" if h else "")
    return dict(institute=inst, program=prog, category_raw=cat, category_label=lab,
                seat_type=seat, seat_gender="Gender-Neutral")


def haryana(cache):
    files = {"R1": "162", "R2": "175", "R3": "186", "Stray": "205", "Special Stray": "212",
             "R6 (BDS)": "218"}
    per = _agg({r: _read(cache / f"hr26_{f}_allotments_nopii.csv") for r, f in files.items()}, hr_bucket)
    return _emit("Haryana", per, ["R1", "R2", "R3"], "R1+R2+R3 (max)",
                 "haryana_2026_{round}_allotments", hr_meta,
                 lambda k: "Govt" if HR_GOVT.search(k[0]) else "Private")


# ════════════════════════════════════════════════════════════ Rajasthan
RJ_SEAT = re.compile(r"^(UR|EB|MB|OB|SC|ST|SA)(B|G)$")
RJ_HORIZ = re.compile(r"^(PwBD|EXS|WPP)[-\s]*[IVX0-9]*$", re.I)
RJ_LABEL = {"UR": "Unreserved", "EB": "EWS", "MB": "MBC (Most Backward Class)", "OB": "OBC",
            "SC": "Scheduled Caste", "ST": "Scheduled Tribe", "SA": "Scheduled Area (TSP)"}


def rj_bucket(r):
    code = r["seat_code"].strip()
    if not RJ_SEAT.match(code):
        raise ValueError(f"unknown Rajasthan seat code {code!r}")
    # horizontal pools only: PwBD, EXS-I..V (ex-serviceman), WPP1..3 (war widow / personnel).
    # 'NRI Verified (...)' is NOT horizontal: it marks NRI-eligibility, the pool is seat_type.
    m = RJ_HORIZ.match(r["addl"].strip())
    h = m.group(1).upper() if m else ""
    cat = f"{code} ({h})" if h else code
    return (r["institute"], r["program"].upper(), cat, r["seat_type"])


def rj_meta(k):
    inst, prog, cat, seat = k
    code = cat[:3]
    lab = RJ_LABEL[code[:2]] + (" - girls' seat" if code[2] == "G" else " - general seat")
    if "(" in cat:
        lab += {"PWBD": " - PwBD", "EXS": " - Ex-Serviceman dependant", "WPP": " - war widow / personnel"}.get(
            cat.split("(")[1].rstrip(")"), " - " + cat.split("(")[1].rstrip(")"))
    return dict(institute=inst, program=prog, category_raw=cat, category_label=lab, seat_type=seat,
                seat_gender="Female-only" if code[2] == "G" else "Gender-Neutral")


def rajasthan(cache):
    files = {"R1": "75", "R2": "111", "R3": "159"}
    rows = {r: _read(cache / f"rj26_{f}_allotments_nopii.csv") for r, f in files.items()}
    # college type as the SEAT MATRIX states it: a college with a 'Government' seat pool is listed
    # under the Govt / RUHS-CMS / Govt-Society RAJMES sections; 'General' pools are the
    # 'Private Colleges (Gen. Seat)' section.
    govt = {r["institute"] for rs in rows.values() for r in rs if r["seat_type"] == "Government"}
    priv = {r["institute"] for rs in rows.values() for r in rs if r["seat_type"] == "General"}
    per = _agg(rows, rj_bucket)
    return _emit("Rajasthan", per, ["R3"], "R3 (cumulative final regular round)",
                 "rajasthan_2026_{round}_allotments", rj_meta,
                 lambda k: "Govt" if k[0] in govt and k[0] not in priv else
                 "Private" if k[0] in priv and k[0] not in govt else "")


# ════════════════════════════════════════════════════════════ Uttarakhand  (filled in after audit)
UK_VERT = {"UR": "Unreserved", "OBC(NCL)": "OBC (non-creamy layer)", "SC": "Scheduled Caste",
           "ST": "Scheduled Tribe", "EWS": "EWS"}
UK_HORIZ = {"OPEN": "open seat", "WOMEN": "women's seat", "DPW": "Defence Personnel Wards",
            "PWD": "PwD", "FF": "Freedom Fighter dependants", "ORPHAN": "orphan",
            "WKM": "Wards of Kashmiri Migrants"}
UK_QUOTA = {"STATE QUOTA SEATS": "State Quota", "ALL INDIA OPEN QUOTA SEATS": "All India Open Quota",
            "NRI QUOTA SEATS": "NRI Quota"}


def uk_bucket(r):
    if not r["college"].strip():
        return None
    cat = r["category"].replace(" ", "")          # the PDF wraps 'OBC(NCL)(OP EN)'
    seat = UK_QUOTA[r["quota"].strip()]
    prog = "BDS" if "dental" in r["college"].lower() else "MBBS"
    return (r["college"].strip(), prog, cat, seat)


def uk_meta(k):
    inst, prog, cat, seat = k
    m = re.match(r"^(UR|OBC\(NCL\)|SC|ST|EWS)(?:\((\w+)\))?$", cat)
    if not m:
        raise ValueError(f"unknown Uttarakhand category {cat!r}")
    lab = UK_VERT[m.group(1)] + (f" - {UK_HORIZ[m.group(2)]}" if m.group(2) else "")
    return dict(institute=inst, program=prog, category_raw=cat, category_label=lab, seat_type=seat,
                seat_gender="Female-only" if m.group(2) == "WOMEN" else "Gender-Neutral")


def uttarakhand(cache):
    files = {"R1": "R1", "R2": "R2", "R3": "R3", "Stray": "Stray", "Special Stray": "Special_Stray"}
    rows = {r: [x for x in _read(cache / f"uk26_{f}_nopii.csv") if x["air"]] for r, f in files.items()}
    # Information Bulletin 2026 para 1(a)-(d): All India Open quota and NRI seats exist only in
    # PRIVATE colleges, and every BDS college is private; MBBS state-quota-only colleges are the
    # government colleges.
    priv = {x["college"].strip() for rs in rows.values() for x in rs
            if x["college"].strip() and (x["quota"].strip() != "STATE QUOTA SEATS" or "dental" in x["college"].lower())}
    per = _agg(rows, uk_bucket)
    return _emit("Uttarakhand", per, ["R1", "R2", "R3"], "R1+R2+R3 (max)",
                 "uttarakhand_2026_{round}_broadsheet", uk_meta,
                 lambda k: "Private" if k[0] in priv else "Govt")


def main():
    cache, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    which = sys.argv[3:] or ["rj", "hr", "uk"]
    outdir.mkdir(parents=True, exist_ok=True)
    for code, fn, name in [("rj", rajasthan, "rajasthan"), ("hr", haryana, "haryana"),
                           ("uk", uttarakhand, "uttarakhand")]:
        if code not in which:
            continue
        by_round, closing = fn(cache)
        keys = [(r["institute"], r["program"], r["category_raw"], r["seat_type"]) for r in closing]
        assert len(keys) == len(set(keys)), f"{name}: duplicate closing buckets"
        _write(outdir / f"{name}_2026_by_round.csv", by_round)
        _write(outdir / f"{name}_2026_closing.csv", closing)
        print(f"{name}: {len(closing)} closing rows, {len(by_round)} by-round rows")


if __name__ == "__main__":
    main()

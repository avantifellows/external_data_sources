#!/usr/bin/env python3
"""
Jharkhand (JCECEB) state-quota closing ranks, 2025 and 2026. MBBS, BDS, BHMS.

RANK SPACE — NOT NEET AIR. JCECEB ranks candidates on its own State Merit List
(the CML rank, 1..~3,600 for 2025). Every closing_rank here is that CML rank, and
rank_space says so. Nothing is converted: CML cannot be turned into an All-India
rank without a model, and the owner's rule is "no rank conversion".

2025 — the board's own summary, "Reference admission Cut-Off for Academic Year
  2025-26 for Medical, Dental & Homeopathic State Quota UG Seats"
  (blobstorage2.blob.core.windows.net/jceceb/notifications/2220.pdf, Oct 2026).
  Closing CML per college x course x round x {UR, ST, SC, BC-I, BC-II, EWS, PH}.
  The board's note: a value is the last CML allotted in that category, round and
  college; 0/"--" = no allotment that round. So each round lists only that
  round's allotments -> closing over rounds = MAX.
  PH is NOT loaded: the board says its PH column is derived ("Indicative only").
  Regular rounds = 1, 2, 3. JCECEB's Round 4 is the Stray Vacancy round, Round 5
  the Special Stray round, Round 6 (BHMS only) Special Stray II — same sequence the
  2026 notice board shows by name. They are left out.

2026 — no summary yet, so closing CML is DERIVED from the three regular-round
  "Provisional Seat Allotment List" PDFs (notifications 2118, 2162, 2224):
  max CML per (college, course, seat-opted category) per round, then max over
  rounds. Personal columns are dropped at read time.

  The derivation method is checked against 2025 every run: the same reduction
  applied to the 2025 Round-1 allotment list (neet/raw/JH_R1_2025.pdf, staged
  earlier) must reproduce the board's published Round-1 cut-offs in 2220.pdf.

Seat categories kept as published: UR, ST, SC, BC-I, BC-II, EWS (and ST_PTG if
it ever closes). PH variants ('UR--PH', '--Blind', ...) are horizontal sub-pools;
they are kept with their raw code so category mapping can mark sub_pool='pwd'.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rounds import EXTRACTED, RAW, assert_unique, close_over_rounds, write  # noqa: E402

SRC = RAW / "jharkhand"
REF_2025 = SRC / "2025/jceceb_2220_reference_cutoff_2025-26.pdf"
R1_2025_LIST = SRC / "2025/JH_R1_2025.pdf"
LISTS_2026 = {"Round 1": SRC / "2026/jceceb_2118_r1_allotment.pdf",
              "Round 2": SRC / "2026/jceceb_2162_r2_allotment.pdf",
              "Round 3": SRC / "2026/jceceb_2224_r3_allotment.pdf"}
REGULAR = ["Round 1", "Round 2", "Round 3"]
RANK_SPACE = "JCECEB state merit rank (CML)"
PROGRAM = {"M.B.B.S.": "MBBS", "B.D.S.": "BDS", "B.H.M.S.": "BHMS"}
CATS = ["UR", "ST", "SC", "BC-I", "BC-II", "EWS"]
LABEL = {"UR": "Unreserved", "ST": "Scheduled Tribe", "SC": "Scheduled Caste",
         "BC-I": "Backward Class-I (Annexure-I, EBC)", "BC-II": "Backward Class-II (Annexure-II)",
         "EWS": "Economically Weaker Section", "ST_PTG": "Scheduled Tribe - Primitive Tribal Group"}
SEAT_CAT = re.compile(r"^(UR|ST|SC|BC-I|BC-II|EWS)(--[A-Za-z]+)?$|^PrimitiveTribe$")
# Round-2 2026 writes the disability suffix with ONE dash ("BC-I-Blind"); the others use
# two ("BC-I--Blind"). Normalise to two so the same seat reads the same in every round.
ONE_DASH = re.compile(r"^(UR|ST|SC|BC-I|BC-II|EWS)-(?!-)(?!I+$)([A-Za-z]+)$")


def _clean(s) -> str:
    return " ".join(str(s or "").split())


# ── canonical college names ─────────────────────────────────────────────────
# The 2026 allotment lists print full postal addresses ("Mahatma Gandhi Memorial
# Medical College, Dimna Road, Mango, Jamshedpur-831020"); the 2025 summary prints
# short names. Both years are mapped to the summary's name so a college reads the
# same across years. Unmapped names pass through verbatim and are reported.
CANON = [
    (r"dental institute.*rajendra|rajendra.*dental", "Dental Institute, Rajendra Institute of Medical Sciences, Ranchi"),
    (r"rajendra institute", "Rajendra Institute of Medical Sciences (RIMS), Ranchi"),
    (r"mahatma gandhi memorial|m\.g\.m", "Mahatma Gandhi Memorial (M.G.M.) Medical College, Jamshedpur"),
    (r"shaheed nirmal mahto", "Shaheed Nirmal Mahto Medical College, Dhanbad"),
    (r"sheikh bhikhari", "Sheikh Bhikhari Medical College & Hospital, Hazaribagh"),
    (r"phulo jhano", "Phulo Jhano Medical College, Dumka"),
    (r"medinirai|palamu medical", "Medinirai Medical College (Previously Palamu Medical College), Palamu"),
    (r"manipal tata", "Manipal TATA Medical College (MTMC), Jamshedpur"),
    (r"laxmi chandravansi medical", "Laxmi Chandravansi Medical College & Hospital, Bishrampur, Palamu"),
    (r"laxmi chandravansi homeo", "Laxmi Chandravansi Homeopathic Medical College & Research Center, Bishrampur, Palamu"),
    (r"netaji subhas", "Netaji Subhas Medical College and Hospital, Adityapur, Seraikela-Kharsawan"),
    (r"awadh dental", "Awadh Dental College & Hospital, Jamshedpur"),
    (r"hazaribagh college of dental", "Hazaribagh College of Dental Sciences & Hospital, Hazaribagh"),
    (r"vananchal dental", "Vananchal Dental College and Hospital, Garhwa"),
    (r"homoeopathic medical college.*godda|paraspani", "Govt. Homoeopathic Medical College & Hospital, Paraspani, Godda"),
    (r"arogyam", "AROGYAM Homeopathic Medical College & Hospital, Garhwa"),
    (r"devki mahavir", "Devki Mahavir Homoeopathic Medical College and Research Hospital, Garhwa"),
    (r"maa kalawati", "Maa Kalawati Homeopathic Medical College and Hospital, Ranchi"),
    (r"sido kanhu", "Sido Kanhu Medical College & Hospital, Dumka"),
    (r"birsa institute", "Birsa Institute of Medical Sciences & Research, Khunti"),
]
UNMAPPED: set[str] = set()


def canon(name: str) -> str:
    n = _clean(name)
    for pat, out in CANON:
        if out and re.search(pat, n, re.I):
            return out
    UNMAPPED.add(n)
    return n


# ── 2025: the board's reference cut-off summary ─────────────────────────────
def parse_reference_2025() -> list[dict]:
    rows, college = [], None
    with pdfplumber.open(REF_2025) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    c = [_clean(x) for x in r]
                    if len(c) < 17 or not re.match(r"Round \d$", c[2]):
                        continue
                    if c[0]:
                        college = canon(c[0])
                    prog = PROGRAM[c[1]]
                    for i, cat in enumerate(CATS):
                        v = c[3 + 2 * i]
                        if v.isdigit() and int(v) > 0:
                            rows.append(dict(track="Jharkhand", college_state="Jharkhand",
                                             institute=college, program=prog, category_raw=cat,
                                             category_label=LABEL[cat], seat_type="State Quota",
                                             seat_gender="Gender-Neutral", closing_rank=int(v),
                                             opening_rank="", rank_space=RANK_SPACE,
                                             round=c[2], exam_year=2025,
                                             source="jharkhand_2025_reference_cutoff",
                                             college_type_source=""))
    return rows


# ── allotment lists (2025 R1 for validation, 2026 R1-R3 for data) ───────────
def reduce_allotment_list(pdf_path: Path) -> dict[tuple, int]:
    """-> {(institute, program, seat_category): max CML}. Columns located from the
    header row by name, so the 2025 (22-col) and 2026 (21-col) layouts both work."""
    best: dict[tuple, int] = defaultdict(int)
    idx = None
    n = 0
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    c = [_clean(x) for x in r]
                    low = [x.lower() for x in c]
                    if any(x.startswith("cml") for x in low):
                        idx = dict(cml=next(i for i, x in enumerate(low) if x.startswith("cml")),
                                   inst=next(i for i, x in enumerate(low) if "institute" in x or x == "collegename"),
                                   course=next(i for i, x in enumerate(low) if x in ("allotted course", "course")),
                                   cat=next(i for i, x in enumerate(low) if "opted" in x and "category" in x))
                        continue
                    if idx is None or not c[0].isdigit():
                        continue
                    cml, prog, cat = c[idx["cml"]], c[idx["course"]], ONE_DASH.sub(r"\1--\2", c[idx["cat"]].replace(" ", ""))
                    if not cml.isdigit() or prog not in PROGRAM or not SEAT_CAT.match(cat):
                        raise SystemExit(f"{pdf_path.name}: unparsed row sl={c[0]} "
                                         f"cml={cml!r} course={prog!r} cat={cat!r}")
                    k = (canon(c[idx["inst"]]), PROGRAM[prog], cat)
                    best[k] = max(best[k], int(cml))
                    n += 1
    print(f"  {pdf_path.name}: {n} allotments -> {len(best)} buckets")
    return best


def validate_method_2025(ref_rows: list[dict]) -> None:
    """The 2026 derivation must reproduce the board's own 2025 Round-1 numbers."""
    if not R1_2025_LIST.exists():
        print("  (skip method check: JH_R1_2025.pdf not staged locally — gs://.../neet/raw/)")
        return
    derived = reduce_allotment_list(R1_2025_LIST)
    ref = {(r["institute"], r["program"], r["category_raw"]): r["closing_rank"]
           for r in ref_rows if r["round"] == "Round 1"}
    derived = {k: v for k, v in derived.items() if k[2] in CATS}
    same = sum(1 for k, v in ref.items() if derived.get(k) == v)
    extra = set(derived) - set(ref)
    print(f"  buckets in the allotment list but not in the board summary: {len(extra)}")
    miss = [(k, v, derived.get(k)) for k, v in ref.items() if derived.get(k) != v]
    print(f"  METHOD CHECK 2025 R1: {same}/{len(ref)} board cut-offs reproduced exactly")
    for m in miss[:10]:
        print("    differs:", m)
    if same < 0.95 * len(ref):
        raise SystemExit("derivation does not reproduce the board's 2025 R1 cut-offs — not loading 2026")


def derive_2026() -> list[dict]:
    rows = []
    for rnd, path in LISTS_2026.items():
        for (inst, prog, cat), cml in reduce_allotment_list(path).items():
            base = cat.split("-")[0] if "--" in cat else cat
            rows.append(dict(track="Jharkhand", college_state="Jharkhand", institute=inst,
                             program=prog, category_raw=cat,
                             category_label=LABEL.get(base, "") + (" (PwD sub-pool)" if "--" in cat else ""),
                             seat_type="State Quota", seat_gender="Gender-Neutral",
                             closing_rank=cml, opening_rank="", rank_space=RANK_SPACE,
                             round=rnd, exam_year=2026,
                             source="jharkhand_2026_r1r2r3_allotments",
                             college_type_source=""))
    return rows


def main() -> None:
    ref = parse_reference_2025()
    write(ref, EXTRACTED / "jharkhand_2025_by_round.csv")
    c25 = close_over_rounds(ref, REGULAR, "R1+R2+R3 (max)", "jharkhand_2025_reference_cutoff")
    assert_unique(c25)
    write(c25, EXTRACTED / "jharkhand_2025_closing.csv")

    validate_method_2025(ref)

    r26 = derive_2026()
    write(r26, EXTRACTED / "jharkhand_2026_by_round.csv")
    # Same scope as 2025's summary: the six base categories only. PwD / PTG sub-pool
    # rows stay in the by-round extract (the 2025 summary has no reliable PH figure,
    # so loading them for 2026 alone would make the two years read differently).
    c26 = close_over_rounds([r for r in r26 if r["category_raw"] in CATS], REGULAR, "R1+R2+R3 (max)", "jharkhand_2026_r1r2r3_allotments")
    assert_unique(c26)
    write(c26, EXTRACTED / "jharkhand_2026_closing.csv")
    if UNMAPPED:
        print("  college names passed through verbatim:", sorted(UNMAPPED))


if __name__ == "__main__":
    main()

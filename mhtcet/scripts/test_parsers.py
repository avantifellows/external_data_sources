"""Regression tests for the MHT-CET PDF parsers. No PDFs needed.

    python scripts/test_parsers.py

Each test pins a way the parsers once dropped or corrupted real rows (most
measured on the 2025-26 PDFs). The category and gender ones matter most: they
decide what a student is told they can apply for. The text fixtures are
shaped like `pdftotext -layout` output of the real PDFs; candidate names in
them are placeholders.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mh_cap
import pandas as pd
import parse_ai_pdfs as ai
import parse_arch_pdfs as arch
import parse_cap_pdfs as cap


def table(*lines: str) -> str:
    """A minimal cutoff-list page: college, course, status, quota, then lines."""
    return "\n".join([
        "03012 - Veermata Jijabai Technological Institute(VJTI), Matunga, Mumbai",
        "",
        "0301224510 - Computer Engineering",
        "Status: Government-Aided Autonomous",
        "",
        "  State Level",
        "",
        *lines,
    ])


class TestScoresArePairedWithTheirMeritNumbers(unittest.TestCase):
    """Every cell prints a merit number with its score in brackets below it.

    The futures-v2 parser blanked the bracketed figures out, so the table had
    no percentile for engineering or pharmacy although every cell prints one.
    """

    TEXT = table(
        "      Stage      GOPENS          GSCS            LOPENS",
        "",
        "       I      119            4363           179",
        "              (99.9456266)   (98.7176394)   (99.9231602)",
    )

    def test_each_score_lands_on_the_merit_number_above_it(self):
        rows = cap.parse_state_quota_text(self.TEXT, "R2")
        got = {(r["category_raw"], r["rank"], r["score"]) for r in rows}
        self.assertEqual(got, {("GOPENS", 119, 99.9456266),
                               ("GSCS", 4363, 98.7176394),
                               ("LOPENS", 179, 99.9231602)})

    def test_a_missing_score_is_an_error_not_a_guess(self):
        text = self.TEXT.replace("   (99.9231602)", "")
        with self.assertRaisesRegex(ValueError, "2 bracketed scores under 3 merit numbers"):
            cap.parse_state_quota_text(text, "R2")

    def test_a_score_out_of_column_is_an_error(self):
        text = self.TEXT.replace("              (99.9456266)", "                    (99.9456266)")
        with self.assertRaises(ValueError):
            cap.parse_state_quota_text(text, "R2")

    def test_wrapped_stage_label_on_the_score_line_is_allowed(self):
        # "I-Non" / "PWD": the second half of a stage label prints on the
        # score line.
        text = table(
            "      Stage      GOPENS          PWDOPENS",
            "",
            "      I-Non                     40339",
            "      PWD                       (88.0599617)",
        )
        rows = cap.parse_state_quota_text(text, "R2")
        self.assertEqual([(r["category_raw"], r["rank"], r["score"]) for r in rows],
                         [("PWDOPENS", 40339, 88.0599617)])


class TestOverflowBlock(unittest.TestCase):
    """A table too wide for the page prints its last columns at the top of the
    next page: the category codes, then values, with no "Stage" line.

    The futures-v2 parser read those values against the previous page's
    column positions, so e.g. at 06273 / 0627337210 in CAP I the DEFRNT2S
    cutoff 11583 was stored as GOPENS and the first overflow value dropped.
    """

    TEXT = table(
        "      Stage      GOPENS          GSCS",
        "",
        "       I      7614           23630",
        "              (97.8211602)   (93.1055879)",
        "",
        " PWDROBC        DEFRNT2S       EWS",
        "    S",
        "",
        "66134          11583          7686",
        "(79.8919296)   (96.6783217)   (97.7924183)",
    )

    def test_overflow_values_take_their_own_headings(self):
        rows = cap.parse_state_quota_text(self.TEXT, "R1")
        got = {(r["category_raw"], r["rank"], r["score"], r["stage"]) for r in rows}
        self.assertEqual(got, {
            ("GOPENS", 7614, 97.8211602, "I"), ("GSCS", 23630, 93.1055879, "I"),
            ("PWDROBC", 66134, 79.8919296, "I"), ("DEFRNT2S", 11583, 96.6783217, "I"),
            ("EWS", 7686, 97.7924183, "I"),
        })

    def test_a_lone_value_at_the_left_margin_is_not_a_page_number(self):
        text = table(
            "      Stage      GOPENS",
            "       I      7614",
            "              (97.8211602)",
            "     EWS",
            "9510",
            "(97.2778140)",
            "                                                                     1",
        )
        rows = cap.parse_state_quota_text(text, "R1")
        self.assertIn(("EWS", 9510), {(r["category_raw"], r["rank"]) for r in rows})
        self.assertEqual(len(rows), 2, "the indented page number is not a value")


class TestChoiceCodesWithLetters(unittest.TestCase):
    """F (female-only), U (un-aided), K (Konkan) and L (regional language)
    courses have a letter on the choice code. The futures-v2 parser matched
    10 digits only, so their cutoffs were merged into whichever course was
    printed before them: ~45 lists a round in engineering, 7 in pharmacy, and
    two female-only architecture institutes dropped altogether.
    """

    def test_lettered_code_starts_its_own_course(self):
        text = table(
            "      Stage      GOPENS",
            "       I      239",
            "              (99.1604144)",
            "",
            "0301682370U - Pharmacy",
            " Status: Un-Aided Autonomous",
            "  State Level",
            "      Stage      GOPENS",
            "       I      2025",
            "              (93.0000000)",
        )
        rows = cap.parse_state_quota_text(text, "R1")
        self.assertEqual([(r["branch_code"], r["rank"]) for r in rows],
                         [("0301224510", 239), ("0301682370U", 2025)])


class TestNumbersThatAreNotCutoffs(unittest.TestCase):

    def test_single_digit_merit_numbers_are_kept(self):
        # ICT Mumbai pharmacy, CAP I: LOPENS closed at merit number 5. The old
        # \\d{2,7} token dropped it.
        text = table(
            "      Stage      GOPENS          LOPENS",
            "       I      32             5",
            "              (99.8347624)   (99.9584526)",
        )
        rows = cap.parse_state_quota_text(text, "R1")
        self.assertIn(("LOPENS", 5, 99.9584526),
                      {(r["category_raw"], r["rank"], r["score"]) for r in rows})

    def test_stamped_page_header_is_skipped(self):
        # A letter of the vertical margin stamp sits in front of the header;
        # "(4 Years)" must not become a merit number.
        text = table(
            "      Stage      GOPENS          EWS",
            "       I      81975          197682",
            "              (74.0630785)   (7.2413793)",
            "   r     Cut Off List for Maharashtra & Minority Seats of CAP Round - III for the "
            "Admission to the First Year Under Graduate Technical Courses in Engineering "
            "and Technology (4 Years) &",
        )
        rows = cap.parse_state_quota_text(text, "R3")
        self.assertEqual(sorted(r["rank"] for r in rows), [81975, 197682])

    def test_year_in_header_is_skipped(self):
        for header in (
            "        Degree Courses In Engineering and Technology & Master of Engineering "
            "and Technology (Integrated 5 Years) for the Year 2025-26",
            " Cut Off Merit of Maharashtra & Minority Seats of CAP Round-II for Admission to "
            "the First Year Under Graduate Technical Course in B .Pharmacy & Post Graduate "
            "Pharm.D. for the Year 2025-26",
        ):
            text = table("      Stage      GOPENS", "       I      239",
                         "              (99.1604144)", header)
            self.assertEqual([r["rank"] for r in cap.parse_state_quota_text(text, "R2")], [239])


class TestScoreCheck(unittest.TestCase):

    def test_scores_far_from_their_neighbours_fail(self):
        import pandas as pd
        n = 2000
        good = pd.DataFrame({"round": "R1", "college_code": "03012",
                             "branch_code": "0301224510", "category_raw": "GOPENS",
                             "rank": range(1, n + 1),
                             "score": [100 - i * 0.01 for i in range(n)]})
        mh_cap.check_scores_follow_ranks(good, "ok")
        bad = good.copy()
        bad.loc[::10, "score"] = bad.loc[::10, "score"] - 30   # a misread column
        with self.assertRaises(ValueError):
            mh_cap.check_scores_follow_ranks(bad, "bad")

    def test_separate_list_seats_are_not_checked(self):
        import pandas as pd
        rows = pd.DataFrame({"round": "R1", "college_code": "04177",
                             "branch_code": "0417729310",
                             "category_raw": ["GOPENS"] * 100 + ["MI"],
                             "rank": list(range(1, 101)) + [50],
                             "score": [100 - i * 0.01 for i in range(100)] + [7.4]})
        mh_cap.check_scores_follow_ranks(rows, "mi")


class TestCategoryTokens(unittest.TestCase):
    """DEF*/PWD* codes lose their trailing H/O/S when the column is narrow
    (DEFRSEBC, PWDROBC, PWDRSEBC print bare every time); requiring the letter
    discarded every rank under them."""

    def test_bare_def_pwd_codes_are_recognised(self):
        for code in ("DEFRSEBC", "PWDROBC", "PWDRSEBC", "DEFROBC", "PWDRSC"):
            self.assertRegex(code, cap.CATEGORY_TOKEN_RE)

    def test_suffixed_codes_are_recognised(self):
        for code in ("DEFRSEBCS", "PWDROBCS", "DEFOPENS", "PWDSCH", "GOPENS", "LSTH"):
            self.assertRegex(code, cap.CATEGORY_TOKEN_RE)

    def test_non_categories_are_rejected(self):
        for junk in ("2025", "Civil", "Engineering", "", "Status"):
            self.assertNotRegex(junk, cap.CATEGORY_TOKEN_RE)


class TestGenderSemantics(unittest.TestCase):
    """G is General (gender-neutral), NOT Boys — per the legend on every page.
    Female reservation is horizontal: L* seats are on top of the G* pool."""

    def test_g_prefix_is_gender_neutral(self):
        for code in ("GOPENS", "GOPENH", "GOBCS", "GSCS", "GSTS", "GNT1S"):
            self.assertEqual(mh_cap.normalise_category(code)[1], "All", code)

    def test_l_prefix_is_female_reserved(self):
        for code in ("LOPENS", "LOPENH", "LOBCS", "LSCH", "LSTS"):
            self.assertEqual(mh_cap.normalise_category(code)[1], "Girls", code)


class TestHorizontalFlags(unittest.TestCase):
    """PWD and DEF are flags over a base category, recorded in sub_pool."""

    def test_def_and_pwd_decode_the_same_base(self):
        for code in ("DEFROBCS", "PWDROBC", "DEFOBCS"):
            self.assertEqual(mh_cap.normalise_category(code)[0], "OBC-NCL", code)

    def test_flag_is_recorded_in_sub_pool(self):
        for code, flag in (("PWDROBC", "PWDR"), ("PWDOPENS", "PWD"),
                           ("DEFROBCS", "DEFR"), ("DEFOBCS", "DEF")):
            self.assertEqual(mh_cap.normalise_category(code)[2], flag)

    def test_quota_pools_are_flagged(self):
        for code, flag in (("TFWS", "TFWS"), ("ORPHAN", "ORPHAN"), ("MI", "MIN")):
            self.assertEqual(mh_cap.normalise_category(code), ("OTHER", "All", flag))

    def test_base_categories_carry_no_flag(self):
        for code in ("GOPENS", "LOBCH", "EWS", "GSCS"):
            self.assertEqual(mh_cap.normalise_category(code)[2], "")


class TestUniversityNames(unittest.TestCase):
    """pdftotext truncates "Home University : X" at the column width."""

    KBC = "Kavayitri Bahinabai Chaudhari North Maharashtra University, Jalgaon"

    def test_truncations_collapse_onto_the_full_name(self):
        m = mh_cap.canonical_university_names([
            self.KBC, "Kavayitri Bahinabai Chaudhari North Maharashtra",
            "Kavayitri Bahinabai Chaudhari North Maharashtra Un",
        ])
        self.assertEqual(set(m.values()), {self.KBC})

    def test_distinct_universities_are_left_alone(self):
        names = ["Mumbai University", "Shivaji University", "Autonomous Institute"]
        m = mh_cap.canonical_university_names(names)
        self.assertEqual(m, {n: n for n in names})

    def test_blanks_are_ignored(self):
        self.assertEqual(mh_cap.canonical_university_names(["Mumbai University", "", None]),
                         {"Mumbai University": "Mumbai University"})


class TestExamAttribution(unittest.TestCase):
    """Only engineering and pharmacy admit on MHT-CET. B.Arch is NATA / JEE
    Main Paper 2; B.Design has its own CET; MAH-AAC-CET (Fine Art) is neither."""

    def test_arch(self):
        self.assertIn("NATA", arch.CET_NAME)
        self.assertNotIn("AAC", arch.CET_NAME)
        self.assertNotIn("MHT-CET", arch.CET_NAME)

    def test_mhtcet_streams(self):
        for stream in ("engineering", "pharmacy"):
            self.assertEqual(cap.STREAMS[stream]["cet_name"], "MHT-CET")
        self.assertEqual(cap.STREAMS["bdesign"]["cet_name"], "MAH-B.Design CET")


class TestArchAllotmentRows(unittest.TestCase):
    """Round 1 has no carry-forward colour marker (a mandatory marker dropped
    all of R1), and seat types can be two or three letters (AI, SC, EWS)."""

    ROW = ("         1        4        163.00      AR25100001      "
           "CANDIDATE NAME                                     M           OPEN       {m}GOPENH")

    def test_round1_row_without_marker(self):
        m = arch.ALLOT_PATTERN.match(self.ROW.format(m=" "))
        self.assertEqual(m.groups()[1:], ("4", "163.00", "OPEN", "GOPENH"))

    def test_row_with_marker(self):
        self.assertEqual(arch.ALLOT_PATTERN.match(self.ROW.format(m=" ^ ")).group(5), "GOPENH")

    def test_short_seat_type(self):
        row = self.ROW.replace("GOPENH", "AI").format(m=" ^ ")
        self.assertEqual(arch.ALLOT_PATTERN.match(row).group(5), "AI")

    def test_no_candidate_details_are_kept(self):
        text = "\n".join([
            "3019 Sir J. J. College of Architecture, Mumbai",
            "0301903210 - Architecture",
            "Status: Government-Aided",
            "State Level",
            self.ROW.format(m=" "),
        ])
        (row,) = arch.parse_arch_text(text, "R1")
        self.assertEqual((row["merit_no"], row["merit_score"], row["category_raw"]),
                         (4, 163.0, "GOPENH"))
        self.assertFalse({"candidate_name", "application_id", "gender"} & set(row))

    HEAD = ["3245 Placeholder College of Architecture, Mumbai",
            "0324524510 - Architecture",
            "Status: Un-Aided"]

    def parse(self, *lines, round_label="R2"):
        return arch.parse_arch_text("\n".join([*self.HEAD, *lines]), round_label)

    def test_minority_seat_with_hyphen(self):
        """MI-MH / MI-AI seat types: futures-v2's [A-Z0-9] class dropped 767."""
        (row,) = self.parse("Minority Seats Allotted to Non Minority Candidates",
                            self.ROW.replace("GOPENH", "MI-MH").format(m=" & "))
        self.assertEqual((row["category_raw"], row["quota_section"]),
                         ("MI-MH", "Minority → Non-Minority"))

    def test_dollar_hash_and_def_markers(self):
        for marker in (" $ ", " $# ", " $/DEF ", " # "):
            (row,) = self.parse("State Level Seats", self.ROW.format(m=marker))
            self.assertEqual(row["category_raw"], "GOPENH", marker)

    def test_declared_category_with_flags(self):
        row = self.ROW.replace("OPEN ", "OPEN/EWS@").format(m=" ^ ")
        self.assertEqual(arch.ALLOT_PATTERN.match(row).group(5), "GOPENH")

    def test_state_level_and_all_india_headings(self):
        rows = self.parse("State Level Seats", "State Level Seats",
                          self.ROW.replace("GOPENH", "EWS").format(m=" "),
                          "All India Seats",
                          "All India Seats Allotted to All India Candidature Candidates",
                          self.ROW.replace("GOPENH", "AI").format(m=" "))
        self.assertEqual([(r["category_raw"], r["quota_section"]) for r in rows],
                         [("EWS", "State Level"), ("AI", "All India")])

    def test_unknown_heading_fails(self):
        with self.assertRaisesRegex(ValueError, "unknown section heading"):
            self.parse("Some New Kind Of Seats", self.ROW.format(m=" "))

    def test_row_before_any_heading_fails(self):
        with self.assertRaisesRegex(ValueError, "before its section heading"):
            self.parse(self.ROW.format(m=" "))

    def test_wrapped_row_over_two_lines(self):
        """A long name pushes gender, category and seat type down a line or
        two; the name's last word must never be read as the seat type."""
        rows = self.parse(
            "State Level Seats",
            "         9      2449        94.89      AR25100009      "
            "PLACEHOLDER LONGFAMILYNAME GIVEN NAME OTHERNAME",
            "                                                       F       SURNAME",
            "                                                                SC          GOPENO",
            "",
            "        10      2507        93.83      AR25100010      "
            "SHORT NAME                F           OPEN         GOPENO")
        self.assertEqual([(r["merit_no"], r["category_raw"]) for r in rows],
                         [(2449, "GOPENO"), (2507, "GOPENO")])

    def test_name_overprinting_gender(self):
        (row,) = self.parse("State Level Seats",
                            "        63      2593        92.33      AR25100063      "
                            "A VERY LONG PLACEHOLDER CANDIDATE NAMEWORD          OPEN            MI")
        self.assertEqual(row["category_raw"], "MI")

    def test_name_only_line_never_becomes_a_seat(self):
        with self.assertRaisesRegex(ValueError, "did not parse"):
            self.parse("State Level Seats",
                       "        39      3378        84.50      AR25100039      PLACEHOLDER NAME WORDS")

    def test_wrapped_status_is_repaired_per_institute(self):
        import pandas as pd
        df = pd.DataFrame({
            "college_code": ["3245", "3245", "3472", "3472"],
            "status": ["Un-Aided-Autonomous-Linguistic Minority - Malyalam",
                       "Un-Aided-Autonomous-Linguistic Home",
                       "Un-Aided-Autonomous-Linguistic Minority - Hindi",
                       "Un-Aided-Autonomous-Linguistic Home"]})
        out = arch.repair_wrapped_status(df)
        self.assertEqual(out["status"].tolist(), [
            "Un-Aided-Autonomous-Linguistic Minority - Malyalam",
            "Un-Aided-Autonomous-Linguistic Minority - Malyalam",
            "Un-Aided-Autonomous-Linguistic Minority - Hindi",
            "Un-Aided-Autonomous-Linguistic Minority - Hindi"])

    def test_seat_code_vocabulary(self):
        import re
        for ok in ("GOPENH", "LNTBO", "DEFRSEBC", "PWDROBC", "AI", "MI-MH", "TFWS", "ORPHAN", "EWS"):
            self.assertTrue(re.fullmatch(mh_cap.SEAT_CODE_PATTERN, ok), ok)
        for bad in ("BIYA", "GANESH", "SURNAME", "MOHAN"):
            self.assertFalse(re.fullmatch(mh_cap.SEAT_CODE_PATTERN, bad), bad)


# ── All India seats (parse_ai_pdfs.py) ──────────────────────────────────────
def ai_line(sr: str, merit: str, choice: str, typ: str = "AI to AI      AI",
            inst: str = "01101 - Shri Sant Gajanan Maharaj College of Engineering,Shegaon",
            course: str = "Computer Science and") -> str:
    lead = f" {sr:<7}  {merit:<24}" if merit else f" {sr:<7}  {'':<24}"
    return f"{lead}{choice:<14}{inst:<75}{course:<40}{typ}"


EXAM_BELOW = " " * 150 + "{}"


class TestAllIndiaLines(unittest.TestCase):
    """One line per course per round; the Merit Exam cell may wrap below it."""

    def test_line_with_exam_on_the_next_line(self):
        text = "\n".join([ai_line("1", "15312 (86.6844102)", "0110124210"),
                          EXAM_BELOW.format("JEE"), " " * 120 + "Engineering"])
        [row] = ai.parse_ai_text(text, "R1")
        self.assertEqual((row["rank"], row["score"], row["merit_exam"], row["quota"],
                          row["category_raw"], row["college_code"]),
                         (15312, 86.6844102, "JEE", "All India", "AI", "01101"))

    def test_serials_with_thousands_commas(self):
        # 999 of 1,927 CAP I lines were missed by a digits-only serial pattern.
        text = "\n".join([ai_line("1", "100 (99.1)", "0110124210"), EXAM_BELOW.format("JEE")]
                         + [x for n in range(2, 1001)
                            for x in (ai_line(f"{n:,}", f"{100 + n} (90.0)", "0110124210"),
                                      EXAM_BELOW.format("MHT-CET"))])
        self.assertEqual(len(ai.parse_ai_text(text, "R1")), 1000)

    def test_converted_seats_get_their_own_quota_and_keep_the_seat_type(self):
        text = "\n".join([
            ai_line("1", "83256 (30.5397513)", "0100552410", "MH to AI     LSTH"),
            EXAM_BELOW.format("JEE"),
            ai_line("2", "16097 (4.2135646)", "0261482310", "MI to AI      MI"),
            EXAM_BELOW.format("NEET"),
        ])
        a, b = ai.parse_ai_text(text, "R4")
        self.assertEqual((a["quota"], a["category_raw"]), ("Maharashtra State → All India", "LSTH"))
        self.assertEqual((b["quota"], b["category_raw"]), ("Minority → All India", "MI"))

    def test_exam_cell_spellings_are_one_exam(self):
        for cell, exam in [("JEE(Main)-2025", "JEE"), ("NEET-2025", "NEET"),
                           ("MHT-CET-PCB 2025", "MHT-CET"), ("MHT-CET", "MHT-CET")]:
            text = "\n".join([ai_line("1", "500 (90.1)", "0110124210"), EXAM_BELOW.format(cell)])
            self.assertEqual(ai.parse_ai_text(text, "R1")[0]["merit_exam"], exam, cell)

    def test_the_page_legend_is_not_an_exam_cell(self):
        legend = ("   Cut Off Indicates All India Merit No.; Figures in bracket Indicates "
                  "JEE(Main) Score/NEET 2025 Score/MHT-CET Percentile.")
        text = "\n".join([ai_line("1", "500 (90.1)", "0110124210"),
                          EXAM_BELOW.format("JEE"), legend])
        self.assertEqual(ai.parse_ai_text(text, "R1")[0]["merit_exam"], "JEE")

    def test_a_line_with_no_merit_number_is_counted_not_kept(self):
        text = "\n".join([ai_line("1", "140796 (69.8941051)", "0321219110"),
                          EXAM_BELOW.format("MHT-CET"),
                          ai_line("2", "", "0321219110", "MI to AI      MI"),
                          EXAM_BELOW.format("MHT-CET")])
        self.assertEqual(len(ai.parse_ai_text(text, "R2")), 1)

    def test_missing_or_double_exam_cell_fails(self):
        with self.assertRaises(ValueError):
            ai.parse_ai_text(ai_line("1", "500 (90.1)", "0110124210"), "R1")
        text = "\n".join([ai_line("1", "500 (90.1)", "0110124210"),
                          EXAM_BELOW.format("JEE"), EXAM_BELOW.format("NEET")])
        with self.assertRaises(ValueError):
            ai.parse_ai_text(text, "R1")

    def test_an_unmatched_bracket_fails(self):
        text = "\n".join([ai_line("1", "500 (90.1)", "0110124210"), EXAM_BELOW.format("JEE"),
                          "  stray 612 (88.2) line that is not a row"])
        with self.assertRaises(ValueError):
            ai.parse_ai_text(text, "R1")


class TestAllIndiaMeritTiers(unittest.TestCase):
    """JEE/NEET first, then MHT-CET; scores fall with merit inside a tier."""

    TIERS = [{"JEE", "NEET"}, {"MHT-CET"}]

    def frame(self, rows):
        return pd.DataFrame(rows, columns=["round", "rank", "score", "merit_exam"])

    def test_a_clean_list_passes(self):
        df = self.frame([("R1", 100, 99.0, "JEE"), ("R1", 150, 98.9, "NEET"),
                         ("R1", 200, 98.0, "JEE"), ("R1", 300, 91.0, "MHT-CET"),
                         ("R1", 400, 80.0, "MHT-CET")])
        self.assertFalse(ai.check_merit_tiers(df, "t", self.TIERS).any())

    def test_a_misread_score_fails(self):
        df = self.frame([("R1", 100, 99.0, "JEE"), ("R1", 200, 60.0, "JEE"),
                         ("R1", 300, 95.0, "JEE"), ("R1", 400, 91.0, "MHT-CET")])
        with self.assertRaises(ValueError):
            ai.check_merit_tiers(df, "t", self.TIERS)

    def test_tiers_out_of_order_fail(self):
        df = self.frame([("R1", 100, 99.0, "JEE"), ("R1", 300, 91.0, "MHT-CET"),
                         ("R1", 400, 50.0, "JEE")])
        with self.assertRaises(ValueError):
            ai.check_merit_tiers(df, "t", self.TIERS)

    def test_the_off_scale_tail_is_flagged(self):
        df = self.frame([("R4", 300, 5.0, "MHT-CET"), ("R4", 400, 0.36, "MHT-CET"),
                         ("R4", 500, 74.0, "MHT-CET"), ("R4", 600, 60.0, "MHT-CET")])
        self.assertEqual(ai.check_merit_tiers(df, "t", self.TIERS).tolist(),
                         [False, False, True, True])

    def test_phc_seats_decode_as_pwd(self):
        self.assertEqual(mh_cap.normalise_category("PHCOBCH"), ("OBC-NCL", "All", "PWD"))
        self.assertRegex("PHCH", f"^(?:{mh_cap.SEAT_CODE_PATTERN})$")


if __name__ == "__main__":
    unittest.main(verbosity=2)

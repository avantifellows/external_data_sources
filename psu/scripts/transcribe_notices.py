"""Hand transcription of PSU GATE cut-off notices -> psu/transcribed/psu_gate_cutoffs.csv.
Each block = one printed table. Values typed from the pdftotext -layout output and checked
against rendered pages; verify step re-checks every value against the PDF text."""
import csv, sys
OUT = sys.argv[1]
COLS = ["source_file","source_page","company","advt_no","notice_ref","notice_date","recruitment_year",
        "gate_year","post","discipline","gate_paper","round","stage","category_raw","cutoff_value",
        "cutoff_type","cutoff_basis_raw","note"]
rows = []
def block(meta, pairs):
    for cat, val in pairs:
        r = dict(meta); r["category_raw"] = cat; r["cutoff_value"] = val
        if r.get("note_for") and cat in r["note_for"]:
            r["note"] = r["note_for"][cat]
        r.pop("note_for", None)
        rows.append(r)

# ---------------- POWERGRID ----------------
PG = dict(company="POWERGRID", stage="shortlist_interview", cutoff_type="gate_marks")
# GATE 2025, Advt CC/07/2024 (ET-2025)
g25 = dict(PG, advt_no="CC/07/2024", recruitment_year=2025, gate_year=2025, round="",
           cutoff_basis_raw="GATE-2025 Cut-off Marks for calling for DV, GD & Personal Interview")
block(dict(g25, source_file="powergrid_Notice3_CS_GATE2025.pdf", source_page=1, notice_ref="C/HR/Rectt./Notice-3",
           notice_date="2025-10-30", post="Engineer Trainee (Computer Science)", discipline="Computer Science", gate_paper="CS"),
      [("UR","80.26"),("EWS","31.83")])
block(dict(g25, source_file="powergrid_Notice-4_EC_GATE2025.pdf", source_page=1, notice_ref="C/HR/Rectt./Notice-4",
           notice_date="2025-10-31", post="Engineer Trainee (Electronics)", discipline="Electronics", gate_paper="EC"),
      [("UR","62.33"),("OBC (NCL)","51.33"),("EWS","43.67"),("PwBD-I/c","18.67")])
block(dict(g25, source_file="powergrid_Notice-5_EE_GATE2025.pdf", source_page=2, notice_ref="C/HR/Rectt./Notice-5",
           notice_date="2025-11-04", post="Engineer Trainee (Electrical)", discipline="Electrical", gate_paper="EE"),
      [("UR","51"),("OBC (NCL)","45.67"),("SC","37.67"),("ST","35.33"),("EWS","43.67"),
       ("PwBD-I/c","16.67"),("PwBD-HI","36.67"),("PwBD-LD","16.67")])
block(dict(g25, source_file="powergrid_Notice-7_CE_GATE2025.pdf", source_page=2, notice_ref="C/HR/Rectt./Notice-7",
           notice_date="2025-11-18", post="Engineer Trainee (Civil)", discipline="Civil", gate_paper="CE"),
      [("UR","71.07"),("OBC (NCL)","68.24"),("SC","58.00"),("ST","54.93"),("EWS","67.22"),
       ("PwBD-I/c","32.41"),("PwBD-HI","20.68"),("PwBD-ID","62.78")])
# GATE 2024, Advt CC/08/2023 (ET-2024)
g24 = dict(PG, advt_no="CC/08/2023", recruitment_year=2024, gate_year=2024, notice_ref="", notice_date="",
           source_file="powergrid_CutOffMarksEngrTrainee.pdf", source_page=1, round="",
           cutoff_basis_raw="GATE-2024 Cut-off Marks for calling for Interview")
block(dict(g24, post="Engineer Trainee (Electrical)", discipline="Electrical", gate_paper="EE"),
      [("UR","46.33"),("OBC (NCL)","39.67"),("SC","33"),("ST","29.67"),("EWS","34.67"),("PwD-LD#","23.33"),("PwD-HI #","17.67")])
block(dict(g24, post="Engineer Trainee (Civil)", discipline="Civil", gate_paper="CE"),
      [("UR","72.52"),("OBC (NCL)","67.3"),("SC","59.14"),("ST","60.68"),("EWS","67.9"),("PwBD-LD#","30.43"),("PwBD-HI#","20.8")])
block(dict(g24, post="Engineer Trainee (Computer Science)", discipline="Computer Science", gate_paper="CS"),
      [("UR","67.88"),("OBC (NCL)","57.4"),("SC","50.73"),("ST","40.15"),("EWS","57.12"),("PwBD-LD#","27.54"),("PwBD-HI #","33.93")])
block(dict(g24, post="Engineer Trainee (Electronics)", discipline="Electronics", gate_paper="EC"),
      [("UR","52.67"),("OBC (NCL)","47.33"),("SC","40"),("ST","39.33"),("EWS","45.67")])
g24b = dict(g24, source_file="powergrid_Cut_Off_Marks_GATE_2024_2nd_Round.pdf", round="2nd Round",
            cutoff_basis_raw="GATE-2024 - Cut-off Marks for calling for Interview for 2nd Round")
block(dict(g24b, post="Engineer Trainee (Civil)", discipline="Civil", gate_paper="CE"),
      [("UR","65.67"),("OBC (NCL)","64.03"),("SC","52.61"),("ST","52.09"),("EWS","61.75")])
block(dict(g24b, post="Engineer Trainee (Electronics)", discipline="Electronics", gate_paper="EC"),
      [("UR","45"),("OBC (NCL)","39.33"),("EWS","34.33")])
# GATE 2023, Advt CC/11/2023 (second GATE-2023 drive) -- Cut-Off-Marks-Engr-Trainee.pdf linked from that advt's page
g23b = dict(PG, advt_no="CC/11/2023", recruitment_year=2023, gate_year=2023, notice_ref="", notice_date="",
            source_file="powergrid_Cut-Off-Marks-Engr-Trainee.pdf", source_page=1, round="",
            cutoff_basis_raw="Cut off marks (untitled table; linked from the Advt CC/11/2023 page)")
block(dict(g23b, post="Engineer Trainee (Electrical)", discipline="Electrical", gate_paper="EE"),
      [("UR","41.00"),("OBC (NCL)","37.33"),("SC","29.33"),("ST","29.00"),("EWS","36.33"),("PwBD-LD","18.33")])
block(dict(g23b, post="Engineer Trainee (Civil)", discipline="Civil", gate_paper="CE"),
      [("UR","65.72"),("OBC (NCL)","62.74"),("SC","56.06"),("ST","55.06"),("EWS","59.53"),("PwBD-LD","30.01")])
block(dict(g23b, post="Engineer Trainee (Electronics)", discipline="Electronics", gate_paper="EC"),
      [("UR","61.00"),("OBC (NCL)","57.33")])
block(dict(g23b, post="Engineer Trainee (Computer Science)", discipline="Computer Science", gate_paper="CS"),
      [("UR","63.00"),("SC","43.00")])
# GATE 2023, Cutoff_Marks_All_Discipline.pdf: titled "Recruitment of Engineer Trainee through GATE 2023";
# no longer linked from the jobs page; advt not printed (most likely CC/06/2022, the first GATE-2023 drive).
g23a = dict(PG, advt_no="", recruitment_year=2023, gate_year=2023, notice_ref="", notice_date="",
            source_file="powergrid_Cutoff_Marks_All_Discipline.pdf", source_page=1, round="",
            cutoff_basis_raw="Post wise - Cutoff Marks for being called for GD & Interviews",
            note="Advertisement number not printed; the notice is titled 'Recruitment of Engineer Trainee through GATE 2023' (probably Advt CC/06/2022, the first of two GATE-2023 drives; not confirmed).")
block(dict(g23a, post="Engineer Trainee (Electrical)", discipline="Electrical", gate_paper="EE"),
      [("UR","48.33"),("OBC (NCL)","43.00"),("SC","35.00"),("ST","35.67"),("EWS","44.00"),
       ("PwD-I/c","22.33"),("PwD-LD","18.33"),("PwD-HI","20.33"),("PwD-SLD","27.00")])
block(dict(g23a, post="Engineer Trainee (Civil)", discipline="Civil", gate_paper="CE"),
      [("UR","72.00"),("OBC (NCL)","67.00"),("SC","58.33"),("ST","57.67"),("EWS","64.67")])
block(dict(g23a, post="Engineer Trainee (Electronics)", discipline="Electronics", gate_paper="EC"),
      [("UR","66.00"),("OBC (NCL)","61.00"),("SC","51.33"),("ST","43.33"),("EWS","58.33"),("PwD-SLD","23.00")])
block(dict(g23a, post="Engineer Trainee (Computer Science)", discipline="Computer Science", gate_paper="CS"),
      [("UR","67.33"),("OBC (NCL)","58.67"),("SC","52.67"),("ST","47.33"),("EWS","50.67"),("PwD-SLD","22.33")])

# ---------------- NHPC ----------------
NH = dict(company="NHPC", cutoff_type="gate_marks")
sel22 = dict(NH, advt_no="NH/Rectt/02/2022", recruitment_year=2022, gate_year=2022, stage="final_selection",
             cutoff_basis_raw="CUT OFF marks of provisionally selected candidate (Advt. No. NH/Rectt/02/2022) based on GATE-2022 score")
block(dict(sel22, source_file="nhpc_645cb760b597b.pdf", source_page=5, notice_ref="NH/RECTT./02/2023/1816", notice_date="2023-04-03",
           post="Trainee Engineer (Civil)", discipline="Civil", gate_paper="", round=""),
      [("UR","77.15"),("EWS","72.29"),("OBC","72.62"),("SC","62.96"),("ST","65.99"),("PwBD Cat b","36.97"),("PwBD Cat c","54.96")])
block(dict(sel22, source_file="nhpc_6470abac3471c.pdf", source_page=3, notice_ref="NH/RECTT./02/2023/2296", notice_date="2023-05-26",
           post="Trainee Engineer (Mech.)", discipline="Mechanical", gate_paper="", round="2nd Phase"),
      [("UR","63.79"),("EWS","62.74"),("OBC","60.99"),("SC","49.81"),("ST","40.4"),("PwBD Cat b","24.38"),("PwBD Cat c","33.4")])
block(dict(sel22, source_file="nhpc_64aecfc05ed6c.pdf", source_page=2, notice_ref="NH/RECTT./02/2023/2714", notice_date="2023-07-12",
           post="Trainee Engineer (Elect.)", discipline="Electrical", gate_paper="", round="3rd Phase / Second Reserve Panel"),
      [("UR","70.33"),("EWS","69"),("OBC","68.33"),("SC","54.67"),("ST","56")])
block(dict(sel22, source_file="nhpc_6538b7a33e185.pdf", source_page=2, notice_ref="NH/RECTT./02/2023/3332", notice_date="2023-10-25",
           post="Trainee Engineer (Elect.)", discipline="Electrical", gate_paper="", round="5th Phase / Fourth Reserve Panel"),
      [("UR","67"),("EWS","65.67"),("OBC","65"),("SC","52"),("ST","54.67")])
block(dict(NH, advt_no="NH/Rectt/03/2023", recruitment_year=2023, gate_year=2022, stage="final_selection",
           cutoff_basis_raw="CUT OFF marks of provisionally selected candidate (Advt. No. NH/Rectt/03/2023 based on GATE-2022 score",
           source_file="nhpc_666b09453061e.pdf", source_page=2, notice_ref="NH/RECTT./2024/4325", notice_date="2024-06-13",
           post="Trainee Engineer (Mech)", discipline="Mechanical", gate_paper="", round="First Phase",
           note="Special Recruitment Drive (reserved-category backlog vacancies): only OBC/SC/ST/PwBD seats."),
      [("OBC","55.40"),("SC","42.83"),("ST","37.20"),("PwBD Cat c","23.27")])
sl23 = dict(NH, advt_no="NH/Rectt/04/2023-24", recruitment_year=2023, gate_year=2023, stage="shortlist_interview", round="Additional list",
            cutoff_basis_raw="CUT OFF marks of provisionally shortlisted candidates for further selection process (Advt. No. NH/Rectt/04/2023-24 based on GATE-2023 score",
            note="Additional shortlist (in continuation of the 24.12.2024 notice, which is not archived); shortlisting on normalised GATE-2023 marks.")
block(dict(sl23, source_file="nhpc_678f7fd7675a3.pdf", source_page=2, notice_ref="NH/HR/Rectt./2025/4913", notice_date="2025-01-21",
           post="Trainee Engineer (E&C)", discipline="Electronics & Communication", gate_paper=""),
      [("UR","55.67"),("OBC (NCL)","49"),("SC","42.33")])
block(dict(sl23, source_file="nhpc_678f7fc0604f3.pdf", source_page=2, notice_ref="NH/HR/Rectt./2025/4912", notice_date="2025-01-21",
           post="TE/TO (IT)", discipline="Information Technology", gate_paper=""),
      [("UR","52.33"),("EWS","42.00"),("OBC (NCL)","38.33"),("SC","38.33"),("ST","34.33")])
block(dict(NH, advt_no="NH/Rectt/02/2026(SRD)", recruitment_year=2026, gate_year=None, stage="final_selection",
           cutoff_type="composite_marks",
           cutoff_basis_raw="CUT OFF marks of provisionally selected candidate (Advt. No. NH/Rectt/02/2026) based on GATE-2024/GATE-2025 score/GD/PI)",
           source_file="nhpc_details_1786682250_2130.pdf", source_page=1, notice_ref="NH/HR/Talent Acquisition/2026/507", notice_date="2026-08-13",
           post="Trainee Engineer (Civil)", discipline="Civil", gate_paper="", round="",
           note="Composite of GATE-2024/2025 best score (75%) and GD + PI (25%), not GATE marks alone. Special Recruitment Drive: SC/ST/PwBD seats only."),
      [("SC","54.74"),("ST","60.98"),("PwBD Cat b","32.48"),("PwBD Cat c","37.93")])

# ---------------- ONGC (GATE score out of 1000) ----------------
def ongc(meta, post, discipline, pairs, page):
    block(dict(meta, post=post, discipline=discipline, source_page=page), pairs)
o21 = dict(company="ONGC", advt_no="3/2021(R&P)", recruitment_year=2021, gate_year=2021, stage="shortlist_interview",
           cutoff_type="gate_score", source_file="ongc_1628_postwise_gt2021.pdf", notice_ref="", notice_date="", gate_paper="", round="",
           cutoff_basis_raw="Post wise Category wise minimum cut - off marks for recruitment of GTs ... based on GATE - 2021 score ... for shortlisting")
ongc(o21,"Geologist","",[("PwBD - Category C","135"),("UR","751"),("OBC","598"),("SC","557"),("EWS","675")],1)
ongc(o21,"Chemist","",[("PwBD - Category B","219"),("UR","856"),("SC","703"),("ST","277"),("EWS","801")],1)
ongc(o21,"AEE (Reservoir)","Reservoir",[("PwBD - Category A","192"),("UR","942"),("SC","789"),("ST","552"),("EWS","891")],1)
ongc(o21,"Geophysicist (Wells)","",[("UR","687"),("OBC","563"),("EWS","582")],1)
ongc(dict(o21, note_for={"ST":"Negative GATE score as printed (-51)."}),"Geophysicist (Surface)","",
     [("UR","620"),("OBC","460"),("SC","280"),("ST","-51"),("EWS","439")],1)
ongc(o21,"AEE (Reservoir) - Petroleum","Petroleum",[("UR","901")],1)
ongc(o21,"AEE (Production) - Mechanical","Mechanical",[("PwBD - Category C","327"),("UR","911"),("OBC","869"),("SC","806"),("ST","751"),("EWS","873")],1)
ongc(o21,"AEE (Production) - Petroleum","Petroleum",[("UR","827"),("OBC","743"),("SC","533"),("ST","238"),("EWS","775")],1)
ongc(o21,"AEE (Production) - Chemical","Chemical",[("UR","832"),("OBC","792"),("SC","617"),("ST","442"),("EWS","767")],1)
ongc(o21,"Transport Officer","",[("PwBD - Category B","303"),("UR","891"),("ST","724")],1)
ongc(o21,"MM Officer","",[("PwBD - Category A","423"),("PwBD - Category D/E","587"),("UR","926"),("OBC","909"),("SC","838"),("ST","789"),("EWS","899")],1)
ongc(o21,"AEE (Civil)","Civil",[("PwBD - Category B","339"),("UR","878"),("OBC","857"),("SC","740"),("ST","767"),("EWS","838")],1)
ongc(o21,"AEE (Electronics)","Electronics",[("PwBD - Category B","283"),("UR","898"),("OBC","822"),("SC","617"),("EWS","836")],2)
ongc(o21,"AEE (Cementing) - Mechanical","Mechanical",[("PwBD - Category C","327"),("UR","842"),("OBC","809"),("SC","659")],2)
ongc(o21,"AEE (Drilling) - Mechanical","Mechanical",[("PwBD - Category C","327"),("UR","857"),("OBC","844"),("SC","727"),("ST","648"),("EWS","830")],2)
ongc(o21,"AEE (Mechanical)","Mechanical",[("PwBD - Category B","244"),("PwBD - Category C","556"),("PwBD - Category D/E","587"),("UR","880"),("OBC","846"),("SC","734"),("ST","748"),("EWS","865")],2)
ongc(o21,"AEE (Instrumentation)","Instrumentation",[("UR","694"),("OBC","535"),("SC","431"),("ST","192"),("EWS","612")],2)
ongc(o21,"AEE (Electrical)","Electrical",[("PwBD - Category B","294"),("PwBD - Category C","532"),("UR","846"),("OBC","785"),("SC","691"),("ST","638"),("EWS","774")],2)
ongc(o21,"AEE (Cementing) - Petroleum","Petroleum",[("UR","901")],2)
ongc(o21,"AEE (Environment)","Environment",[("UR","656"),("SC","402")],2)

o19 = dict(company="ONGC", advt_no="", recruitment_year=2019, gate_year=2019, stage="shortlist_interview",
           cutoff_type="gate_score", source_file="ongc_2877_79_CUTOFF_TO_BE_LOADED.pdf", notice_ref="", notice_date="", gate_paper="", round="",
           cutoff_basis_raw="Post wise Category wise minimum cut - off marks based on GATE - 2019 score for shortlisting")
ongc(o19,"Geologist","",[("PWD (OH)","261"),("UR","557"),("OBC","433"),("SC","342"),("ST","342"),("EWS","396")],1)
ongc(o19,"AEE (Mechanical)","Mechanical",[("PWD(OH)","228"),("PWD(HH)","260"),("UR","856"),("OBC","812"),("SC","695"),("ST","677"),("EWS","818")],1)
ongc(o19,"AEE (Electronics)","Electronics",[("PWD (OH)","323"),("PWD (HH)","257"),("UR","868"),("OBC","814"),("SC","692"),("ST","618"),("EWS","803")],1)
ongc(o19,"AEE (Reservoir)","Reservoir",[("UR","847"),("OBC","772"),("SC","703"),("EWS","806")],1)
ongc(o19,"Geophysicist (Wells)","",[("UR","697"),("OBC","548"),("SC","473"),("ST","416"),("EWS","628")],1)
ongc(o19,"Geophysicist (Surface)","",[("UR","621"),("OBC","401"),("SC","306"),("ST","283"),("EWS","455")],1)
ongc(o19,"AEE (Production) - Mechanical","Mechanical",[("UR","867"),("OBC","818"),("SC","706"),("ST","659"),("EWS","818")],1)
ongc(o19,"AEE (Production) - Petroleum","Petroleum",[("UR","703"),("OBC","481"),("SC","369"),("ST","76"),("EWS","492")],1)
ongc(o19,"AEE (Production) - Chemical","Chemical",[("UR","689"),("OBC","604"),("SC","492"),("ST","411"),("EWS","420")],1)
ongc(o19,"AEE (Drilling) - Mechanical","Mechanical",[("UR","845"),("OBC","786"),("SC","691"),("ST","659"),("EWS","797")],1)
ongc(o19,"AEE (Drilling) - Petroleum","Petroleum",[("UR","803"),("OBC","721"),("SC","574"),("ST","311"),("EWS","744")],1)
ongc(o19,"AEE (Cementing) - Mechanical","Mechanical",[("UR","895"),("OBC","850"),("SC","761"),("EWS","848")],1)
ongc(o19,"AEE (Cementing) - Petroleum","Petroleum",[("UR","873")],2)
ongc(o19,"Chemist","",[("PWD (OH)","192"),("UR","690"),("OBC","493"),("SC","478"),("ST","301"),("EWS","360")],2)
ongc(o19,"AEE (Instrumentation)","Instrumentation",[("PWD (OH)","264"),("PWD (HH)","264"),("UR","730"),("OBC","664"),("SC","514"),("ST","447"),("EWS","701")],2)
ongc(o19,"MM Officer","",[("PWD(VH)","129"),("PWD(OH)","548"),("PWD(HH) - Other identified category","559"),("UR","923"),("OBC","892"),("SC","813"),("ST","808"),("EWS","889")],2)
ongc(o19,"Transport Officer","",[("PWD (HH)","260"),("PWD (OH)","417"),("UR","899"),("OBC","874"),("SC","705"),("ST","713"),("EWS","856")],2)
ongc(o19,"AEE (Electrical)","Electrical",[("PWD (OH)","213"),("PWD (HH)","213"),("UR","841"),("OBC","778"),("SC","693"),("ST","704"),("EWS","781")],2)
ongc(o19,"Programming Officer","",[("PWD (VH)","370"),("PWD[Other Iden. Cat. (OH)]","430"),("UR","840"),("OBC","766"),("SC","714")],2)
ongc(o19,"AEE (Civil)","Civil",[("PWD (OH)","459"),("PWD (HH)","270"),("UR","915"),("OBC","841"),("SC","774"),("ST","808"),("EWS","871")],2)
ongc(o19,"AEE (Industrial Engineering)","Industrial Engineering",[("UR","795"),("OBC","608"),("SC","417"),("EWS","669")],2)

# ---------------- BHEL 2016 ----------------
B = dict(company="BHEL", advt_no="", recruitment_year=2016, gate_year=2016, source_file="bhel_ET_2016_CUT-OFF.pdf",
         source_page=1, notice_ref="", notice_date="", gate_paper="", round="")
for post, disc, sl, fin in [
    ("Engineer Trainee (Mechanical)","Mechanical",["79.31","75.18","61.33","53.84"],["77.89","75.455","63.373","57.463"]),
    ("Engineer Trainee (Electrical)","Electrical",["69.98","66.04","53.99","50.59"],["70.618","65.233","59.383","48.438"]),
    ("Engineer Trainee (Electronics)","Electronics",["68.68","65.32","56.46","49.13"],["65.718","67.45","49.935","46.093"]),
    ("Engineer Trainee (Metallurgy)","Metallurgy",["65","57.67","56.67","48.67"],["68.253","63.253","61.5","49.748"])]:
    block(dict(B, post=post, discipline=disc, stage="shortlist_interview", cutoff_type="gate_marks",
               cutoff_basis_raw="Cut-Off GATE Scores (out of 100) - Shortlisted for Interviews",
               note="PwD: 20% relaxation over these cut-offs (no separate values printed)."),
          list(zip(["UR","OBC","SC","ST"], sl)))
    block(dict(B, post=post, discipline=disc, stage="final_selection", cutoff_type="composite_marks",
               cutoff_basis_raw="Cut-Off Marks (out of 100) for Final Selection",
               note="Final-selection marks out of 100 (GATE plus interview, weights not printed on this notice); not GATE marks alone."),
          list(zip(["UR","OBC","SC","ST"], fin)))

with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader()
    for r in rows:
        w.writerow({c: ("" if r.get(c) is None else r.get(c, "")) for c in COLS})
print(len(rows), "rows")

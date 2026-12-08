"""Download the CET Cell's 2025-26 CAP PDFs into raw/pdfs/<stream>/.

    python scripts/fetch.py               # all four streams
    python scripts/fetch.py engineering   # one stream

The same 256 files are mirrored at gs://avantifellows-external-data/mhtcet/raw/pdfs/,
which is the quicker way to get them once the 2025-26 portals go offline:

    gsutil -m cp -r gs://avantifellows-external-data/mhtcet/raw/pdfs raw/

Two kinds of portal:

  engineering  fe2025.mahacet.org          ASP.NET pages; each document is
  pharmacy     ph2025.mahacet.org          ViewPublicDocument.aspx?MenuId=<id>
  bdesign      bdesigncap2025.mahacet.org  with the PDF base64-encoded inside
                                           the HTML. MenuIds are per portal,
                                           read off each portal's menu.
  architecture arch2025.mahacet.org.in     a single-page app; the PDFs sit at
                                           /downloaddoc/cap<round>/<institute>_final.pdf

For the next cycle, every host name and MenuId below changes: read them off
the new portals' menus, and bump the year in the file names.

Idempotent: re-running overwrites the files.
"""
from __future__ import annotations

import argparse
import base64
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import RAW_PDF_DIR

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:128.0) Gecko/20100101 Firefox/128.0"

PORTALS = {
    "engineering": "fe2025.mahacet.org",
    "pharmacy": "ph2025.mahacet.org",
    "bdesign": "bdesigncap2025.mahacet.org",
}

# (file name, MenuId). "mh"/"state_quota" = Maharashtra & minority seats
# (what parse_cap_pdfs.py reads); "ai"/"all_india" = All India seats and the
# seat matrices are mirrored for reference only.
DOCUMENTS = {
    "engineering": [
        ("MH_CAP1_state_quota_2025.pdf", 2449), ("MH_CAP1_all_india_2025.pdf", 2450),
        ("MH_seat_matrix_2025.pdf", 2441),
        ("MH_CAP2_state_quota_2025.pdf", 3475), ("MH_CAP2_all_india_2025.pdf", 3476),
        ("MH_CAP3_state_quota_2025.pdf", 3483), ("MH_CAP3_all_india_2025.pdf", 3484),
        ("MH_CAP4_state_quota_2025.pdf", 9822), ("MH_CAP4_all_india_2025.pdf", 9823),
    ],
    "pharmacy": [
        ("MH_pharm_CAP1_mh_2025.pdf", 1272), ("MH_pharm_CAP1_ai_2025.pdf", 1273),
        ("MH_pharm_seat_matrix_2025.pdf", 1368),
        ("MH_pharm_CAP2_mh_2025.pdf", 1281), ("MH_pharm_CAP2_ai_2025.pdf", 1282),
        ("MH_pharm_CAP3_mh_2025.pdf", 1288), ("MH_pharm_CAP3_ai_2025.pdf", 1289),
        ("MH_pharm_CAP4_mh_2025.pdf", 1747), ("MH_pharm_CAP4_ai_2025.pdf", 1748),
    ],
    "bdesign": [
        # No CAP-I cutoff link was on this portal's menu for 2025.
        ("MH_bdesign_seat_matrix_2025.pdf", 1343),
        ("MH_bdesign_CAP2_mh_2025.pdf", 3475), ("MH_bdesign_CAP2_ai_2025.pdf", 3476),
        ("MH_bdesign_CAP3_mh_2025.pdf", 3483),
        ("MH_bdesign_CAP4_mh_2025.pdf", 8767),
    ],
}

ARCH_HOST = "arch2025.mahacet.org.in"
ARCH_INSTITUTES = [
    "1116", "1289", "1298", "2113", "2599", "3018", "3019", "3244", "3245",
    "3246", "3247", "3248", "3249", "3251", "3427", "3450", "3451", "3468",
    "3472", "3478", "3483", "3484", "3488", "3495", "3496", "3516", "3727",
    "4214", "4216", "4218", "4635", "5158", "5445", "5457", "5673", "6009",
    "6245", "6261", "6263", "6264", "6532", "6533", "6534", "6535", "6536",
    "6538", "6742", "6818", "6837", "6840", "6880", "6883", "6885", "6895",
    "6896", "6897", "6919", "6920", "6959",
]


def _get(url: str, timeout: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_wrapped_pdf(portal: str, menu_id: int) -> bytes:
    """The PDF behind one ASP.NET document page (base64 inside the HTML)."""
    html = _get(f"https://{portal}/ViewPublicDocument.aspx?MenuId={menu_id}", 120).decode(
        "utf-8", errors="ignore")
    # "JVBERi" is base64 for "%PDF" — avoids picking up an unrelated blob.
    m = re.search(r"['\"](JVBERi[A-Za-z0-9+/=]{500,})['\"]", html)
    if m is None:
        raise RuntimeError(f"no embedded PDF at {portal} MenuId={menu_id} (page format changed?)")
    data = base64.b64decode(m.group(1))
    if data[:4] != b"%PDF":
        raise RuntimeError(f"{portal} MenuId={menu_id} decoded to something that is not a PDF")
    return data


def fetch_stream(stream: str) -> list[str]:
    out_dir = RAW_PDF_DIR / stream
    out_dir.mkdir(parents=True, exist_ok=True)
    failures = []
    for name, menu_id in DOCUMENTS[stream]:
        try:
            data = fetch_wrapped_pdf(PORTALS[stream], menu_id)
            (out_dir / name).write_bytes(data)
            print(f"  ✓ {stream}/{name}  {len(data) / 1024:,.0f} KB")
        except Exception as e:  # report every failure, then fail the run
            failures.append(f"{stream}/{name}: {e}")
            print(f"  ✗ {stream}/{name}: {e}")
    return failures


def fetch_architecture() -> list[str]:
    out_dir = RAW_PDF_DIR / "architecture"
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(task):
        rnd, code = task
        name = f"MH_arch_CAP{rnd}_{code}.pdf"
        try:
            data = _get(f"https://{ARCH_HOST}/downloaddoc/cap{rnd}/{code}_final.pdf", 30)
        except Exception as e:
            return name, f"failed: {e}"
        if data[:4] != b"%PDF":
            # An institute with no allotments in a round has no PDF.
            return name, "no PDF"
        (out_dir / name).write_bytes(data)
        return name, "ok"

    tasks = [(r, c) for r in (1, 2, 3, 4) for c in ARCH_INSTITUTES]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(one, tasks))
    ok = sum(1 for _, s in results if s == "ok")
    absent = [n for n, s in results if s == "no PDF"]
    failures = [f"architecture/{n}: {s}" for n, s in results if s.startswith("failed")]
    print(f"  architecture: {ok} PDFs, {len(absent)} institute-rounds with none, "
          f"{len(failures)} failures")
    return failures


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stream", nargs="?", choices=[*DOCUMENTS, "architecture"],
                    help="default: all four")
    args = ap.parse_args()
    streams = [args.stream] if args.stream else [*DOCUMENTS, "architecture"]
    failures = []
    for stream in streams:
        failures += fetch_architecture() if stream == "architecture" else fetch_stream(stream)
    if failures:
        raise SystemExit(f"{len(failures)} download(s) failed")


if __name__ == "__main__":
    main()

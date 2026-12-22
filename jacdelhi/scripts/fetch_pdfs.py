#!/usr/bin/env python3
"""
Download the round-wise OR-CR PDFs listed in sources.PDFS from the JAC Delhi
site into raw/pdf/. Skips files already present. The PDFs are untrusted input;
parse them with `python -I`.

Usage:
  python3 -I scripts/fetch_pdfs.py            # fetch missing PDFs
  python3 -I scripts/fetch_pdfs.py --force    # re-download all
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import PDFS, RAW_PDF

UA = "Mozilla/5.0 (compatible; data-pipeline)"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="Re-download files already present")
    args = ap.parse_args()
    RAW_PDF.mkdir(parents=True, exist_ok=True)
    for p in PDFS:
        if p.local_path.exists() and not args.force:
            continue
        req = urllib.request.Request(p.url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        if not body.startswith(b"%PDF"):
            raise SystemExit(f"not a PDF: {p.url}")
        p.local_path.write_bytes(body)
        print(f"  {p.name}  ({len(body) / 1e3:.0f} KB)")
        time.sleep(0.5)
    print(f"✓ {len(PDFS)} PDFs in {RAW_PDF}")


if __name__ == "__main__":
    main()

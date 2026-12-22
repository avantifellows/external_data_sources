#!/usr/bin/env python3
"""
Download every DTE MP B.Tech opening/closing-rank PDF in sources.RAW_FILES
to raw/BE_<code>_<year>.pdf. Polite: one request every 2 s, with backoff.
Refuses anything that isn't a PDF.

The portal's viewer page writes the PDF and then its own ASP.NET HTML
(a fresh __VIEWSTATE each time) into the same response; that tail is cut at
the PDF's last %%EOF, so the saved file is the PDF exactly as published.

Usage:
  python3 scripts/fetch_pdfs.py            # fetch missing
  python3 scripts/fetch_pdfs.py --force
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import RAW, RAW_FILES

UA = "Mozilla/5.0 (compatible; AvantiFellows-open-data; +https://avantifellows.org)"


def fetch(url: str) -> bytes:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
            if not body.startswith(b"%PDF"):
                raise RuntimeError(f"not a PDF ({body[:40]!r})")
            end = body.rfind(b"%%EOF")
            if end < 0:
                raise RuntimeError("no %%EOF: truncated PDF")
            end += len(b"%%EOF")
            tail = body[end:].strip()
            if tail and b"<html" not in tail[:2000].lower() and b"<!doctype" not in tail[:2000].lower():
                raise RuntimeError(f"unexpected bytes after %%EOF ({tail[:40]!r})")
            return body[:end] + b"\n"
        except Exception as e:
            wait = 10 * 2 ** attempt
            print(f"  {e!s:.80} — retry in {wait}s", flush=True)
            time.sleep(wait)
    raise SystemExit(f"{url}: failed after retries")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for rf in RAW_FILES:
        if rf.local_path.exists() and not args.force:
            continue
        body = fetch(rf.url)
        rf.local_path.write_bytes(body)
        print(f"  {rf.name}: {len(body)/1e3:.0f} kB", flush=True)
        time.sleep(2)
    print("✓ done.")


if __name__ == "__main__":
    main()

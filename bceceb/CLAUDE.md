# CLAUDE.md — bceceb

Orientation for the BCECEB (Bihar) cutoffs pipeline. Read `../CLAUDE.md`
first, then `README.md` here (rank scales, categories, domicile).

## Layout

```
bceceb/
├── scripts/
│   ├── sources.py        # every PDF (year, counselling, round), prospectuses, GCS/BQ config
│   ├── fetch_pdfs.py     # sources -> raw/pdf/, raw/docs/ (1 req/s, refuses non-PDF)
│   ├── parse_pdf.py      # one OR-CR PDF -> rows of cell text, with page-level checks
│   ├── build_clean.py    # label + check -> clean/bceceb_fact_cutoffs.parquet
│   ├── upload_to_gcs.py  # raw PDFs + parquet -> gs://…/bceceb/{raw,clean}/
│   └── load_bq.py        # GCS clean/ -> BigQuery (WRITE_TRUNCATE)
├── codemaps/institutes.csv  # institute as printed -> display name, district, AISHE code
├── schemas/bceceb_fact_cutoffs.yaml
├── raw/     (gitignored; GCS is canonical)
└── clean/   (gitignored)
```

## Gotchas

- **Don't use `extract_tables()` text.** Long course names overflow their
  cell and are drawn across the seat-type / category / rank cells (UGEAC
  2026 R2, 2024 R1); pdfplumber's cell text then interleaves letters.
  `parse_pdf.py` fills cells from content-stream text runs instead and
  fails if any run lands outside a cell.
- Two rank scales in every file: UR columns (common merit list) vs CAT
  columns (category list) — `rank_list`. Plus the merit list itself —
  `rank_basis`. Never convert or compare across either.
- A new institute spelling, Joint course, category or a changed count of
  the known print quirks (COMMON_ON_CATEGORY_ROWS, KNOWN_DUPLICATES) stops
  the build: add it to the codemap / dict after looking at the PDF.
- Revised files replace originals (`loaded=False` on the original).
- Parsing is slow (~5 min for ~700 pages): pdfplumber's table finder.

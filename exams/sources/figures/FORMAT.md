# Transcription format — one CSV per exam: `<exam>.csv`

Every row is ONE number printed in an official release, copied exactly.

columns: release_id,session,paper,stage,gender,category,mode,n,pct,page,table_label,note

- release_id  `<exam>_<year>` (e.g. jee_advanced_2014); must exist in ../releases.csv
- session     `All` unless the release splits by session (January / April / Session 1 ...)
- paper       `All` unless split (e.g. `Paper 1 (B.E./B.Tech)`, `Paper 2 (B.Arch)`, `PCM`, `PCB`)
- stage       registered | appeared | qualified   (meaning of "qualified" goes in note, e.g. "eligible for JEE Advanced", "in rank list")
- gender      Female | Male | Third gender | All   (All = the release's printed total)
- category    All | GEN | GEN-EWS | OBC-NCL | SC | ST | PwD | <as printed>   (All = across categories)
- mode        All | Offline | Online | <as printed>
- n           integer as printed (no commas); blank if the release prints only a percentage
- pct         percentage as printed, blank otherwise
- page        1-based PDF page the number is printed on (the checker greps that page's text)
- table_label short label of the table/sentence it came from
- note        anything odd

Rules: transcribe TOTAL rows too (gender=All and/or category=All) whenever printed — the checker
asserts components sum to them. Never compute a number; never take one from anywhere but the PDF.
If a printed table does not sum, transcribe as printed and say so in note.

Optional columns (blank when not needed):
- exam_year   when a release prints another year's figures (NEET's two-year tables); defaults to the release's year
- pct_basis   required on a pct row: share_of_stage_total | share_of_stage_total_lower_bound | rate_of_appeared_same_gender
- superseded  1 on the weaker of two different values one release prints for the same fact
- merit_list  blank = the exam overall; else the merit list, relaxation tier or rank band a qualified count is of
              ('CRL rank list', 'Category rank list', 'PwD rank list', 'Preparatory rank list', 'No relaxation',
              '10% relaxation', 'Non-preparatory total', 'Relaxation table total', or a band like 'CRL 1-1000')
- sum_exempt  1 on a cell of a printed table that does not add up (explain the arithmetic in note)

Also record, in ../coverage.csv, for every release x exam year x stage whether gender is printed
(by_gender | pct_only | total_only | not_published | not_applicable). build_clean.py checks it.

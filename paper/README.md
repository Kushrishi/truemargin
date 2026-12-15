# Preprint draft

**Draft. Not submitted or posted anywhere.** It goes out only with the author's approval.

`truemargin_preprint.tex` covers the three open lung-CT landmark studies (baseline, elastix, learned methods). Every result number comes from a macro in `numbers.tex`. `numbers.py` writes those macros from the result files, and `tests/test_paper_numbers.py` fails if they are stale. Design constants, dataset sizes and runtimes are typed by hand.

Build (needs TeX Live with `mathptmx`, `courier`, `natbib` and `booktabs`):

```bash
python paper/numbers.py --check
cd paper && pdflatex truemargin_preprint && bibtex truemargin_preprint \
  && pdflatex truemargin_preprint && pdflatex truemargin_preprint
```

Before posting:

- [x] Affiliation (independent) and funding (none) filled in.
- [ ] The AI-use statement is settled. arXiv asks authors to report significant use of generative AI, and Springer (MIUA's publisher) requires it to be declared in the manuscript.
- [x] Every `refs.bib` entry checked against Crossref or the Zenodo record (2026-12-15).
- [ ] Works read only at abstract level (see each entry's `annote`) read in full before submission.
- [ ] Two separate Claude sessions have read the draft against the result files. These were in-project readings, not outside review, and all must-fix findings have been addressed. Any later change gets one more such reading.

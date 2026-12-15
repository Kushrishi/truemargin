# MIUA 2027 draft

**Draft. Not submitted, and not to be posted on arXiv.** The target is MIUA 2027: full papers are due 24 March 2027, in the LNCS format, 8 to 15 pages, with double-blind review. The text is anonymised.

- Result numbers come from `../numbers.tex`, which `../numbers.py` generates from the result files. `tests/test_paper_numbers.py` fails if the numbers are stale.
- The abdomen and liver study (`docs/abdomen_liver_elastix_result.md`, run 49440826587 attempt 1) fills what were red slots, through the `Abd*`/`Liv*` macros in `numbers.py`. If the same-settings rerun of the six stopped cases completes, regenerate `numbers.tex` from its records.
- The AI-use statement is still to be decided before submission (the orange TODO). Springer, the publisher of the proceedings, requires authors to declare generative-AI use.
- Bibliographic details in `../refs.bib` were checked against Crossref or Zenodo on 2026-12-15. Several works were read only at abstract level (each entry's `annote` says so); read them in full before submission.
- Check the page count after each rebuild (it was 7 pages before the abdomen and liver results).

Build:

```bash
python paper/numbers.py --check
cd paper/miua2027 && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

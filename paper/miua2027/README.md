# MIUA 2027 draft

**Draft. Not submitted, and not to be posted on arXiv.** The target is MIUA 2027: full papers are due 24 March 2027, in the LNCS format, 8 to 15 pages, with double-blind review. The text is anonymised.

- Result numbers come from `../numbers.tex`, which `../numbers.py` generates from the result files. `tests/test_paper_numbers.py` fails if the numbers are stale.
- The abdomen and liver study (`docs/abdomen_liver_elastix_result.md`, run 49440826587 attempt 1) fills what were red slots, through the `Abd*`/`Liv*` macros in `numbers.py`. If the same-settings rerun of the six stopped cases completes, regenerate `numbers.tex` from its records.
- The AI-use statement is still to be decided before submission (the orange TODO). Springer, the publisher of the proceedings, requires authors to declare generative-AI use.
- Bibliographic details in `../refs.bib` were checked against Crossref or Zenodo on 2026-12-15. Several works were read only at abstract level (each entry's `annote` says so); read them in full before submission.
- Red `[SLOT: ...]` marks wait on the Lung250M-4B fresh test and on the size-matched equivariance result; fill them only from result files through `numbers.py` macros.
- Fig. 2 (`docs/figures/miua_case_panels.pdf`) is drawn by `make_figures.py` from the result summaries. It stops if a median it computes differs from the one the summary reports, and it prints the post hoc counts quoted in the Discussion.
- ICE is the round trip of the ensemble-mean forward and reverse fields, so it costs as many registrations as the ensemble. A single forward-reverse pair has not been tested; don't call the round trip cheaper until it has.
- Check the page count after each rebuild (13 pages with slots on 18 Dec; MIUA allows 8 to 15).

Build:

```bash
python paper/numbers.py --check
python paper/miua2027/make_figures.py
cd paper/miua2027 && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

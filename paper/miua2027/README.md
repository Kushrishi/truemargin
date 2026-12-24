# MIUA 2027 draft

**Draft. Not submitted, and not to be posted on arXiv.** The target is MIUA 2027: full papers are due 24 March 2027, in the LNCS format, 8 to 15 pages, with double-blind review. The text is anonymised.

- Result numbers come from `../numbers.tex`, which `../numbers.py` generates from the result files. `tests/test_paper_numbers.py` fails if the numbers are stale.
- The abdomen and liver study (`docs/abdomen_liver_elastix_result.md`, run 49440826587 attempt 1) fills what were red slots, through the `Abd*`/`Liv*` macros in `numbers.py`. If the same-settings rerun of the six stopped cases completes, regenerate `numbers.tex` from its records.
- AI-use statement approved by Kush (19 Dec) and in the text word for word; do not reword it. Springer requires declaring generative-AI use.
- Bibliographic details in `../refs.bib` were checked against Crossref or Zenodo on 2026-12-15. Several works were read only at abstract level (each entry's `annote` says so); read them in full before submission.
- All slots are filled. The Lung250M-4B fresh test (results/breathhold/lung250.json, run from 31b5799) failed H1 and H2; its numbers are the `Lt*` macros.
- Fig. 1 (`docs/figures/miua_case_panels.pdf`) is drawn by `make_figures.py` from the result summaries. It stops if a median it computes differs from the one the summary reports, and it prints the post hoc counts quoted in the Discussion.
- ICE is the round trip of the ensemble-mean forward and reverse fields, so it costs as many registrations as the ensemble. The single-pair test (`docs/round_trip_pair_protocol.md`) found one forward-reverse pair non-inferior to nine-member disagreement on Lung-DIR-QA, but it ranks the error of a different, slightly worse alignment: never call it a cheaper error bar for the ensemble.
- `sensitivity.py` (added after an outside review, 18 Dec) writes `results/paper_sensitivity/summary.json`: an exact sign test for every per-case comparison in Table 1 and a post hoc review-budget reading of the single-pair margin. Both are secondary; no frozen verdict changes. The Lung250M-4B review budget is frozen separately in `docs/breathhold_elastix_protocol.md` (commit c9765ea on PR 186, before any test error existed).
- The paper is organised around three questions (Q1 ranking, Q2 against the round trip and cost, Q3 error bars on new data); keep new results inside one of them.
- Code for reviewers (Kush chose this on 20 Dec): an anonymised zip uploaded to CMT as supplementary material, built by `python scripts/make_review_bundle.py --ref <submitted commit> --out truemargin_review.zip`. The script removes names and links, and it fails if any identifier is left in any file. It writes no commit hash or dates: several protocols were frozen on branches and reached main later in a squash merge. The final version links the freezing commits. The package name `truemargin` is kept, because renaming it would change hash-pinned files. Build the bundle about a week before 24 March.
- Check the page count and float placement after each rebuild. On 22 Dec it was 15 pages, with the main text ending on page 13 and the references after it. Until then, Tables 1 and 2 had been pushed past the references; Table 1 now uses `[!t]` so that it stays in place. MIUA allows 8 to 15 pages, so any addition must replace text. On 24 Dec the held-out liver test went in; to stay at 15 pages, the exploratory scaled-error-bar table was folded into the text and a post hoc review-budget sentence for the single pair was dropped (its numbers stay in the result records). The journal version can restore both.
- BraTS-Reg (#193) appears only as the equal-cost comparison against Tian et al. (Table 1 and the Q1 paragraph). Its secondary result (adding the round trip to Tian's shifts) is not in the paper: the AFIDs follow-up (#197) did not settle it, because its registration check failed, so it stays a lead, not a claim.
- `claim2024.md` is the CLAIM 2024 checklist for this draft (22 Dec). `datasets.md` gives each dataset's acquisition, annotation error and demographics as its source reports them.

Build:

```bash
python paper/miua2027/sensitivity.py --check
python paper/numbers.py --check
python paper/miua2027/make_figures.py
python paper/miua2027/make_ct_figure.py
cd paper/miua2027 && pdflatex main && bibtex main && pdflatex main && pdflatex main
```
- 24 Dec (later): the held-out abdomen test (ConvexAdam, docs/abdomen_heldout_result.md) went in. To stay at 15 pages, the exploratory scaled-error-bar results were cut to two sentences and several Methods and Discussion passages were shortened. The abdomen blur control is stated as a limit: on lung and liver, which part of the ensemble drives the spread was not separated.

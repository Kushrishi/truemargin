# CLAIM 2024 checklist for the MIUA 2027 draft

This is the Checklist for Artificial Intelligence in Medical Imaging, 2024 update
(Tejani et al., Radiology: Artificial Intelligence 6(4):e240300, 2024; PMC11304031).
The item titles were read from the article text on 22 Dec 2026. The checklist
table in that article is an image, so the titles below are short forms, and each
item's full wording should be checked against the article before this file goes
in the supplement.

This study does not build a diagnostic model. It tests registration uncertainty
signals against annotated landmarks, so items about diagnostic accuracy or clinical
use are marked n/a. "Paper" means `main.tex`, and "Repo" means a file in this
repository, which ships with the paper as the anonymised supplement.

Status: **yes** = reported; **partly** = reported, with a gap noted; **no** = not
reported; **n/a** = does not apply.

| # | Item | Status | Where, or what is missing |
|---|------|--------|---------------------------|
| 1 | Title identifies AI study and technology | yes | The title, the abstract and the keywords name ensemble registration and uncertainty; uniGradICON is named as a foundation model in Contributions. |
| 2 | Structured summary | yes | Abstract: three questions, data, tests, results, and the failures. |
| 3 | Background, intended use and role | yes | Introduction: the user needs a local error signal when there is no reference. |
| 4 | Aims, objectives, hypotheses | yes | Q1 to Q3 in the Introduction; each test's primary question is in Table 1. |
| 5 | Prospective or retrospective | yes | Data: "retrospective, on public de-identified releases" (added 22 Dec). |
| 6 | Study goal | yes | Introduction and Table 1: the goal is to evaluate signals, with no model development. |
| 7 | Data sources | yes | Data, with a citation for each of the eight sets. |
| 8 | Inclusion and exclusion criteria | yes | Data: DIR-Lab case 7 excluded in advance; Lung250M-4B limited to the 15 validation pairs with manual landmarks and an open licence; cases lost to runner limits counted (Accuracy). |
| 9 | Data preprocessing | partly | Paper: the 2 mm isotropic grid on the fixed lattice, and the zero-based landmark reading. Repo: the loaders and protocols hold the rest (for example, the Lung250M-4B spacing tolerance). |
| 10 | Selection of data subsets | yes | Odd/even Lung-DIR-QA split, five folds by patient, the 10 mm subset for scaled error bars, and the abdomen/liver readings. |
| 11 | De-identification | partly | Paper: "public de-identified releases". The method of de-identification is each provider's; nothing was re-identified. The ethics wording is under "Settled with the author". |
| 12 | Missing data | yes | Accuracy: runner shutdowns are counted, not dropped, and the abdomen/liver case counts are given. Repo: `docs/abdomen_liver_elastix_result.md` (the lost cases failed again on rerun). |
| 13 | Image acquisition protocol | partly | Not in the paper beyond citations and the 2 mm analysis grid. `datasets.md` gives each set's acquisition as its source reports it. |
| 14 | Reference standard definition | yes | Data: vessel-bifurcation landmarks (registration-assisted, expert-checked) or expert-placed landmarks, per set. |
| 15 | Rationale for the reference standard | yes | Introduction: earlier work used synthetic deformations or reference registrations, so annotated anatomy is the point of this study. |
| 16 | Source of annotations | yes | Data: from each dataset's authors; no annotation by us. |
| 17 | Annotation of the test set | yes | Same as 16. Fresh sets (Table 1, †) were annotated by their providers, and the files were opened only after each protocol was committed. |
| 18 | Inter- and intrarater variability | yes | Limitations: annotation error is included in landmark error and not subtracted. Reported: 0.5–1.1 mm between repeat observers on POPI, DIR-Lab and COPDgene, and 0.4–0.7 mm on phantoms for the registration-assisted sets. Per-set values and sources are in `datasets.md`. BraTS-Reg and the Learn2Reg landmarks in Lung250M-4B give no figure in mm. |
| 19 | How data were assigned to partitions | yes | Methods (Error Bars, Learned Predictor): odd/even cases, five folds by patient. Fresh sets were used only as test sets. |
| 20 | Level at which partitions are disjoint | yes | By case and patient within each set. Data (added 22 Dec): the abdominal set's README lists 25 of its scans as also in the liver set; the only test that pooled them (size-matched, 70 cases) resampled cases. Resampling the 42 patients instead (post hoc, `docs/size_matched_equivariance_result.md`, `results/size_matched_equivariance/patient_cluster.json`, PR 206) changed no verdict. Repo: patient links in `src/truemargin/abdomen_good.py` on the abdomen-good-registration branch. |
| 21 | Intended sample size | yes | Statistics (added 22 Dec): sample sizes were the open data available, and power was estimated in advance for the single-pair, COPDgene, Lung250M-4B and BraTS-Reg tests (each protocol in `docs/`). |
| 22 | Model description | yes | Backbones and Ensembles; Signals and Error; Learned Predictor. |
| 23 | Software libraries and versions | yes | SimpleITK 2.5.6, itk-elastix 0.25.4, uniGradICON 1.0.6. Repo: versions, seeds and parameter-file hashes are stored with each record. |
| 24 | Initialization of parameters | yes | Released uniGradICON weights (hash in records); elastix offsets and sampler seeds are fixed (Backbones). |
| 25 | Training approach | yes | Random forest settings and its split (Learned Predictor). Nothing else is trained. |
| 26 | Selection of the final model | yes | Lung250M-4B setting: chosen on the training pairs by TRE against automatic correspondences, then frozen (Data). Combined-score weight: fitted on Lung-DIR-QA only (Signals). |
| 27 | Ensembling technique | yes | Nine members by fixed offsets and seeds (Backbones). |
| 28 | Performance metrics | yes | Within-case Spearman (primary), nAURC, coverage, LECE, log-likelihood, TRE in Learn2Reg form. |
| 29 | Significance and uncertainty | yes | Case bootstrap, interval rule, sign tests as secondary, margin only for the single-pair test, and no multiplicity correction (stated). |
| 30 | Robustness or sensitivity analysis | yes | Three liver readings, sign tests, the 10 mm subset, and the size-matched rerun. |
| 31 | Explainability | n/a | The signals are themselves the object of study; Fig. 2 shows one case. |
| 32 | Evaluation on internal data | yes | Lung-DIR-QA and POPI (development). |
| 33 | Testing on external data | yes | Table 1, † rows: DIR-Lab, abdomen/liver, COPDgene, Lung250M-4B, BraTS-Reg. |
| 34 | Clinical trial registration | n/a | Not a trial. Statistics says the protocols are in version history, not a public registry. |
| 35 | Patients or examinations included and excluded | partly | Case counts are given in every table, along with losses and exclusions. There is no flow diagram; the counts are spread across the Data and Accuracy sections. |
| 36 | Demographic and clinical characteristics | partly | No source we read gives age or sex; the disease context per set is in `datasets.md`. The paper reports none. |
| 37 | Performance with statistical uncertainty | yes | Every primary result has a 95% interval; Table 1 also has sign tests. |
| 38 | Diagnostic performance | n/a | No diagnostic task. |
| 39 | Failure analysis | yes | Blind spots (Fig. 2, DIR-Lab count); the eight negative-correlation cases (Q1); failed tests are kept in Table 1. |
| 40 | Limitations | yes | Limitations paragraph. |
| 41 | Implications for practice | partly | Discussion Q3: a radius needs calibration on the body region and registration it is used for. Limitations: no clinical endpoint. There is no statement of intended clinical use, because none is claimed. |
| 42 | Full protocol reference | yes | The dated protocols are in the supplement (Reproducibility); each test's protocol is in `docs/`. |
| 43 | Availability of software, model, data | yes | Reproducibility: code and records in the supplement, open data, and a public link in the final version. |
| 44 | Funding and role of funders | partly | None (author, 22 Dec). The line goes in the camera-ready version, since acknowledgements are left out of the anonymised copy. |

## Changed in the paper on 22 Dec 2026

- Data: retrospective study on public de-identified releases; 25 abdominal scans
  also appear in the abdominal and liver sets, and the one pooled test resampled
  cases.
- Statistics: the source of sample sizes, and which tests had power estimated in
  advance.
- Limitations: landmark error includes annotator placement error.
- Made room by cutting repeated or minor sentences: the 2 and 5 mm review-budget
  variants, the TRE means-versus-medians note, the Lung250M-4B 5 mm context
  figure, a Discussion sentence that repeated the combined-score results, the
  Ruggieri per-direction range note, the Learn2Reg leaderboard note in the Table 2
  caption, the Fig. 2 colour-scale note, and part of the reproducibility sentence.
  The page count is 15 and there are no overfull boxes.

## Settled with the author (22 Dec 2026)

- **Ethics (item 11): settled.** The camera-ready version states only what the
  records show: "The study used only public de-identified data and collected no new
  patient data." It does not claim that approval was or was not required.
- **Competing interests: settled.** The author has none to declare (22 Dec 2026).
  The camera-ready line is "The author has no competing interests to declare."
- **Funding (item 44): settled.** The author confirmed on 22 Dec 2026 that there was
  no funding. The camera-ready line is "This work received no specific funding."

## Done on 22 Dec 2026 (items 13, 18, 36)

`datasets.md` was compiled from the dataset papers and pages. The annotation-error
floor is now in the paper's Limitations, with three citations (the abdominal and
liver dataset papers were added to the references).

## Still open

- Check each item's full wording against the CLAIM 2024 article (see the top of
  this file).
- POPI and Lung250M-4B were checked on 22 Dec. Age and sex counts remain unknown
  for every set, as recorded in `datasets.md`.

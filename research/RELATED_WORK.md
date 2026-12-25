# Related work

**Updated:** December 25, 2026 (Juan-Cruz 2021 full text; earlier: Saleh 2014 and 2016, Li 2013, Vickress 2017 full text, Kierkels 2018)

Registration uncertainty, perturbation ensembles, inverse consistency and conformal calibration have established precedents. TrueMargin evaluates a fixed ensemble against known spatial error, separates ranking from calibrated bounds, and examines missed errors.

## Closest work

| Work | Signal / method | Ground-truth relationship | Main relevance to TrueMargin |
| --- | --- | --- | --- |
| Meyer et al., *Deformable Image Registration Uncertainty-Encompassing Dose Accumulation for Adaptive Radiation Therapy* (2025) | Hyperparameter-perturbation ensemble of DVFs; voxelwise uncertainty ellipsoids | Clinical cohort lacks true DVF; paper explicitly distinguishes uncertainty from error | Precedent for hyperparameter ensembles; motivates measuring uncertainty against known error. |
| Loi et al., *Inverse consistency error for validating deformable image registration* (2026) | Voxelwise inverse-consistency error | Computational phantoms with known deformation; reported strong GT error association and a failure mode for large homogeneous deformation | Strong comparator and proof that known-GT spatial validation can reveal both usefulness and blind spots. |
| Gheiji et al., *CONReg* (2026) | Quantile regression + conformal prediction for voxel/case uncertainty | Empirical coverage 0.92-0.98; uncertain groups had higher registration error | Calibration and informativeness are established research questions. |
| Tian, Hu & Iglesias, *Test-time Uncertainty Estimation ... via Transformation Equivariance* (2025/2026 preprint) | Transformation-equivariance discrepancy for pretrained registration models | Reports uncertainty/error correlation across models/anatomies | Important model-agnostic comparator concept; uncertainty can be estimated from transformation consistency rather than retraining an uncertainty model. |
| Li et al., *Contrastive Discrepancy* (Medical Image Analysis, 2026) | Label-free deformation-field discrepancy based on bias/variance and transformation groups | Performance curve reported to mirror gold-standard TRE across multiple model families/datasets | Very close to the broader question of whether a label-free registration signal tracks true error and supports hyperparameter selection. |
| Chen et al., medical image-registration survey (Medical Image Analysis, 2025) | Survey of modern registration, uncertainty, and evaluation | Review | Confirms uncertainty/evaluation is already a broad field; contribution must be specific and comparative. |
| Saleh et al., *The distance discordance metric* (PMB 2014; pelvis follow-up PMB 2016) | Distance discordance metric (DDM): scatter of the points that map to one reference voxel across several scans of the same patient (needs more than three scans) | 2014: software phantom with known deformation, voxel-wise Pearson pooled over voxels; 2016: 38 prostate patients, no ground truth, compared with ICE, transitivity, Dice and volume ratios | DDM is a group-wise consistency signal; ours perturbs one image pair. Full texts read. |
| Vickress et al., *Representing the dosimetric impact of deformable image registration errors* (PMB 2017) | ICE, transitivity and DDM (DDM from the 8 other 4DCT phases), each converted to predicted error by one linear fit over all 3,000 landmarks pooled; the fitted value sets a sphere radius at each landmark | DIR-Lab 4DCT, 10 cases, 300 landmarks each, one MIM Maestro registration per pair. Pooled Pearson R^2: DDM 0.71, ICE 0.34, TE 0.37. Inclusion rate = share of landmarks whose true dose lies within the sphere's max-min dose range, per study then averaged: true error 97%, ICE 88%, DDM 86%, TE 86% (ICE, DDM, TE not different) | Prior comparison of consistency signals and error-sized spheres on DIR-Lab, cases we also use. Fit and evaluation on the same landmarks (no held-out calibration); no within-case ranking; dose-range coverage, not geometric. Full text read 24 Dec 2026 (publisher copyright, not stored here). |
| Li et al., *Voxel-based statistical analysis of uncertainties associated with deformable image registration* (PMB 2013) | Unbalanced energy (mechanics-based), compared with ICE and image intensity difference | Six FEM lung phantoms with known DVFs; landmark check on one POPI 4DCT series (41 landmarks per phase, correlation over per-phase averages); UE r 0.50 vs ICE 0.29 | Early ICE-vs-landmark comparison on POPI, which we also use. No bounds, no ensemble. Open access (PMC4068011), methods checked. |
| Kierkels et al. (PMB 2018) | Jacobian, harmonic energy, shear strain, ICE, transitivity, DDM | Realistic synthetic deformations, 26 head and neck and 12 lung patients; voxel-wise Pearson of log values, DDM r >= 0.5 | Abstract only (PubMed 29182154). |
| Juan-Cruz, Fast & Sonke, *A multivariable study of deformable image registration evaluation metrics in 4DCT of thoracic cancer patients* (PMB 2021) | DDM (adapted: mean distance between the 8 end points reached through the other 4DCT phases and the direct-registration end point), ICE, transitivity, spatial smoothness (curl), temporal smoothness (B-spline trajectory fit); univariable and multivariable linear fits of log-transformed values, R^2 as goodness of fit, 8-fold cross-validated NRMS (fold unit not stated) | 16 thoracic 4DCT patients: POPI (6, 100 semi-automatic landmarks) and DIR-Lab (10, 300 expert landmarks); four algorithms (ADMIRE, in-house WIMP, elastix single and sliding-tissue B-spline, Par0016); error = landmark TRE and known-deformation error at landmarks and 300 random lung points. Fits pooled over all points of all patients per algorithm. DDM best of five for every algorithm; landmark-TRE R^2 with DDM 0.08 (ADMIRE), 0.20 (elastix-multi), 0.48 (WIMP), 0.58 (elastix-single); multivariable adds about 0.03; the most accurate algorithms fit worst, which they attribute to landmark observer error. They also quote Kierkels et al. (lung R^2 DDM 0.56, ICE 0.51, TE 0.50) and van de Lindt et al. 2019, who replaced DDM by the SD of the propagated points about their centroid (a spread) | Prior pooled comparison of multi-path consistency (DDM) against ICE on landmark error, on two of the lung sets we use (POPI, DIR-Lab). No within-case ranking and no error bars or coverage; whether the cross-validation folds held out whole patients is not stated. Supported by Elekta under a research agreement (acknowledgments). Full text read 25 Dec 2026 (publisher copy, not stored here). |
| Tanimoto, *Conformal uncertainty for deformable registration under acquisition shift* (Zenodo 10.5281/zenodo.22997602, 27 Sep 2026; manuscript submitted) | Appearance-residual upper bound from a residual-quantile network, calibrated by conformalized quantile regression (plus a density-ratio weighted variant for held-out vendors) | Coverage of the residual under contrast-phase and vendor shift (AMOS22, Learn2Reg AbdomenCTCT); relation to landmark TRE on Criscuolo Abdominal-DIR-QA, 30 cases, 1,895 landmarks, one learned engine: exploratory within-case Spearman median 0.29 (IQR 0.09-0.44, positive 25/30), case-level 0.56, pooled 0.39; top-25% triage +3.5 mm; the one gross failure ranked most uncertain. Frozen plan with dated amendments; one rerun after a mirrored pseudo-label defect | Closest neighbour on within-case scoring: it already scores a registration uncertainty within each case against Abdominal-DIR-QA landmarks, the data we also use. Its conformal coverage is on image residuals, not on 3-D landmark error. Deposit read 25 Dec 2026 (README, Japanese pre-registration amendments 10b-26 to 10b-33, result CSVs); the manuscript itself is not public and was not read. |
| Le Folgoc et al., sparse Bayesian registration uncertainty (TMI, 2017) | Bayesian posterior uncertainty | Evaluates approximate vs more exact posterior inference | Historical reminder that optimizer/model uncertainty has a substantial pre-deep-learning literature. |

## Comparator choices in the completed study

The direct local comparison used ensemble uncertainty, inverse-consistency error, image residual and Jacobian deviation. Their definitions and failure rules were fixed before outcomes; the [comparator audit](COMPARATOR_AUDIT.md) records those choices.

Contrastive Discrepancy was considered for case-level model selection but excluded before results because its linked code snapshot could not be retrieved reproducibly and the available description did not fix exact scoring semantics. No substitute was invented. Transformation-equivariance uncertainty and CONReg remained related work because they use learned registration models rather than the classical optimizer studied here.

## What remains to establish

The completed studies support a positive but heterogeneous association between ensemble spread and spatial error. They do not establish an advantage over inverse-consistency error, precise calibrated bounds or external generalization. The next planned experiment uses lung CT landmark pairs from a separate dataset. It should test the fixed estimator and comparators rather than retune the completed prostate studies.

See the [technical report](../docs/technical_report.md), [claims summary](CLAIMS.md) and [external-study protocol](../docs/external_lung_validation_protocol.md).

## Sources

Primary/review sources currently driving this boundary:

- Meyer et al. (2025), *Deformable Image Registration
  Uncertainty-Encompassing Dose Accumulation for Adaptive Radiation Therapy*,
  International Journal of Radiation Oncology, Biology, Physics,
  DOI 10.1016/j.ijrobp.2025.04.004.
- Loi et al., *Inverse consistency error for validating deformable image registration: an
  explorative study on computational phantoms* (2026), Physics and Imaging in
  Radiation Oncology, DOI 10.1016/j.phro.2026.100916
  ([authors' institutional record](https://research.uniupo.it/en/publications/inverse-consistency-error-for-validating-deformable-image-registr/)).
- Gheiji et al. (2026), *CONReg: Uncertainty-Aware Medical Image Registration
  Using Conformal Prediction*, DOI 10.1007/s10278-026-01878-3.
- Tian, Hu & Iglesias (2025/2026), *Test-time Uncertainty Estimation for Medical
  Image Registration via Transformation Equivariance*, arXiv:2509.23355.
- Li et al. (2026), *Contrastive Discrepancy: A label-free metric for deformable
  image registration supporting testing-time hyperparameter selection*,
  Medical Image Analysis 113:104210, DOI 10.1016/j.media.2026.104210.
- Chen et al. (2025), *A survey on deep learning in medical image registration:
  New technologies, uncertainty, evaluation metrics, and beyond*, Medical Image
  Analysis 100:103385.
- Saleh et al. (2014), *The distance discordance metric: a novel approach to
  quantifying spatial uncertainties in intra- and inter-patient deformable image
  registration*, Physics in Medicine and Biology 59(3):733-746,
  DOI 10.1088/0031-9155/59/3/733.
- Saleh et al. (2016), *A multiple-image-based method to evaluate the performance
  of deformable image registration in the pelvis*, Physics in Medicine and
  Biology 61(16):6172-6180, DOI 10.1088/0031-9155/61/16/6172.
- Vickress et al. (2017), *Representing the dosimetric impact of deformable image
  registration errors*, Physics in Medicine and Biology 62(17):N391-N403,
  DOI 10.1088/1361-6560/aa8133.
- Li et al. (2013), *Voxel-based statistical analysis of uncertainties
  associated with deformable image registration*, Physics in Medicine and
  Biology 58(18):6481-6494, DOI 10.1088/0031-9155/58/18/6481.
- Kierkels et al. (2018), *An automated, quantitative, and case-specific
  evaluation of deformable image registration in computed tomography images*,
  Physics in Medicine and Biology 63(4):045026, DOI 10.1088/1361-6560/aa9dc2.
- Juan-Cruz, Fast & Sonke (2021), *A multivariable study of deformable image
  registration evaluation metrics in 4DCT of thoracic cancer patients*, Physics
  in Medicine and Biology 66(3):035019, DOI 10.1088/1361-6560/abcd18.
- Tanimoto (2026), *Conformal uncertainty for deformable registration under
  acquisition shift: code, pre-registration, patient-level splits and result
  tables*, Zenodo v1.0.0, DOI 10.5281/zenodo.22997602 (CC BY 4.0 / MIT).
- Le Folgoc et al. (2017), *Quantifying Registration Uncertainty With Sparse
  Bayesian Modelling*, IEEE Transactions on Medical Imaging 36(2):607-617.

# Related work

**Updated:** December 24, 2026 (added the radiotherapy consistency-metric papers: Saleh 2014 and 2016, Vickress 2017, Kierkels 2018, Juan-Cruz 2021)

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
| Vickress et al., *Representing the dosimetric impact of deformable image registration errors* (PMB 2017) | Sphere at each landmark, radius from true error, mean error, 2 or 5 mm, ICE, transitivity or DDM | DIR-Lab 4DCT, 10 cases, 300 landmarks each, MIM Maestro; inclusion rate of the true error within the predicted dose range: true error 97%, DDM 86% (best surrogate) | Prior per-landmark comparison of consistency signals and error-sized spheres on DIR-Lab, cases we also use. Abstract only (PubMed 28800299); whether results are per case or pooled is not stated there. |
| Kierkels et al. (PMB 2018) | Jacobian, harmonic energy, shear strain, ICE, transitivity, DDM | Realistic synthetic deformations, 26 head and neck and 12 lung patients; voxel-wise Pearson of log values, DDM r >= 0.5 | Abstract only (PubMed 29182154). |
| Juan-Cruz, Fast & Sonke, *A multivariable study of deformable image registration evaluation metrics in 4DCT* (PMB 2021) | DDM, ICE, transitivity, spatial and temporal smoothness | 16 thoracic 4DCT patients from two public databases, landmark TRE and phantom error; DDM best predictor (R^2 < 0.61), poor at landmarks for accurate algorithms | Closest prior comparison of DDM against ICE on landmark error. Abstract only (PubMed 33227717); unit of analysis not stated there. |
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
- Kierkels et al. (2018), *An automated, quantitative, and case-specific
  evaluation of deformable image registration in computed tomography images*,
  Physics in Medicine and Biology 63(4):045026, DOI 10.1088/1361-6560/aa9dc2.
- Juan-Cruz, Fast & Sonke (2021), *A multivariable study of deformable image
  registration evaluation metrics in 4DCT of thoracic cancer patients*, Physics
  in Medicine and Biology 66(3):035019, DOI 10.1088/1361-6560/abcd18.
- Le Folgoc et al. (2017), *Quantifying Registration Uncertainty With Sparse
  Bayesian Modelling*, IEEE Transactions on Medical Imaging 36(2):607-617.

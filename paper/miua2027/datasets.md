# The datasets: acquisition, annotation error and demographics

This file supports CLAIM 2024 items 13, 18 and 36 for the MIUA 2027 draft. It was
compiled on 22 Dec 2026 from each dataset's own paper or page, as listed in the
Source column. Nothing here was measured by us. "Not reported" means the source
we read does not give it, and "not read" means we could not open the source that
might. POPI (Vandemeulebroucke et al. 2011) and the Lung250M-4B supplement were
added later on 22 Dec.

## Annotation error (item 18)

Landmark error in the paper includes this error, and we did not subtract it.

| Set (cases we used) | What the source reports | Source |
|---|---|---|
| DIR-Lab 4DCT (cases 1–6, 8–10) | Mean repeat-registration error over 3 observers, per case: 0.85, 0.70, 0.77, 1.13, 0.92, 0.97, 1.03, 0.75, 0.86 mm (range 0.70–1.13) | DIR-Lab 4DCT download page (Emory); Castillo et al. 2009 |
| DIR-Lab COPDgene (10) | Mean observer localisation error per case, 0.58 (SD 0.87) to 1.06 (SD 2.38) mm, from repeat registration of 150 landmarks per case | Castillo et al. 2013, abstract and Table 1 |
| Lung-DIR-QA (30) | Landmark-pair TRE on digital phantoms, 0.4 ± 0.3 mm. No observer error is given | Criscuolo et al. 2024, abstract |
| Abdominal-DIR-QA (30) | Landmark-pair accuracy on digital phantoms, 0.7 ± 1.2 mm | Criscuolo et al. 2025 (Med Phys 52:e17907), abstract |
| Liver-DIR-QA (40) | Phantom TRE 0.37 ± 0.26 and 0.55 ± 0.34 mm for the two registrations used. The distance from the computed landmarks to the averaged manual placement was 1.27 ± 0.79 mm | Zhang et al. 2025 (Med Phys 52:703), abstract |
| Lung250M-4B (15 validation pairs: 3 L2R-LungCT, 2 TCIA-Ventilation, 10 NLST) | Inter-observer error 0.79 ± 1.24 mm (isimatch, 4 pairs, 400 landmarks) for the cases annotated by students with a medical background, which include our 2 TCIA-Ventilation pairs. No figure for the Learn2Reg landmarks (LungCT, NLST), 13 of our 15 pairs | Falta et al. 2023, paper and supplement |
| BraTS-Reg (140 training pairs) | No error in mm. A second expert annotated 20 testing subjects, which are not ours | Baheti et al., arXiv:2112.06979 v2 |
| POPI (6) | A second observer repeated the end-exhale to end-inhale annotation: mean distance between the observers 0.5 mm (SD 0.9) | Vandemeulebroucke et al. 2011 |

In the paper, these are summarised as 0.5–1.1 mm between repeat observers on
POPI, DIR-Lab and COPDgene, and 0.4–0.7 mm (means) against phantom truth for the
registration-assisted sets. The liver set's 1.27 mm distance to manual placement
is a different measure and is not in that range.

## Acquisition (item 13)

| Set | Acquisition as reported | Source |
|---|---|---|
| DIR-Lab 4DCT | Radiotherapy planning thoracic 4DCT (MD Anderson). In-plane voxels 0.97–1.16 mm, 2.5 mm slices | DIR-Lab 4DCT page |
| DIR-Lab COPDgene | Breath-hold inspiration and expiration CT, GE VCT 64-slice, 120 kVp, 2.5 mm slices, in-plane voxels 0.586–0.742 mm | Castillo et al. 2013; DIR-Lab COPDgene page |
| Lung-DIR-QA | 17 EMPIRE10, 4 TCGA-LUAD, 4 TCGA-LUSC and 5 Barnes-Jewish Hospital pairs. Various scanners and breathing phases. Average voxel size about 0.7 mm; per-scan values are in that paper's supplement (not read) | Criscuolo et al. 2024 (PMC11302745) |
| Abdominal-DIR-QA | 30 patients, two CTs on different days. Public repositories and Barnes-Jewish Hospital | Criscuolo et al. 2025, abstract |
| Liver-DIR-QA | Contrast abdomen-pelvis CT with breath-hold. 29 Anti-PD-1 melanoma, 2 Anti-PD-1 lung, 1 TCGA-ESCA and 8 Barnes-Jewish Hospital. In-plane voxels 0.61–0.98 mm, slices 1.0–3.0 mm, mostly 120 kVp. Scanner models not given | Zhang et al. 2025 (PMC11915780) |
| Lung250M-4B | Several cohorts and scanners; the dataset is resampled to 1 mm isotropic (our pipeline then averages to 2 mm). Original data: L2R-LungCT in-plane 0.56–0.8 mm, 0.5 mm slices; TCIA-Ventilation 0.97 mm, 2 mm slices; NLST 0.47–0.9 mm, 1–3.2 mm slices | Falta et al. 2023, supplement Table 1 |
| BraTS-Reg | Multi-institutional clinical MRI (T1, T1-CE, T2, FLAIR) with heterogeneous equipment. Rigidly aligned to SRI24, 1 mm isotropic, skull-stripped | Baheti et al., arXiv:2112.06979 v2 |
| POPI | 4DCT, ten phases, Philips Brilliance Big Bore 16-slice, 120 kV; reconstructed resolution about 1 × 1 × 2 mm | Vandemeulebroucke et al. 2011 |

All analysis in the paper uses a 2 mm isotropic grid on the fixed-image lattice
(Methods, Data).

## Demographics (item 36)

No source we read gives age and sex counts for the cases we used. The disease context
reported for each set:

- DIR-Lab 4DCT: thoracic radiotherapy patients.
- COPDgene: COPDgene study participants, 10 pairs chosen at random.
- Lung-DIR-QA: EMPIRE10 (healthy subjects and subjects with lung disease), lung
  adenocarcinoma, squamous cell carcinoma, and routine-care or screening patients.
- Liver-DIR-QA: melanoma and lung cancer patients on anti-PD-1 therapy,
  oesophageal carcinoma, and patients scanned during diagnosis and treatment.
- Lung250M-4B: age ranges only (TCIA-Ventilation 54–73, NLST 55–74); sex given as
  "male/female" or not stated; L2R-LungCT undisclosed. No counts.
- POPI: six patients with non-small cell lung cancer; no age or sex given.
- BraTS-Reg: adults with diffuse glioma (CNS WHO grade 3–4), from several
  institutions; follow-up intervals of 27 days to 37 months.

The paper reports no demographics, because the cases came from open releases that
we used as given.

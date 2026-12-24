# Pancreatic contour protocol, Amendment 1: licence recorded, test list written

Dated 24 Dec 2026, before any image or contour of the collection was downloaded.
It changes no hypothesis, threshold or rule in docs/pancreas_contour_protocol.md.
It meets the section 0 precondition and lists the test patients.

## Licence (section 0)

Queried at about 17:35 UTC on 24 Dec 2026, metadata only:
`https://services.cancerimagingarchive.net/nbia-api/services/v1/getSeries?Collection=Pancreatic-CT-CBCT-SEG`

- The reply is saved unchanged as results/pancreas_contour/tcia_series_2026-12-24.json,
  SHA-256 `a52f72afee48401917c7d381e88f3cf0a755d1426ab0c693535dc8a3273bd9d7`.
- It lists 370 series from 40 patients. All 370 give LicenseName "Creative Commons
  Attribution 4.0 International License", LicenseURI
  https://creativecommons.org/licenses/by/4.0/, and CollectionURI
  https://doi.org/10.7937/TCIA.ESHQ-4D90.
- Releases: 15 Oct 2021 (120 CT, 120 RTSTRUCT) and 23 Aug 2022 (80 CT, 40 RTDOSE,
  10 RTSTRUCT). The 2022 release is the Version 2 addition, so Version 2 is covered.
- Total size reported: 14.29 GB.

The precondition is met. Data are used under CC BY 4.0, with attribution to the
collection DOI and to Hong et al. 2022.

## Split check

The 10 RTSTRUCT series released on 23 Aug 2022 belong exactly to the 10
development patients in the split (Pancreas-CT-CB_003, 006, 012, 013, 015, 021,
025, 030, 035, 036). This agrees with the rule that development = the
two-observer patients. Whether those structure sets and the 2022 CT series are
the second-observer contours and original-format CBCTs is checked on development
patients only, at download.

split.json now lists the 30 test patients by ID, taken from the same metadata.

## Order of downloads

1. One development patient first, to test the download route.
2. The other development patients.
3. Test patients only after T is frozen (protocol section 3, step 2) and the
   setting is committed (step 5). Before that, no test-patient image is
   downloaded.

# Learn2Reg export of the Lung250M-4B fresh test

Written before the fresh test ran. It changes nothing in the test: it only
reformats registrations the test has already made.

## Why

Five of the fifteen fresh-test pairs are also Learn2Reg validation pairs:
Lung250M-4B 054 to 056 are L2R-LungCT validation 0001 to 0003, and 114 to 123
are NLST validation 0101 to 0110 (to be confirmed by the map step below). With
the fields in Learn2Reg's format, the same registrations can be scored by the
challenge and placed on its table, next to the published entries.

## Format

Learn2Reg reads `disp_<fixed>_<moving>.nii.gz`, an (X, Y, Z, 3) array on its
fixed image's voxel grid, in voxels, mapping fixed voxel `p` to moving voxel
`p + disp[p]` (`evaluation/utils.py` in github.com/MDL-UzL/L2R). LungCT fields
are 192 x 192 x 208 at 1.75 mm, NLST 224 x 192 x 224 at 1.5 mm.

TrueMargin registers on a 2 mm grid in the Lung250M-4B frame (1 mm voxels,
voxel index = mm). The export (`src/truemargin/l2r_export.py`) samples that
field at every Learn2Reg fixed voxel through two index maps, one per scan, and
writes the result. Outside the 2 mm grid it uses the nearest edge value.

The index maps come from the images alone: a rigid fit by mutual information of
each Learn2Reg image to its Lung250M-4B scan. The same fit decides which
Lung250M-4B scan is the Learn2Reg fixed image: the right pairing must match at
least 1.2 times better than the swapped one, with under 0.5 degrees of rotation,
or the step stops. If Learn2Reg's fixed image is scan `_2`, the reverse field is
exported.

## Check on training pairs

`scripts/l2r_export_check.py`, on training pairs 057 (L2R-LungCT) and 012
(NLST) only. A field was built from half of each pair's CorrField points; the
other half was scored. Stand-in Learn2Reg pairs were made by resampling each
scan to the Learn2Reg voxel size with a different, known crop per scan. The
maps were then estimated from the images and the export used the estimates.
Pass rules were set in the script before it ran.

| Pair | Map error at corners (mm) | Pairing metric, right vs swapped | TRE, our frame (mm) | TRE, Learn2Reg formula on the file (mm) | Difference mean / 95th pct / max (mm) | Pass |
|---|---|---|---|---|---|---|
| 057 | 0.08, 0.14 | -2.51 vs -0.90 | 0.686 | 0.692 | 0.033 / 0.069 / 0.166 | yes |
| 012 | 0.03, 0.03 | -3.09 vs -1.35 | 0.595 | 0.595 | 0.010 / 0.023 / 0.085 | yes |

The TRE values only show the two routes agree; the field was fitted to nearby
CorrField points, so they say nothing about registration accuracy. The
stand-ins were resampled from the Lung250M-4B scans themselves, so the real
maps will fit less tightly; the pairing margin and rotation limits are there
for that case.

Learn2Reg samples fields with cubic splines and mirrored edges. Within a few
voxels of its grid edge that differs from our linear sampling; no fresh-test
landmark is that close to the edge of a Learn2Reg grid as far as we know, and
the score file will show it if one is.

## Steps after the fresh test

1. Push the fresh-test result first.
2. Download the Learn2Reg LungCT and NLST images (landmark files are not
   needed and are not opened).
3. `python scripts/l2r_export.py map L2R_IMAGES LUNG250_IMAGES pairs.json targets.json`
4. `python scripts/l2r_export.py export FIELDS RECORDS targets.json OUT`
5. Submit `OUT/disp_*.nii.gz` with `MANIFEST.json` kept for the record, and
   report the Learn2Reg score and rank next to the fresh-test result.

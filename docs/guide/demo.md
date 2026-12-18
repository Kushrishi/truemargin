# About the demo

`truemargin demo` is a small synthetic case with a known answer. It is a teaching example, not a study result.

## Design, fixed before the first run

This design was written and committed before the new demo was run for the first time. It is run once with seed 0, and its numbers are reported as they come out, whatever they are. It is not changed after seeing them.

Why it changed. The first demo spread its registrations by adding intensity noise. That method failed its own prospective test in this project ([result](https://github.com/Kushrishi/truemargin/blob/main/docs/ensemble_gate_a_result.md)), so the demo was showing a method the studies do not use. The demo now uses the method that passed: the nine-member registration-settings ensemble.

1. Image. A smooth random texture, 64 x 64 pixels, as before. Inside a disc of radius 16 pixels at the centre, the texture is blurred and its contrast cut to one tenth. This stands in for the low-contrast tissue between lung vessels, where a registration has little to hold on to. The disc's size and contrast were set here, before any run.
2. Deformation. The same known smooth warp as before.
3. Ensemble. Nine registrations, one for each pair of Mattes mutual-information bins (32, 50, 64) and optimizer gradient tolerance (1e-4, 1e-5, 1e-6): the grid promoted in [the settings-ensemble result](https://github.com/Kushrishi/truemargin/blob/main/docs/hyperparameter_ensemble_result.md). B-spline mesh 4 and 50 iterations, as before. No added noise.
4. Scoring. Pixels more than 6 pixels from the border. Spread against true error by Spearman correlation.
5. Error radius. A split-conformal 90% radius: the multiplier is fitted on the left half of the scored pixels and its coverage is measured on the right half.
6. Time budget. Under about 3 seconds on a laptop.

The demo prints the true displacement, the registration error, the spread, the Spearman correlation, and the radius multiplier with its coverage on the held-out half.

## Result of the first run

To be filled in from the first run, unchanged.

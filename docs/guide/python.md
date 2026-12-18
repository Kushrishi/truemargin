# Python tutorial

This page runs the whole idea on a synthetic image pair where the true error is known everywhere. It takes a few seconds. Every block below is run by the test suite, and the printed output must match what is shown here.

## 1. A pair with a known answer

```python
import truemargin as tm

fixed, moving, true_field = tm.synthetic_pair(seed=0)
print(fixed.shape, true_field.shape)
```

```text
(64, 64) (2, 64, 64)
```

`true_field` holds the x and y displacement at every pixel: the answer a perfect registration would give.

## 2. Register with nine settings and measure the spread

```python
fields = [
    tm.baseline_bspline_registration(
        fixed,
        moving,
        mesh_size=4,
        max_iterations=50,
        spacing=(1.0, 1.0),
        metric_bins=bins,
        gradient_convergence_tolerance=tolerance,
    )
    for bins in (32, 50, 64)
    for tolerance in (1e-4, 1e-5, 1e-6)
]
u_mean, spread = tm.summarize_fields(fields)
print(len(fields), u_mean.shape, spread.shape)
```

```text
9 (2, 64, 64) (64, 64)
```

Each registration uses a different pair of settings: the number of histogram bins in the similarity measure and how strictly the optimizer decides it has converged. This is the nine-member grid that passed the project's prospective test. `u_mean` is the average displacement and `spread` is how much the nine disagree at each pixel, in pixels.

## 3. Does the spread point to the error?

```python
error = tm.displacement_error(u_mean, true_field)

inner = (slice(6, -6), slice(6, -6))  # leave out the image border
rho, degenerate = tm.rank_association(spread[inner].ravel(), error[inner].ravel())
print(f"Spearman {rho:.2f}")
```

```text
Spearman 0.53
```

A Spearman correlation of 1 would mean the spread ranks the pixels exactly by error; 0 would mean no relation. Here it is moderate: the registration goes most wrong in the low-contrast patch at the centre, and the spread is highest there too. The lung CT studies measured this on real scans with expert landmarks; see the [research records](research.md).

## 4. Turn the spread into a radius you can trust

The simplest model treats the spread as the standard deviation of the error and draws a 90% circle around each point:

```python
e, s = error[inner], spread[inner]
cal_e, cal_s = e[:, :26].ravel(), s[:, :26].ravel()     # left half: calibrate
test_e, test_s = e[:, 26:].ravel(), s[:, 26:].ravel()   # right half: test

print(f"Gaussian 90% circle covers {tm.empirical_coverage(test_e, test_s, p=0.9):.0%}")
```

```text
Gaussian 90% circle covers 3%
```

It covers almost nothing, because the spread is far smaller than the error. A split-conformal multiplier learned on the left half fixes the scale:

```python
q = tm.conformal_radius(cal_e, cal_s, alpha=0.10, min_sigma=1e-3)
covered = tm.conformal_coverage(test_e, test_s, q, min_sigma=1e-3)
print(f"radius = {q:.1f} x spread, covers {covered:.0%} of the right half")
```

```text
radius = 27.9 x spread, covers 94% of the right half
```

The radius now covers 94% against a 90% target. It is not exact because the two halves of one image are not exchangeable: neighbouring pixels share their errors, so one half can miss in either direction. With several patients, calibrate across patients instead, using `tm.hierarchical_conformal_threshold`, which gives each patient equal weight.

## Next

- [API reference](api.md) for every argument.
- Real 3-D volumes need their voxel spacing: pass `spacing=` in millimetres in (x, y, z) order, or the error is measured on the wrong grid.

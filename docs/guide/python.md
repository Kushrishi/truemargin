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

## 2. Register several times and measure the spread

```python
u_mean, spread = tm.ensemble_uncertainty(
    fixed,
    moving,
    n=8,
    perturbation="relative_std",
    perturbation_scale=0.1,
    mesh_size=4,
    max_iterations=50,
    spacing=(1.0, 1.0),
)
print(u_mean.shape, spread.shape)
```

```text
(2, 64, 64) (64, 64)
```

Each of the eight registrations sees the images with a little added noise, scaled to each image's own contrast. `u_mean` is their average displacement and `spread` is how much they disagree at each pixel, in pixels.

## 3. Does the spread point to the error?

```python
error = tm.displacement_error(u_mean, true_field)

inner = (slice(6, -6), slice(6, -6))  # leave out the image border
rho, degenerate = tm.rank_association(spread[inner].ravel(), error[inner].ravel())
print(f"Spearman {rho:.2f}")
```

```text
Spearman 0.30
```

A Spearman correlation of 1 would mean the spread ranks the pixels exactly by error; 0 would mean no relation. Here the relation is weak. On real lung CT with published elastix settings the studies found a moderate one; see the [research records](research.md).

## 4. Turn the spread into a radius you can trust

The simplest model treats the spread as the standard deviation of the error and draws a 90% circle around each point:

```python
e, s = error[inner], spread[inner]
cal_e, cal_s = e[:, :26].ravel(), s[:, :26].ravel()     # left half: calibrate
test_e, test_s = e[:, 26:].ravel(), s[:, 26:].ravel()   # right half: test

print(f"Gaussian 90% circle covers {tm.empirical_coverage(test_e, test_s, p=0.9):.0%}")
```

```text
Gaussian 90% circle covers 2%
```

It covers almost nothing, because the spread is far smaller than the error. A split-conformal multiplier learned on the left half fixes the scale:

```python
q = tm.conformal_radius(cal_e, cal_s, alpha=0.10, min_sigma=1e-3)
covered = tm.conformal_coverage(test_e, test_s, q, min_sigma=1e-3)
print(f"radius = {q:.1f} x spread, covers {covered:.0%} of the right half")
```

```text
radius = 15.1 x spread, covers 86% of the right half
```

The radius now covers 86% against a 90% target. It falls short because the two halves of one image are not exchangeable: neighbouring pixels share their errors. With several patients, calibrate across patients instead, using `tm.hierarchical_conformal_threshold`, which gives each patient equal weight.

## Next

- [API reference](api.md) for every argument.
- Real 3-D volumes need their voxel spacing: pass `spacing=` in millimetres in (x, y, z) order, or the error is measured on the wrong grid.

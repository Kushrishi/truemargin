"""Reimplementation of the Ruggieri et al. (2026) heuristic error bar and its LECE.

Ruggieri R, Bianchi N, Naccarato S, Ruggieri R. "Closed-form, engine-portable
uncertainty prediction of deformable image registration for dose accumulation in
adaptive radiotherapy." Phys Med Biol 71(22):225018 (2026),
doi:10.1088/1361-6560/aec10c. Code: github.com/ruruggi/dir-uncertainty, tag
v1.0.0 (commit 796f2f6d), Apache-2.0.

Written here in NumPy/SciPy from that source, not copied or run:

* ``sigma_h``: ``sigma_body_local`` in ``scripts/C04_sigma_h/conventions_check.py``
  (the paper's Algorithm 1): w = 0.7, no clip of R, Jacobian clipped at its 95th
  percentile, alpha = 1, MIND-SSC residual (radius 1, dilation 2);
* ``mind_ssc`` / ``mind_ssc_distance``: ``lib/core/similarity_metrics.py``;
* ``jacobian_determinant``: ``lib/core/jacobian.py``;
* ``warp``: ``lib/utils/warp.py`` (trilinear, align_corners=True, zeros outside);
* ``gradient_magnitude``: ``gradient_magnitude_central`` in ``lib/runner.py``;
* ``body_mask``: ``_estimate_body_mask`` in ``lib/runner.py`` (-500 HU);
* ``compute_lece`` / ``fit_c_grid`` / ``kfold_splits``: ``lib/validation/lece.py``
  (Smolders et al. 2023, eq. 9, 0.25 mm bins) and ``lib/validation/calibrate.py``
  (one scalar c, log grid then refinement; 5-fold over cases, seed 42).

Arrays are (Z, Y, X); displacement fields are (3, Z, Y, X) with channels
[dz, dy, dx] in mm, as in the source.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


def gradient_magnitude(img: np.ndarray) -> np.ndarray:
    img = np.asarray(img, dtype=np.float64)
    gz = np.zeros_like(img)
    gy = np.zeros_like(img)
    gx = np.zeros_like(img)
    gz[1:-1] = (img[2:] - img[:-2]) / 2.0
    gy[:, 1:-1] = (img[:, 2:] - img[:, :-2]) / 2.0
    gx[:, :, 1:-1] = (img[:, :, 2:] - img[:, :, :-2]) / 2.0
    return np.sqrt(gz**2 + gy**2 + gx**2 + 1e-8)


def body_mask(ct: np.ndarray, threshold: float = -500.0) -> np.ndarray:
    mask = np.asarray(ct) > threshold
    labels, num = ndi.label(mask)
    if num > 0:
        sizes = np.bincount(labels.ravel())
        sizes[0] = 0
        if sizes.max() > 0:
            mask = labels == sizes.argmax()
    mask = mask.copy()
    for z in range(mask.shape[0]):
        mask[z] = ndi.binary_fill_holes(mask[z])
    return mask.astype(bool)


_SIX = np.array([[0, 1, 1], [1, 1, 0], [1, 0, 1], [1, 1, 2], [2, 1, 1], [1, 2, 1]])
_PAIRS = np.array(
    [[0, 1], [1, 2], [2, 0], [3, 4], [4, 5], [5, 3], [0, 4], [1, 5], [2, 3], [3, 1], [4, 2], [5, 0]]
)


def mind_ssc(image: np.ndarray, radius: int = 1, dilation: int = 2) -> np.ndarray:
    """(12, Z, Y, X) MIND-SSC descriptor."""
    image = np.asarray(image, dtype=np.float64)
    pad = dilation + radius
    padded = np.pad(image, pad, mode="edge")
    core = padded[pad:-pad, pad:-pad, pad:-pad]
    k = 2 * radius + 1
    ssd = []
    for shift in _SIX:
        s = [(int(v) - 1) * dilation for v in shift]
        shifted = padded[
            pad + s[0] : padded.shape[0] - pad + s[0],
            pad + s[1] : padded.shape[1] - pad + s[1],
            pad + s[2] : padded.shape[2] - pad + s[2],
        ]
        diff = (core - shifted) ** 2
        # conv3d with a k^3 box of 1/k^3 and zero padding of `radius`
        ssd.append(ndi.uniform_filter(diff, size=k, mode="constant", cval=0.0))
    mind = np.stack([(ssd[a] + ssd[b]) / 2.0 for a, b in _PAIRS])
    mean = np.clip(mind.mean(axis=0, keepdims=True), 1e-8, None)
    return np.exp(-mind / mean)


def mind_ssc_distance(fixed: np.ndarray, moving: np.ndarray) -> np.ndarray:
    return np.abs(mind_ssc(fixed) - mind_ssc(moving)).mean(axis=0)


def warp(moving: np.ndarray, d_vox: np.ndarray) -> np.ndarray:
    """Sample ``moving`` at grid + d (voxels, channels z/y/x), trilinear, zeros outside."""
    grid = np.indices(moving.shape, dtype=np.float64)
    return ndi.map_coordinates(
        np.asarray(moving, dtype=np.float64), grid + d_vox, order=1, mode="constant", cval=0.0
    )


def jacobian_determinant(d_vox: np.ndarray) -> np.ndarray:
    def grad(f: np.ndarray, axis: int) -> np.ndarray:
        g = np.zeros_like(f)
        sl: list[slice | int] = [slice(None)] * 3

        def at(i: slice | int) -> tuple:
            s = list(sl)
            s[axis] = i
            return tuple(s)

        g[at(slice(1, -1))] = (f[at(slice(2, None))] - f[at(slice(None, -2))]) / 2.0
        g[at(0)] = f[at(1)] - f[at(0)]
        g[at(-1)] = f[at(-1)] - f[at(-2)]
        return g

    u, v, w = (np.asarray(c, dtype=np.float64) for c in d_vox)
    a11, a12, a13 = 1.0 + grad(u, 0), grad(u, 1), grad(u, 2)
    a21, a22, a23 = grad(v, 0), 1.0 + grad(v, 1), grad(v, 2)
    a31, a32, a33 = grad(w, 0), grad(w, 1), 1.0 + grad(w, 2)
    return (
        a11 * (a22 * a33 - a23 * a32)
        - a12 * (a21 * a33 - a23 * a31)
        + a13 * (a21 * a32 - a22 * a31)
    )


def _quantile(values: np.ndarray, q: float) -> float:
    v = np.asarray(values, dtype=np.float64).ravel()
    k = max(1, int(round(q * v.size)))
    return float(np.partition(v, k - 1)[k - 1])


def _minmax(t: np.ndarray, mask: np.ndarray) -> np.ndarray:
    lo, hi = float(t[mask].min()), float(t[mask].max())
    span = hi - lo if hi - lo > 1e-8 else 1.0
    return np.where(mask, np.clip((t - lo) / span, 0.0, 1.0), 0.0)


def sigma_h(
    fixed: np.ndarray,
    moving: np.ndarray,
    dvf_mm: np.ndarray,
    body: np.ndarray,
    body_moving: np.ndarray,
    spacing_zyx: tuple[float, float, float],
    w: float = 0.7,
    clip_j: float = 0.95,
    alpha: float = 1.0,
) -> np.ndarray:
    """Unitless sigma map in [0, 1] on the fixed grid; zero outside the body."""
    f = np.where(body, fixed, -1000.0)
    m = np.where(body_moving, moving, -1000.0)
    idx = ndi.distance_transform_edt(~body, return_distances=False, return_indices=True)
    dvf = np.asarray(dvf_mm, dtype=np.float64)[:, idx[0], idx[1], idx[2]]
    d = dvf / np.asarray(spacing_zyx, dtype=np.float64)[:, None, None, None]
    res = mind_ssc_distance(f, warp(m, d))
    gn = _minmax(gradient_magnitude(m), body_moving)
    r = np.clip(1.0 - alpha * res * gn, 0.0, 1.0)
    j = np.abs(jacobian_determinant(d) - 1.0)
    j = np.minimum(j, _quantile(j[body], clip_j))
    s = w * _minmax(r, body) + (1.0 - w) * _minmax(j, body)
    return np.where(body, s, 0.0)


def compute_lece(tre: np.ndarray, sigma: np.ndarray, bin_width: float = 0.25) -> float:
    tre = np.asarray(tre, dtype=np.float64).ravel()
    sigma = np.asarray(sigma, dtype=np.float64).ravel()
    sigma_max = max(float(np.percentile(sigma, 99.9)), bin_width)
    edges = np.arange(0.0, sigma_max + bin_width, bin_width)
    idx = np.clip(np.digitize(sigma, edges) - 1, 0, len(edges) - 2)
    nbins = len(edges) - 1
    count = np.bincount(idx, minlength=nbins)
    sq = np.bincount(idx, weights=tre**2, minlength=nbins)
    ssum = np.bincount(idx, weights=sigma, minlength=nbins)
    used = count > 0
    rmse = np.sqrt(sq[used] / count[used])
    mean_sigma = ssum[used] / count[used]
    return float(np.sum(count[used] / len(tre) * np.abs(rmse - mean_sigma)))


def fit_c_grid(tre: np.ndarray, sigma_raw: np.ndarray, bin_width: float = 0.25) -> float:
    grid = np.geomspace(0.05, 200.0, 200)
    best_c, best = float(grid[0]), np.inf
    for c in grid:
        val = compute_lece(tre, c * sigma_raw, bin_width)
        if val < best:
            best, best_c = val, float(c)
    span = best_c / 50.0 + 0.001
    for c in np.linspace(max(0.05, best_c - 5 * span), best_c + 5 * span, 80):
        if c <= 0:
            continue
        val = compute_lece(tre, c * sigma_raw, bin_width)
        if val < best:
            best, best_c = val, float(c)
    return best_c


def kfold_splits(n_cases: int, n_splits: int = 5, seed: int = 42) -> list[np.ndarray]:
    """Test-fold indices of scikit-learn ``KFold(n_splits, shuffle=True, random_state=seed)``.

    Same partition, written out so the package does not need scikit-learn:
    shuffle with ``RandomState(seed)``, then the first ``n % k`` folds get one extra.
    """
    order = np.arange(n_cases)
    np.random.RandomState(seed).shuffle(order)
    sizes = np.full(n_splits, n_cases // n_splits)
    sizes[: n_cases % n_splits] += 1
    bounds = np.concatenate([[0], np.cumsum(sizes)])
    return [np.sort(order[bounds[j] : bounds[j + 1]]) for j in range(n_splits)]

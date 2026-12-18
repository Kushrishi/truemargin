"""A small synthetic run with a known answer, used by ``truemargin demo``.

A smooth random 2-D image with a low-contrast disc at its centre is warped by a
known deformation. The nine-member registration-settings ensemble (the grid in
``truemargin.hyperparameter``) aligns the pair once per setting, and the spread of
those results is compared with the true error at every pixel. A split-conformal
90% radius is fitted on one half of the image and checked on the other. The design
was fixed before the first run; see ``docs/guide/demo.md``. It takes about two
seconds with a plain install. It shows how the pieces fit; it is not a study result.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np

SIZE = 64
AMPLITUDE_PX = 3.0
FREQUENCY = 1.5
BORDER_PX = 6
DISC_RADIUS_PX = 16
DISC_CONTRAST = 0.1
DISC_BLUR_PX = 4.0
MESH_SIZE = 4
MAX_ITERATIONS = 50
COVERAGE = 0.90
MIN_SPREAD_PX = 1e-6


def synthetic_pair(seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(fixed, moving, true_field)`` for a known smooth 2-D warp.

    The fixed image is a smooth random texture whose centre disc (radius 16 px)
    is blurred and reduced to one tenth of the contrast, like the low-contrast
    tissue between lung vessels. ``true_field`` is shaped ``(2, SIZE, SIZE)`` in
    the registration's (x, y) component order and maps a fixed pixel ``p`` to
    ``p + u(p)`` in the moving image, the same convention as
    ``baseline_bspline_registration``.
    """
    from scipy.ndimage import gaussian_filter, map_coordinates

    rng = np.random.default_rng(seed)
    texture = gaussian_filter(rng.random((SIZE, SIZE)), 2)
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    centre = (SIZE - 1) / 2
    disc = (rows - centre) ** 2 + (cols - centre) ** 2 <= DISC_RADIUS_PX**2
    level = texture.mean()
    flat = level + DISC_CONTRAST * (gaussian_filter(texture, DISC_BLUR_PX) - level)
    texture = np.where(disc, flat, texture)
    fixed = (texture - texture.mean()) / texture.std() * 10.0 + 50.0
    pull_row = AMPLITUDE_PX * np.sin(2 * np.pi * FREQUENCY * cols / SIZE)
    pull_row = pull_row * np.sin(2 * np.pi * FREQUENCY * rows / SIZE)
    pull_col = AMPLITUDE_PX * np.cos(2 * np.pi * FREQUENCY * rows / SIZE)
    pull_col = pull_col * np.sin(np.pi * cols / SIZE)
    moving = map_coordinates(fixed, [rows + pull_row, cols + pull_col], order=3, mode="nearest")

    # moving(q) = fixed(q + pull(q)), so the true u solves u(p) = -pull(p + u(p)).
    u_row = np.zeros_like(rows)
    u_col = np.zeros_like(cols)
    for _ in range(50):
        at = [rows + u_row, cols + u_col]
        u_row, u_col = (
            -map_coordinates(pull_row, at, order=1, mode="nearest"),
            -map_coordinates(pull_col, at, order=1, mode="nearest"),
        )
    return fixed, moving, np.stack([u_col, u_row])


def run_demo(seed: int = 0) -> dict[str, Any]:
    """Run the settings ensemble on the synthetic pair and summarise spread against error.

    Returns a dictionary of rounded summary numbers. The key ``_maps`` holds the
    full error and spread maps for the figure.
    """
    from scipy.stats import spearmanr

    from truemargin.calibration import conformal_coverage, conformal_radius, displacement_error
    from truemargin.ensemble import summarize_fields
    from truemargin.hyperparameter import CONFIGS
    from truemargin.registration import baseline_bspline_registration

    start = time.perf_counter()
    fixed, moving, true_field = synthetic_pair(seed)
    fields = [
        baseline_bspline_registration(
            fixed,
            moving,
            mesh_size=MESH_SIZE,
            max_iterations=MAX_ITERATIONS,
            spacing=(1.0, 1.0),
            metric_bins=bins,
            gradient_convergence_tolerance=tolerance,
        )
        for bins, tolerance in CONFIGS
    ]
    u_mean, spread = summarize_fields(fields)
    error = displacement_error(u_mean, true_field)
    seconds = time.perf_counter() - start

    inner = (slice(BORDER_PX, -BORDER_PX),) * 2
    error_in, spread_in = error[inner], spread[inner]
    true_in = np.sqrt((true_field**2).sum(axis=0))[inner]
    half = error_in.shape[1] // 2
    cal_e, cal_s = error_in[:, :half].ravel(), spread_in[:, :half].ravel()
    test_e, test_s = error_in[:, half:].ravel(), spread_in[:, half:].ravel()
    multiplier = conformal_radius(cal_e, cal_s, alpha=1 - COVERAGE, min_sigma=MIN_SPREAD_PX)
    return {
        "image_size": [SIZE, SIZE],
        "members": len(fields),
        "seed": seed,
        "seconds": round(seconds, 2),
        "pixels_scored": int(error_in.size),
        "median_true_displacement_px": round(float(np.median(true_in)), 3),
        "median_error_px": round(float(np.median(error_in)), 3),
        "median_spread_px": round(float(np.median(spread_in)), 4),
        "spearman_spread_vs_error": round(
            float(spearmanr(spread_in.ravel(), error_in.ravel()).statistic), 3
        ),
        "radius_multiplier": round(multiplier, 2),
        "radius_coverage_held_out": round(
            conformal_coverage(test_e, test_s, multiplier, min_sigma=MIN_SPREAD_PX), 3
        ),
        "pixels_below_min_spread": int((spread_in < MIN_SPREAD_PX).sum()),
        "_maps": {"error": error, "spread": spread},
    }


def summary_lines(result: dict[str, Any]) -> list[str]:
    """Short readable summary of ``run_demo`` output."""
    rows, cols = result["image_size"]
    return [
        "TrueMargin demo: a synthetic 2-D warp with a known answer",
        f"  {rows} x {cols} image, {result['members']} registrations, {result['seconds']} s",
        f"  true displacement (median)  {result['median_true_displacement_px']} px",
        f"  registration error (median) {result['median_error_px']} px",
        f"  ensemble spread (median)    {result['median_spread_px']} px",
        f"  spread vs error, Spearman   {result['spearman_spread_vs_error']}"
        "  (1 = spread ranks the error perfectly, 0 = no relation)",
        f"  90% error radius            {result['radius_multiplier']} x spread,"
        f" covers {result['radius_coverage_held_out']:.0%} of the held-out half",
    ]


def write_figure(result: dict[str, Any], path: Path) -> Path:
    """Save error map, spread map and a spread-against-error scatter to ``path``."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    error = result["_maps"]["error"]
    spread = result["_maps"]["spread"]
    inner = (slice(BORDER_PX, -BORDER_PX),) * 2
    fig, axes = plt.subplots(1, 3, figsize=(12, 4), constrained_layout=True)
    for axis, data, title in (
        (axes[0], error, "True registration error (px)"),
        (axes[1], spread, "Ensemble spread (px)"),
    ):
        image = axis.imshow(data, cmap="Blues")
        axis.set_title(title)
        axis.set_xticks([])
        axis.set_yticks([])
        fig.colorbar(image, ax=axis, shrink=0.8)
    axes[2].scatter(spread[inner].ravel(), error[inner].ravel(), s=6, color="#2a6fb0", alpha=0.4)
    axes[2].set_xlabel("Ensemble spread (px)")
    axes[2].set_ylabel("True error (px)")
    axes[2].set_title(f"Spearman {result['spearman_spread_vs_error']} (border excluded)")
    axes[2].spines[["top", "right"]].set_visible(False)
    fig.suptitle("Synthetic demo, not a study result")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path

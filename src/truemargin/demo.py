"""A small synthetic run with a known answer, used by ``truemargin demo``.

A smooth random 2-D image is warped by a known deformation. The registration
ensemble (``truemargin.ensemble.ensemble_uncertainty``) then aligns the pair
several times, and the spread of those results is compared with the true error
at every pixel. It takes about two seconds and needs the ``realdata`` extra
(SimpleITK). It shows how the pieces fit; it is not a study result.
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
MEMBERS = 8
PERTURBATION_SCALE = 0.1
MESH_SIZE = 4
MAX_ITERATIONS = 50


def synthetic_pair(seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(fixed, moving, true_field)`` for a known smooth 2-D warp.

    ``true_field`` is shaped ``(2, SIZE, SIZE)`` in the registration's (x, y)
    component order and maps a fixed pixel ``p`` to ``p + u(p)`` in the moving
    image, the same convention as ``baseline_bspline_registration``.
    """
    from scipy.ndimage import gaussian_filter, map_coordinates

    rng = np.random.default_rng(seed)
    texture = gaussian_filter(rng.random((SIZE, SIZE)), 2)
    fixed = (texture - texture.mean()) / texture.std() * 10.0 + 50.0
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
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


def run_demo(seed: int = 0, members: int = MEMBERS) -> dict[str, Any]:
    """Run the ensemble on the synthetic pair and summarise spread against error."""
    from scipy.stats import spearmanr

    from truemargin.calibration import displacement_error
    from truemargin.ensemble import ensemble_uncertainty

    start = time.perf_counter()
    fixed, moving, true_field = synthetic_pair(seed)
    u_mean, spread = ensemble_uncertainty(
        fixed,
        moving,
        n=members,
        perturbation="relative_std",
        perturbation_scale=PERTURBATION_SCALE,
        seed=seed,
        mesh_size=MESH_SIZE,
        max_iterations=MAX_ITERATIONS,
        spacing=(1.0, 1.0),
    )
    error = displacement_error(u_mean, true_field)
    seconds = time.perf_counter() - start
    inner = (slice(BORDER_PX, -BORDER_PX),) * 2
    error_in, spread_in = error[inner].ravel(), spread[inner].ravel()
    true_in = np.sqrt((true_field**2).sum(axis=0))[inner].ravel()
    return {
        "image_size": [SIZE, SIZE],
        "members": members,
        "seed": seed,
        "seconds": round(seconds, 2),
        "pixels_scored": int(error_in.size),
        "median_true_displacement_px": round(float(np.median(true_in)), 3),
        "median_error_px": round(float(np.median(error_in)), 3),
        "median_spread_px": round(float(np.median(spread_in)), 4),
        "spearman_spread_vs_error": round(float(spearmanr(spread_in, error_in).statistic), 3),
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

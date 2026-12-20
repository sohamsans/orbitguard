"""Generate 300 DPI dark-theme verification plots for OrbitGuard."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend.physics import (
    foster_chan_2d_pc,
    load_fallback_catalog,
    propagate_satellite,
    screen_conjunctions,
)

FIG_DIR = ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def _style_ax(ax: plt.Axes, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_facecolor("#0f172a")
    ax.set_title(title, color="#f8fafc", fontsize=12, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel, color="#cbd5e1", fontsize=10)
    ax.set_ylabel(ylabel, color="#cbd5e1", fontsize=10)
    ax.tick_params(colors="#94a3b8", labelsize=9)
    ax.grid(True, linestyle="--", alpha=0.3, color="#64748b")
    for spine in ax.spines.values():
        spine.set_color("#334155")


def main() -> None:
    epoch = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    catalog = load_fallback_catalog()
    alts = [propagate_satellite(s, epoch).altitude_km for s in catalog]

    events, times_min, closest_dists = screen_conjunctions(
        catalog, epoch, horizon_min=120.0, step_sec=60.0, screening_sphere_km=50.0, sigma_km=0.5
    )

    # (a) Orbital altitude distribution
    fig, ax = plt.subplots(figsize=(8, 4.8), facecolor="#020617")
    ax.hist(alts, bins=8, color="#38bdf8", edgecolor="#0f172a", alpha=0.9)
    ax.axvline(np.mean(alts), color="#f59e0b", linestyle="--", linewidth=1.8, label=f"Mean: {np.mean(alts):.1f} km")
    _style_ax(ax, "LEO Catalog Orbital Altitude Distribution (SGP4 Snapshot)", "Altitude [km]", "Object Count [-]")
    ax.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "altitude_distribution.png", dpi=300, facecolor="#020617")
    plt.close(fig)

    # (b) Miss distance vs time
    fig, ax = plt.subplots(figsize=(8, 4.8), facecolor="#020617")
    pair_label = f"{events[0].primary} vs {events[0].secondary}" if events else "Closest Pair"
    ax.plot(times_min, closest_dists, color="#22d3ee", linewidth=2.0, label=pair_label)
    ax.axhline(50.0, color="#ef4444", linestyle="--", linewidth=1.4, label="Screening Sphere (50 km)")
    if events:
        ax.scatter(
            [events[0].tca_offset_min],
            [events[0].miss_distance_km],
            color="#facc15",
            s=70,
            zorder=5,
            label=f"TCA: {events[0].miss_distance_km:.3f} km @ {events[0].tca_offset_min:.0f} min",
        )
    _style_ax(ax, "Miss Distance vs. Time — Closest Conjunction Pair", "Elapsed Time [min]", "Miss Distance [km]")
    ax.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "miss_distance_vs_time.png", dpi=300, facecolor="#020617")
    plt.close(fig)

    # (c) Pc sensitivity sweep vs sigma
    sigmas = np.logspace(-2, 1, 120)
    d_ref = events[0].miss_distance_km if events else 1.0
    fig, ax = plt.subplots(figsize=(8, 4.8), facecolor="#020617")
    for r_c, color in [(0.01, "#34d399"), (0.02, "#38bdf8"), (0.05, "#f472b6")]:
        pcs = [foster_chan_2d_pc(d_ref, r_c, float(s)) for s in sigmas]
        ax.plot(sigmas, pcs, color=color, linewidth=2.0, label=f"Combined R = {r_c*1000:.0f} m")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylim(1e-10, 1.0)
    _style_ax(
        ax,
        f"2D Foster/Chan Pc Sensitivity vs. Position Uncertainty (d = {d_ref:.3f} km)",
        "1σ Position Uncertainty [km]",
        "Collision Probability Pc [-]",
    )
    ax.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "pc_sensitivity_sweep.png", dpi=300, facecolor="#020617")
    plt.close(fig)
    print(f"Generated 3 plots in {FIG_DIR}")


if __name__ == "__main__":
    main()

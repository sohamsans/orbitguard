# 01 — OrbitGuard Conjunction Analysis

Pure-software **SGP4 orbital propagation, close-approach screening, and 2D Foster/Chan collision probability ($P_c$)** engine with a FastAPI backend and React + Three.js 3D globe viewer.

## Architecture
- `backend/physics.py` — SGP4 propagator, TEME-to-geodetic conversion, configurable screening sphere, and 2D Foster/Chan $P_c$ calculator.
- `backend/sample_tles.py` — Bundled offline fallback TLE catalog (16 LEO objects: ISS, Hubble, Tiangong, Starlink, Earth observation, and debris).
- `backend/main.py` — FastAPI REST server (`/api/health`, `/api/catalog`, `/api/conjunctions`, `/api/pc-sweep`).
- `backend/generate_plots.py` — Generates 300 DPI dark-theme verification plots in `docs/figures/`.
- `frontend/` — Vite + React + Three.js interactive orbit viewer.

## Governing Equations
Circular orbital velocity:
$$v_c = \sqrt{\frac{\mu_\oplus}{R_\oplus + h}}$$

Simplified isotropic 2D Foster/Chan short-encounter collision probability:
$$P_c = \left(1 - \exp\!\left(-\frac{R_c^2}{2\sigma^2}\right)\right)\exp\!\left(-\frac{d_{\text{miss}}^2}{2\sigma^2}\right)$$

## Verification Plots
![Altitude Distribution](docs/figures/altitude_distribution.png)
![Miss Distance vs Time](docs/figures/miss_distance_vs_time.png)
![Pc Sensitivity Sweep](docs/figures/pc_sensitivity_sweep.png)

## Verification & Validation
| Test | Benchmark | Computed | Error / Status |
|---|---|---|---|
| ISS Orbital Period | 92–93.5 min | 92.914 min | PASS |
| ISS Circular Velocity | 7.6576 km/s | 7.6601 km/s | 0.03% (PASS) |
| SGP4 1 s Continuity | ~7.66 km/s | Within [7.4, 7.9] km | PASS |
| $P_c$ Bounds $[0, 1]$ | $[0, 1]$ | Strictly bounded | PASS |
| Conjunction Screening | $\ge 1$ close approach | 2 events ($d_{\min}=0.1059$ km, $P_c=7.819\times 10^{-4}$) | PASS |

**Pytest summary:** `5 passed, 1 warning in 0.70s`

## XYZ Resume Bullets
- Accomplished real-time LEO conjunction screening across a 16-object catalog as measured by detecting close approaches down to **0.1059 km** ($P_c = 7.819 \times 10^{-4}$), by implementing an SGP4 propagator and 2D Foster/Chan collision probability engine in Python/FastAPI.
- Accomplished validated orbital-mechanics accuracy as measured by matching the analytical ISS circular velocity of **7.6576 km/s** within **0.03%** error (92.914 min period), by building a `pytest` suite covering Keplerian benchmarks, propagation continuity, and $P_c$ bounds.
- Accomplished interactive 3D orbit visualization as measured by a zero-error Vite + React + Three.js production build (`1.66 s`), by coupling a static TLE fallback snapshot to a live REST API.

## Quickstart
```bash
python -m pytest -q
python backend/generate_plots.py
uvicorn backend.main:app --reload
cd frontend && npm install && npm run build
```

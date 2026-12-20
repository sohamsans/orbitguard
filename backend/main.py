"""FastAPI server for OrbitGuard Conjunction Analysis."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.physics import (
    foster_chan_2d_pc,
    load_fallback_catalog,
    orbital_period_min,
    propagate_satellite,
    screen_conjunctions,
)

app = FastAPI(title="OrbitGuard Conjunction API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

CATALOG = load_fallback_catalog()
DEFAULT_EPOCH = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


@app.get("/api/health")
def health() -> dict[str, object]:
    return {"status": "ok", "catalog_size": len(CATALOG), "source": "offline-fallback-tle"}


@app.get("/api/catalog")
def get_catalog() -> dict[str, object]:
    items = []
    for sat in CATALOG:
        sv = propagate_satellite(sat, DEFAULT_EPOCH)
        items.append(
            {
                "name": sat.name,
                "norad_id": sat.norad_id,
                "category": sat.category,
                "altitude_km": round(sv.altitude_km, 2),
                "speed_km_s": round(sv.speed_km_s, 3),
                "period_min": round(orbital_period_min(sat), 2),
                "lat_deg": round(sv.lat_deg, 3),
                "lon_deg": round(sv.lon_deg, 3),
                "position_km": [round(float(x), 3) for x in sv.position_km],
            }
        )
    return {"epoch_utc": DEFAULT_EPOCH.isoformat(), "satellites": items}


@app.get("/api/conjunctions")
def get_conjunctions(
    horizon_min: float = Query(120.0, ge=10.0, le=720.0),
    screening_sphere_km: float = Query(50.0, ge=1.0, le=500.0),
    sigma_km: float = Query(0.5, ge=0.05, le=20.0),
    combined_radius_km: float = Query(0.02, ge=0.001, le=1.0),
) -> dict[str, object]:
    events, times_min, closest_dists = screen_conjunctions(
        CATALOG,
        DEFAULT_EPOCH,
        horizon_min=horizon_min,
        step_sec=60.0,
        screening_sphere_km=screening_sphere_km,
        combined_radius_km=combined_radius_km,
        sigma_km=sigma_km,
    )
    return {
        "epoch_utc": DEFAULT_EPOCH.isoformat(),
        "events": [e.__dict__ for e in events],
        "closest_trace": {
            "times_min": [round(float(t), 2) for t in times_min],
            "miss_distance_km": [round(float(d), 4) for d in closest_dists],
        },
    }


@app.get("/api/pc-sweep")
def pc_sweep(
    miss_distance_km: float = Query(0.5, ge=0.0, le=50.0),
    combined_radius_km: float = Query(0.02, ge=0.001, le=1.0),
) -> dict[str, object]:
    sigmas = np.logspace(-2, 1, 60)
    pcs = [foster_chan_2d_pc(miss_distance_km, combined_radius_km, float(s)) for s in sigmas]
    return {
        "sigma_km": [round(float(s), 5) for s in sigmas],
        "pc": [float(p) for p in pcs],
    }

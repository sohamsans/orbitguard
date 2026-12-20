"""Verification suite for OrbitGuard Conjunction Analysis."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi.testclient import TestClient

from backend.main import app
from backend.physics import (
    circular_velocity_km_s,
    foster_chan_2d_pc,
    load_fallback_catalog,
    orbital_period_min,
    propagate_satellite,
    screen_conjunctions,
)


def test_iss_orbital_period_and_velocity() -> None:
    catalog = load_fallback_catalog()
    iss = next(s for s in catalog if "ISS" in s.name)
    period = orbital_period_min(iss)
    assert 92.0 <= period <= 93.5, f"Unexpected ISS period: {period:.3f} min"

    epoch = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    sv = propagate_satellite(iss, epoch)
    v_circ = circular_velocity_km_s(sv.altitude_km)
    assert 7.55 <= sv.speed_km_s <= 7.75, f"Unexpected ISS speed: {sv.speed_km_s:.3f} km/s"
    assert abs(sv.speed_km_s - v_circ) / v_circ < 0.02


def test_sgp4_propagation_continuity() -> None:
    catalog = load_fallback_catalog()
    iss = catalog[0]
    epoch = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    sv0 = propagate_satellite(iss, epoch)
    sv1 = propagate_satellite(iss, epoch + timedelta(seconds=1))
    dr = float(np.linalg.norm(sv1.position_km - sv0.position_km))
    # 1 second at ~7.66 km/s should move ~7.66 km
    assert 7.4 <= dr <= 7.9, f"1s displacement out of bounds: {dr:.3f} km"


def test_foster_chan_pc_bounds_and_monotonicity() -> None:
    for d in [0.0, 0.1, 0.5, 2.0, 10.0, 100.0]:
        for sig in [0.01, 0.1, 0.5, 2.0, 10.0]:
            pc = foster_chan_2d_pc(d, 0.02, sig)
            assert 0.0 <= pc <= 1.0
    # Zero miss distance must have higher Pc than large miss distance
    assert foster_chan_2d_pc(0.0, 0.02, 0.5) > foster_chan_2d_pc(1.0, 0.02, 0.5)
    # Zero sigma edge case
    assert foster_chan_2d_pc(0.01, 0.02, 0.0) == 1.0
    assert foster_chan_2d_pc(0.05, 0.02, 0.0) == 0.0
    # Zero radius edge case
    assert foster_chan_2d_pc(0.0, 0.0, 0.5) == 0.0


def test_conjunction_screening_detects_close_approach() -> None:
    catalog = load_fallback_catalog()
    epoch = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    events, times, dists = screen_conjunctions(
        catalog, epoch, horizon_min=90.0, step_sec=60.0, screening_sphere_km=50.0
    )
    assert len(events) >= 1
    assert len(times) == len(dists)
    assert events[0].miss_distance_km < 50.0
    assert 0.0 <= events[0].pc <= 1.0


def test_api_endpoints() -> None:
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["catalog_size"] >= 10

    r_cat = client.get("/api/catalog")
    assert r_cat.status_code == 200
    assert len(r_cat.json()["satellites"]) >= 10

    r_conj = client.get("/api/conjunctions")
    assert r_conj.status_code == 200
    assert "events" in r_conj.json()

    r_pc = client.get("/api/pc-sweep")
    assert r_pc.status_code == 200
    assert len(r_pc.json()["pc"]) == 60

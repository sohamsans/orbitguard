"""Core orbital mechanics, SGP4 propagation, and 2D Foster/Chan Pc engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from typing import Sequence

import numpy as np
from sgp4.api import Satrec, jday

from backend.sample_tles import FALLBACK_TLES

EARTH_RADIUS_KM = 6378.137
MU_EARTH_KM3_S2 = 398600.4418


@dataclass(frozen=True)
class SatelliteRecord:
    name: str
    line1: str
    line2: str
    category: str
    norad_id: int
    satrec: Satrec


@dataclass(frozen=True)
class StateVector:
    name: str
    category: str
    norad_id: int
    position_km: np.ndarray  # shape (3,)
    velocity_km_s: np.ndarray  # shape (3,)
    altitude_km: float
    speed_km_s: float
    lat_deg: float
    lon_deg: float


@dataclass(frozen=True)
class ConjunctionEvent:
    primary: str
    secondary: str
    tca_utc: str
    tca_offset_min: float
    miss_distance_km: float
    rel_velocity_km_s: float
    pc: float
    combined_radius_km: float
    sigma_km: float


def load_fallback_catalog() -> list[SatelliteRecord]:
    """Load the bundled static TLE snapshot."""
    records: list[SatelliteRecord] = []
    for name, l1, l2, cat in FALLBACK_TLES:
        sat = Satrec.twoline2rv(l1, l2)
        norad_id = int(l1[2:7].strip())
        records.append(SatelliteRecord(name, l1, l2, cat, norad_id, sat))
    return records


def gmst_rad_from_jd(jd: float) -> float:
    """Approximate Greenwich Mean Sidereal Time (rad) from Julian Date."""
    t_ut1 = (jd - 2451545.0) / 36525.0
    theta_deg = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t_ut1**2
        - (t_ut1**3) / 38710000.0
    )
    return math.radians(theta_deg % 360.0)


def temi_to_geodetic(r_temi_km: np.ndarray, jd: float) -> tuple[float, float, float]:
    """Convert TEME position vector (km) to approximate (lat_deg, lon_deg, alt_km)."""
    x, y, z = float(r_temi_km[0]), float(r_temi_km[1]), float(r_temi_km[2])
    r_norm = math.sqrt(x * x + y * y + z * z)
    alt_km = r_norm - EARTH_RADIUS_KM
    lat_deg = math.degrees(math.asin(max(-1.0, min(1.0, z / r_norm))))
    theta = gmst_rad_from_jd(jd)
    lon_rad = math.atan2(y, x) - theta
    lon_deg = (math.degrees(lon_rad) + 180.0) % 360.0 - 180.0
    return lat_deg, lon_deg, alt_km


def propagate_satellite(sat: SatelliteRecord, dt: datetime) -> StateVector:
    """Propagate a single satellite to UTC datetime `dt` via SGP4."""
    dt_utc = dt.astimezone(timezone.utc)
    jd, fr = jday(
        dt_utc.year,
        dt_utc.month,
        dt_utc.day,
        dt_utc.hour,
        dt_utc.minute,
        dt_utc.second + dt_utc.microsecond * 1e-6,
    )
    err, r, v = sat.satrec.sgp4(jd, fr)
    if err != 0:
        raise RuntimeError(f"SGP4 error code {err} for {sat.name}")
    pos = np.asarray(r, dtype=np.float64)
    vel = np.asarray(v, dtype=np.float64)
    lat, lon, alt = temi_to_geodetic(pos, jd + fr)
    return StateVector(
        name=sat.name,
        category=sat.category,
        norad_id=sat.norad_id,
        position_km=pos,
        velocity_km_s=vel,
        altitude_km=alt,
        speed_km_s=float(np.linalg.norm(vel)),
        lat_deg=lat,
        lon_deg=lon,
    )


def orbital_period_min(sat: SatelliteRecord) -> float:
    """Return Keplerian orbital period (minutes) from mean motion."""
    # satrec.no_kozai is in rad/min
    return (2.0 * math.pi) / sat.satrec.no_kozai


def circular_velocity_km_s(altitude_km: float) -> float:
    """Analytical circular orbital speed v = sqrt(mu / r) in km/s."""
    r = EARTH_RADIUS_KM + altitude_km
    return math.sqrt(MU_EARTH_KM3_S2 / r)


def foster_chan_2d_pc(
    miss_distance_km: float,
    combined_radius_km: float,
    sigma_km: float,
) -> float:
    """Simplified isotropic 2D Foster/Chan collision probability.

    Integrates a circular hard-body disk of radius `R` over a 2D isotropic
    Gaussian position uncertainty with std dev `sigma` centered at miss distance `d`.
    Uses the leading-order Chan (1997) / Foster short-encounter approximation:
        P_c = (R^2 / (2 sigma^2)) * exp(-d^2 / (2 sigma^2))
    clamped strictly to [0, 1] for physical validity when R >> sigma.
    """
    if combined_radius_km <= 0.0:
        return 0.0
    if sigma_km <= 0.0:
        return 1.0 if miss_distance_km <= combined_radius_km else 0.0
    d = max(0.0, float(miss_distance_km))
    r_c = float(combined_radius_km)
    sig2 = float(sigma_km) ** 2
    # Exact R=0 limit or leading-order series
    u = (r_c * r_c) / (2.0 * sig2)
    v = (d * d) / (2.0 * sig2)
    if v > 700.0:
        return 0.0
    # Use 1 - exp(-u) factor when u is large so Pc stays well-behaved in [0, 1]
    pc = (1.0 - math.exp(-u)) * math.exp(-v)
    return float(max(0.0, min(1.0, pc)))


def screen_conjunctions(
    catalog: Sequence[SatelliteRecord],
    epoch: datetime,
    horizon_min: float = 120.0,
    step_sec: float = 60.0,
    screening_sphere_km: float = 50.0,
    combined_radius_km: float = 0.02,
    sigma_km: float = 0.5,
) -> tuple[list[ConjunctionEvent], np.ndarray, np.ndarray]:
    """Screen all satellite pairs over [epoch, epoch + horizon_min].

    Returns:
        events: sorted list of closest approaches within `screening_sphere_km`
        times_min: 1D array of sample times in minutes
        closest_dists_km: 1D array of miss-distance history for the closest pair
    """
    n_steps = int((horizon_min * 60.0) / step_sec) + 1
    times_min = np.linspace(0.0, horizon_min, n_steps)
    n_sats = len(catalog)

    positions = np.zeros((n_steps, n_sats, 3), dtype=np.float64)
    velocities = np.zeros((n_steps, n_sats, 3), dtype=np.float64)

    for t_idx, t_m in enumerate(times_min):
        dt = epoch + timedelta(minutes=float(t_m))
        for s_idx, sat in enumerate(catalog):
            sv = propagate_satellite(sat, dt)
            positions[t_idx, s_idx] = sv.position_km
            velocities[t_idx, s_idx] = sv.velocity_km_s

    events: list[ConjunctionEvent] = []
    global_min_dist = float("inf")
    global_pair = (0, 1) if n_sats >= 2 else (0, 0)

    for i in range(n_sats):
        for j in range(i + 1, n_sats):
            diff = positions[:, i, :] - positions[:, j, :]
            dists = np.linalg.norm(diff, axis=1)
            min_idx = int(np.argmin(dists))
            min_d = float(dists[min_idx])
            if min_d < global_min_dist:
                global_min_dist = min_d
                global_pair = (i, j)
            if min_d <= screening_sphere_km:
                rel_v = float(
                    np.linalg.norm(velocities[min_idx, i, :] - velocities[min_idx, j, :])
                )
                tca_dt = epoch + timedelta(minutes=float(times_min[min_idx]))
                pc = foster_chan_2d_pc(min_d, combined_radius_km, sigma_km)
                events.append(
                    ConjunctionEvent(
                        primary=catalog[i].name,
                        secondary=catalog[j].name,
                        tca_utc=tca_dt.astimezone(timezone.utc).isoformat(),
                        tca_offset_min=float(times_min[min_idx]),
                        miss_distance_km=min_d,
                        rel_velocity_km_s=rel_v,
                        pc=pc,
                        combined_radius_km=combined_radius_km,
                        sigma_km=sigma_km,
                    )
                )

    events.sort(key=lambda e: e.miss_distance_km)
    if n_sats >= 2:
        i, j = global_pair
        closest_dists = np.linalg.norm(positions[:, i, :] - positions[:, j, :], axis=1)
    else:
        closest_dists = np.zeros_like(times_min)
    return events, times_min, closest_dists

"""
Hargreaves-Samani Reference ET
==============================
The daily Hargreaves-Samani kernel: ETo = 0.0023 Ra (Tmean + 17.8) (Tmax - Tmin)^0.5 in mm/day,
with Ra the extraterrestrial radiation from latitude and day of year (365.25 day period) in
MJ/m2/day divided by 2.45. mod_forcing/climate/refet_cimis_adj.py computes the reference ET of
every set with it (steps 5 and 10), and mod_hydrology/calsimhydro/_2b_compile_pan_evap.py the
ETo at the Gerber cells that it maps onto pan evaporation.

Dependencies
------------
numpy

Usage
-----
    from utils.hargreaves_samani import hs_eto_mm, ra_daily
    eto = hs_eto_mm(ra_daily(lat, day_of_year), tmax, tmin)     # mm/day, per day
"""
import numpy as np


def ra_daily(lat_deg: float, day_of_year) -> np.ndarray:
    """Extraterrestrial radiation Ra (MJ/m2/day) divided by 2.45, per day of year."""
    phi = np.radians(lat_deg)
    j = np.asarray(day_of_year, dtype=float)
    dr = 1 + 0.033 * np.cos(2 * np.pi * j / 365.25)
    delta = 0.409 * np.sin(2 * np.pi * j / 365.25 - 1.39)
    omega_s = np.arccos(-np.tan(phi) * np.tan(delta))
    ra_mj = (24 * 60 / np.pi) * 0.0820 * dr * (
        omega_s * np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.sin(omega_s)
    )
    return ra_mj / 2.45


def hs_eto_mm(ra: np.ndarray, tmax: np.ndarray, tmin: np.ndarray) -> np.ndarray:
    """Daily Hargreaves-Samani ETo in mm; zero when Tmax does not exceed Tmin."""
    delta_t = np.maximum(tmax - tmin, 0.0)
    tmean = (tmax + tmin) / 2.0
    return np.where(delta_t > 0, 0.0023 * ra * (tmean + 17.8) * np.sqrt(delta_t), 0.0)

"""Generate a launch-relative atmosphere and gravity map for SixDOF.

The map altitude axis is metres above the launch pad (zero at launch).
NRLMSIS expects WGS84 geodetic height in km. For now, CONFIG.ELEVATION is
approximated as WGS84 ellipsoidal height; apply the geoid correction here
when the elevation datum is known. No frame rotations are performed.

Gravity is WGS84 normal gravity (downward magnitude, m/s^2) evaluated at
fixed launch latitude using the second-order height expansion.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.constants import (
    Boltzmann,
)
import fullplot as fplt

import CONFIGURATION as CONFIG


# NRLMSIS needs a centered 81-day F10.7 average. Allow time for the entire
# observation window to become available for historical dates.
HISTORICAL_DATA_DELAY = timedelta(days=45)


def gravity_wgs84(latitude_deg, height_wgs84_m):
    """Approximate WGS84 normal gravity at geodetic height (positive down)."""
    latitude = np.deg2rad(float(latitude_deg))
    height = np.asarray(height_wgs84_m, dtype=float)

    a = 6378137.0                 # WGS84 semi-major axis [m]
    f = 1.0 / 298.257223563      # WGS84 flattening
    e2 = f * (2.0 - f)
    m = 0.00344978650684         # WGS84 rotational gravity parameter
    sin2 = np.sin(latitude) ** 2

    # Somigliana formula on the reference ellipsoid.
    g0 = 9.7803253359 * (1.0 + 0.00193185265241 * sin2) / np.sqrt(1.0 - e2 * sin2)

    # Second-order WGS84 normal-gravity continuation above the ellipsoid.
    # Appropriate as an initial scalar gravity model; a future 6-DOF inertial
    # solver should use a vector gravitational model instead.
    return g0 * (
        1.0 - 2.0 * (1.0 + f + m - 2.0 * f * sin2) * height / a
        + 3.0 * (height / a) ** 2
    )


def generate():
    try:
        import pymsis
        from pymsis import Variable
        from pymsis.utils import get_f107_ap
    except ImportError as error:
        raise RuntimeError(
            "Atmosphere map generation requires pymsis. Install it on a "
            "supported platform, or use a pre-generated ATMOSPHERE_MAPS.h5."
        ) from error

    local_time = datetime(
        CONFIG.YEAR, CONFIG.MONTH, CONFIG.DAY,
        CONFIG.HOUR, CONFIG.MINUTE, CONFIG.SECOND,
        tzinfo=ZoneInfo(CONFIG.TIMEZONE),
    )
    utc_time = local_time.astimezone(timezone.utc)
    # pymsis interprets naive datetime values as UTC.
    msis_time = utc_time.replace(tzinfo=None)

    max_altitude = float(CONFIG.ATMOSPHERE_MAX_ALTITUDE)
    resolution = float(CONFIG.ATMOSPHERE_RESOLUTION)
    if not np.isfinite([max_altitude, resolution]).all() or max_altitude <= 0 or resolution <= 0:
        raise ValueError("Atmosphere maximum altitude and resolution must be positive and finite.")
    altitude = np.arange(0.0, max_altitude, resolution)
    altitude = np.append(altitude, max_altitude)
    altitude = np.unique(altitude)

    # Axis is metres above the launch pad. Convert only when evaluating the
    # physical models. CONFIG.ELEVATION is provisionally treated as WGS84 height.
    height_wgs84 = float(CONFIG.ELEVATION) + altitude
    if not np.isfinite(height_wgs84).all() or np.any(height_wgs84 < 0.0):
        raise ValueError("Invalid geodetic heights for NRLMSIS.")
    gravity = gravity_wgs84(CONFIG.LATITUDE, height_wgs84)

    if utc_time < datetime.now(timezone.utc) - HISTORICAL_DATA_DELAY:
        # Retrieve observed historical F10.7/Ap. Capturing the values in the
        # map metadata makes the result reproducible after the download cache changes.
        try:
            f107, f107a, ap = get_f107_ap([msis_time])
        except Exception as error:
            raise RuntimeError(
                "Historical solar indices were unavailable. Check your internet "
                "connection and pymsis cache, or use an explicit assumed scenario."
            ) from error
        solar_source = "historical observations"
    else:
        # Future (and recent) launches cannot have a complete observed
        # centered 81-day solar-flux average; use the configured scenario.
        f107 = np.array([float(CONFIG.F107)])
        f107a = np.array([float(CONFIG.F107A)])
        ap = np.full((1, 7), float(CONFIG.AP))
        solar_source = "configured assumptions"

    f107 = np.asarray(f107, dtype=float).reshape(1)
    f107a = np.asarray(f107a, dtype=float).reshape(1)
    ap = np.asarray(ap, dtype=float).reshape(1, 7)
    if (not np.isfinite(f107).all() or not np.isfinite(f107a).all()
            or not np.isfinite(ap).all() or np.min([*f107, *f107a, *ap.ravel()]) < 0):
        raise ValueError("Invalid F10.7 or Ap space-weather indices.")

    print(f"Launch time (UTC): {utc_time.isoformat()}")
    print(f"Space weather: {solar_source} (F107={f107[0]:g}, F107A={f107a[0]:g}, Ap={ap[0, 0]:g})")
    print(f"Computing NRLMSIS 2.1 profile at {len(altitude)} altitudes...")

    # A single vectorized MSIS call at converted WGS84 geodetic heights [km].
    result = pymsis.calculate(
        dates=[msis_time],
        lons=[float(CONFIG.LONGITUDE)],
        lats=[float(CONFIG.LATITUDE)],
        alts=height_wgs84 / 1000.0,
        f107s=f107,
        f107as=f107a,
        aps=ap,
        version=2.1,
        geomagnetic_activity=1,  # Use daily Ap, rather than a hypothetical 3-hour history.
    )
    result = np.asarray(result, dtype=float)
    if result.size != len(altitude) * len(Variable):
        raise ValueError(f"Unexpected pymsis result shape: {result.shape}")
    result = result.reshape(len(altitude), len(Variable))

    density = result[:, Variable.MASS_DENSITY]
    temperature = result[:, Variable.TEMPERATURE]

    # Neutral species number densities (m^-3). Anomalous energetic oxygen is
    # excluded from ideal-gas thermal pressure, as it isn't in thermal equilibrium.
    species = [Variable.N2, Variable.O2, Variable.O, Variable.HE,
               Variable.H, Variable.AR, Variable.N, Variable.NO]
    number_densities = result[:, species]
    if np.isinf(number_densities).any() or (number_densities < 0).any():
        raise ValueError("NRLMSIS returned invalid species number densities.")
    number_density = np.nan_to_num(number_densities, nan=0.0).sum(axis=1)
    pressure = Boltzmann * temperature * number_density

    if (not np.isfinite(density).all() or not np.isfinite(temperature).all()
            or not np.isfinite(pressure).all() or np.any(density <= 0)
            or np.any(temperature <= 0) or np.any(pressure <= 0)):
        raise ValueError("NRLMSIS produced nonpositive or nonfinite atmosphere properties.")

    # Respect the existing SixDOF/Maps/... config path regardless of whether
    # this file is launched from its own folder or from the parent directory.
    root = Path(__file__).resolve().parent
    filename = Path(CONFIG.ATMOSPHERE_MAP)
    if not filename.is_absolute():
        filename = (root.parent if filename.parts[0] == root.name else root) / filename
    filename.parent.mkdir(parents=True, exist_ok=True)

    def atmosphere_properties(altitude):
        i = int(np.searchsorted(altitudes, altitude))
        if i >= len(altitudes) or not np.isclose(altitudes[i], altitude, rtol=1e-12, atol=1e-9):
            raise ValueError(f"Unexpected map altitude: {altitude}")
        return {
            "pressure": float(pressure[i]),
            "temperature": float(temperature[i]),
            "density": float(density[i]),
            "gravity": float(gravity[i]),
        }

    altitudes = altitude
    fplt.generate_map(
        filename,
        group=CONFIG.ATMOSPHERE_GROUP,
        axes=[fplt.Axis.values("altitude", values=altitudes, units="m")],
        outputs=["pressure", "temperature", "density", "gravity"],
        evaluate=atmosphere_properties,
        metadata={
            "model": "NRLMSIS 2.1",
            "pymsis_version": getattr(pymsis, "__version__", "unknown"),
            "launch_utc": utc_time.isoformat(),
            "latitude_geodetic_deg": float(CONFIG.LATITUDE),
            "longitude_geodetic_deg": float(CONFIG.LONGITUDE),
            "altitude_reference": "metres above launch pad (launch-relative)",
            "model_height_reference": "WGS84 geodetic ellipsoidal height, metres",
            "launch_height_wgs84_m": float(CONFIG.ELEVATION),
            "launch_height_assumption": "CONFIG.ELEVATION treated as WGS84 ellipsoidal height; geoid correction not yet applied",
            "gravity_model": "WGS84 Somigliana normal gravity with second-order altitude correction",
            "gravity_units": "m/s^2 (downward magnitude)",
            "solar_source": solar_source,
            "f107_previous_day": f107.tolist(),
            "f107a_centered_81_day": f107a.tolist(),
            "ap_indices": ap.tolist(),
            "pressure_units": "Pa",
            "temperature_units": "K",
            "density_units": "kg/m^3",
        },
        overwrite=True,
        raise_errors=True,
    )
    print(f"Wrote {filename}")
    return filename


if __name__ == "__main__":
    generate()

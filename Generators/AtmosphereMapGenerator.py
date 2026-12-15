"""Generate an NRLMSIS atmosphere map at a fixed time on a geodetic grid."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import h5py
import numpy as np
from scipy.constants import (
    Boltzmann,
)
from scipy.interpolate import interpn
from .MapData import write_map

import CONFIGURATION as CONFIG


# ---- Map Settings ---- #
MIN_ALTITUDE = 0.0
MAX_ALTITUDE = 200000.0
ALTITUDE_RESOLUTION = 100.0
LATITUDE_RESOLUTION = 0.25
LONGITUDE_RESOLUTION = 0.25

# ---- Space Weather ---- #
SPACE_WEATHER = "auto"  # "auto" or "assumed"
F107 = 150.0
F107A = 150.0
AP = 4.0
HISTORICAL_DATA_DELAY = timedelta(days=45)


def horizontal_axis(values, resolution):
    lower, upper = float(values[0]), float(values[-1])
    return np.linspace(lower, upper, max(2, int(np.ceil((upper - lower) / resolution)) + 1))


def generate():
    try:
        import pymsis
        from pymsis import Variable
        from pymsis.utils import get_f107_ap
    except ImportError as error:
        raise RuntimeError(
            "Atmosphere map generation requires pymsis. Install it on a "
            "supported platform, or use a pre-generated ATMOSPHERE_MAP.h5."
        ) from error

    local_time = datetime(
        CONFIG.YEAR, CONFIG.MONTH, CONFIG.DAY,
        CONFIG.HOUR, CONFIG.MINUTE, CONFIG.SECOND,
        tzinfo=ZoneInfo(CONFIG.TIMEZONE),
    )
    utc_time = local_time.astimezone(timezone.utc)
    # pymsis interprets naive datetime values as UTC.
    msis_time = utc_time.replace(tzinfo=None)

    if (not np.isfinite([MIN_ALTITUDE, MAX_ALTITUDE, ALTITUDE_RESOLUTION,
                         LATITUDE_RESOLUTION, LONGITUDE_RESOLUTION]).all()
            or min(ALTITUDE_RESOLUTION, LATITUDE_RESOLUTION, LONGITUDE_RESOLUTION) <= 0.0
            or MAX_ALTITUDE <= MIN_ALTITUDE):
        raise ValueError("Invalid atmosphere bounds or resolution.")

    root = Path(__file__).resolve().parents[1]
    with h5py.File(root / CONFIG.TERRAIN_MAP, "r") as file:
        terrain = file[CONFIG.TERRAIN_GROUP]
        terrain_latitude = terrain["axes/latitude"][:]
        terrain_longitude = terrain["axes/longitude"][:]
        pad_height = float(interpn(
            (terrain_latitude, terrain_longitude),
            terrain["outputs/height"][:],
            [[CONFIG.LATITUDE, CONFIG.LONGITUDE]],
        )[0])

    latitude = horizontal_axis(terrain_latitude, LATITUDE_RESOLUTION)
    longitude = horizontal_axis(terrain_longitude, LONGITUDE_RESOLUTION)
    if not MIN_ALTITUDE <= pad_height <= MAX_ALTITUDE:
        raise ValueError("Atmosphere altitude bounds do not include the pad.")

    altitude = np.unique(np.append(np.arange(MIN_ALTITUDE, MAX_ALTITUDE, ALTITUDE_RESOLUTION), MAX_ALTITUDE))
    if SPACE_WEATHER not in ("auto", "assumed"):
        raise ValueError('SPACE_WEATHER must be "auto" or "assumed".')

    if SPACE_WEATHER == "auto" and utc_time < datetime.now(timezone.utc) - HISTORICAL_DATA_DELAY:
        # Retrieve observed historical F10.7/Ap. Capturing the values in the
        # map metadata makes the result reproducible after the download cache changes.
        try:
            f107, f107a, ap = get_f107_ap([msis_time])
        except Exception as error:
            raise RuntimeError(
                "Historical solar indices were unavailable. Check your internet "
                "connection and pymsis cache, or set SPACE_WEATHER to assumed."
            ) from error
        solar_source = "historical observations"
    else:
        # Future (and recent) launches cannot have a complete observed
        # centered 81-day solar-flux average; use the configured scenario.
        f107 = np.array([float(F107)])
        f107a = np.array([float(F107A)])
        ap = np.full((1, 7), float(AP))
        solar_source = "configured assumptions"

    f107 = np.asarray(f107, dtype=float).reshape(1)
    f107a = np.asarray(f107a, dtype=float).reshape(1)
    ap = np.asarray(ap, dtype=float).reshape(1, 7)
    if (not np.isfinite(f107).all() or not np.isfinite(f107a).all()
            or not np.isfinite(ap).all() or np.min([*f107, *f107a, *ap.ravel()]) < 0):
        raise ValueError("Invalid F10.7 or Ap space-weather indices.")

    print(f"Launch time (UTC): {utc_time.isoformat()}")
    print(f"Space weather: {solar_source} (F107={f107[0]:g}, F107A={f107a[0]:g}, Ap={ap[0, 0]:g})")
    print(f"Computing NRLMSIS 2.1 grid: {len(altitude)} x {len(latitude)} x {len(longitude)}")

    # A single vectorized MSIS call at converted WGS84 geodetic heights [km].
    result = pymsis.calculate(
        dates=[msis_time],
        lons=longitude,
        lats=latitude,
        alts=altitude / 1000.0,
        f107s=f107,
        f107as=f107a,
        aps=ap,
        version=2.1,
        geomagnetic_activity=1,  # Use daily Ap, rather than a hypothetical 3-hour history.
    )
    result = np.asarray(result, dtype=float)
    shape = (1, len(longitude), len(latitude), len(altitude), len(Variable))
    if result.shape != shape:
        raise ValueError(f"Unexpected pymsis result shape: {result.shape}, expected {shape}")

    # pymsis: (time, longitude, latitude, altitude, variable).
    # HDF5: (altitude, latitude, longitude, variable).
    result = result[0].transpose(2, 1, 0, 3)
    density = result[..., Variable.MASS_DENSITY]
    temperature = result[..., Variable.TEMPERATURE]

    # Neutral species number densities (m^-3). Anomalous energetic oxygen is
    # excluded from ideal-gas thermal pressure, as it isn't in thermal equilibrium.
    species = [Variable.N2, Variable.O2, Variable.O, Variable.HE,
               Variable.H, Variable.AR, Variable.N, Variable.NO]
    number_densities = result[..., species]
    if np.isinf(number_densities).any() or (number_densities < 0).any():
        raise ValueError("NRLMSIS returned invalid species number densities.")
    number_densities = np.nan_to_num(number_densities, nan=0.0)
    number_density = number_densities.sum(axis=-1)
    pressure = Boltzmann * temperature * number_density

    if (not np.isfinite(density).all() or not np.isfinite(temperature).all()
            or not np.isfinite(pressure).all() or np.any(density <= 0)
            or np.any(temperature <= 0) or np.any(pressure <= 0)):
        raise ValueError("NRLMSIS produced nonpositive or nonfinite atmosphere properties.")

    # Frozen-vibration ideal-gas heat capacities for the species listed above.
    cv_over_k = np.array([2.5, 2.5, 1.5, 1.5, 1.5, 1.5, 1.5, 2.5])
    gamma = 1.0 + number_density / (number_densities @ cv_over_k)
    speed_of_sound = np.sqrt(gamma * pressure / density)

    # Dry-air transport approximation.
    dynamic_viscosity = (
        1.716e-5 * (temperature / 273.15)**1.5
        * (273.15 + 110.4) / (temperature + 110.4)
    )
    mean_free_path = dynamic_viscosity * np.sqrt(
        np.pi / (2.0 * density * pressure)
    )

    if any(not np.isfinite(value).all() or np.any(value <= 0.0)
           for value in (speed_of_sound, dynamic_viscosity, mean_free_path)):
        raise ValueError("Invalid atmospheric acoustic or transport properties.")

    filename = root / CONFIG.ATMOSPHERE_MAP
    write_map(
        filename,
        CONFIG.ATMOSPHERE_GROUP,
        axes=[
            ("altitude", altitude, "m"),
            ("latitude", latitude, "deg"),
            ("longitude", longitude, "deg"),
        ],
        outputs={
            "pressure": pressure,
            "temperature": temperature,
            "density": density,
            "speed_of_sound": speed_of_sound,
            "dynamic_viscosity": dynamic_viscosity,
            "mean_free_path": mean_free_path,
        },
        metadata={
            "model": "NRLMSIS 2.1",
            "pymsis_version": getattr(pymsis, "__version__", "unknown"),
            "launch_utc": utc_time.isoformat(),
            "latitude_geodetic_deg": float(CONFIG.LATITUDE),
            "longitude_geodetic_deg": float(CONFIG.LONGITUDE),
            "altitude_reference": "WGS84 ellipsoid",
            "altitude_resolution_m": ALTITUDE_RESOLUTION,
            "latitude_resolution_deg": float(latitude[1] - latitude[0]),
            "longitude_resolution_deg": float(longitude[1] - longitude[0]),
            "solar_source": solar_source,
            "f107_previous_day": f107.tolist(),
            "f107a_centered_81_day": f107a.tolist(),
            "ap_indices": ap.tolist(),
            "pressure_units": "Pa",
            "temperature_units": "K",
            "density_units": "kg/m^3",
            "speed_of_sound_units": "m/s",
            "dynamic_viscosity_units": "Pa*s",
            "mean_free_path_units": "m",
            "heat_capacity_model": "Frozen-vibration ideal neutral gas mixture",
            "viscosity_model": "Dry-air Sutherland law",
            "mean_free_path_model": "Viscosity-based kinetic theory estimate",
        },
    )
    print(f"Wrote {filename}")
    return filename


if __name__ == "__main__":
    generate()

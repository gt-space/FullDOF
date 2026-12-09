"""Generate a launch-relative atmosphere, wind and gravity map for SixDOF.

The atmosphere comes from openatm: the site climatology (radiosondes and
MERRA-2 reanalysis) in the lower atmosphere, blended into NRLMSIS 2.1 above,
with winds. CONFIG.ATMOSPHERE_CLIMATOLOGY = None uses NRLMSIS alone.

The map altitude axis is metres above the launch pad (zero at launch).
CONFIG.ELEVATION is provisionally treated as WGS84 ellipsoidal height; apply
the geoid correction here when the elevation datum is known. Winds are in the
inertial frame: east, north and up (X, Y, Z).

Gravity is WGS84 normal gravity (downward magnitude, m/s^2) evaluated at
fixed launch latitude using the second-order height expansion.

The mean atmosphere is written to group CONFIG.ATMOSPHERE_GROUP. With
CONFIG.ATMOSPHERE_REALIZATIONS = n > 0, n dispersed (Monte Carlo)
atmospheres follow in groups "<group>_0001" ... "<group>_n"; select one by
setting CONFIG.ATMOSPHERE_GROUP before the vehicle is built.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import fullplot as fplt

import CONFIGURATION as CONFIG


# NRLMSIS needs a centered 81-day F10.7 average. Allow time for the entire
# observation window to become available for historical dates.
HISTORICAL_DATA_DELAY = timedelta(days=45)

# Map outputs and the openatm table field each one comes from
OUTPUT_FIELDS = {
    "pressure": "p",
    "temperature": "T",
    "density": "rho",
    "speed_of_sound": "a",
    "dynamic_viscosity": "mu",
    "wind_east": "u",
    "wind_north": "v",
    "wind_up": "w",
}
OUTPUTS = ["pressure", "temperature", "density", "gravity", *list(OUTPUT_FIELDS)[3:]]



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



def launch_time_utc():
    local_time = datetime(
        CONFIG.YEAR, CONFIG.MONTH, CONFIG.DAY,
        CONFIG.HOUR, CONFIG.MINUTE, CONFIG.SECOND,
        tzinfo=ZoneInfo(CONFIG.TIMEZONE),
    )
    return local_time.astimezone(timezone.utc)



def space_weather(utc_time, SpaceWeather):
    """Observed F10.7/Ap for historical dates, the configured scenario otherwise."""
    if utc_time < datetime.now(timezone.utc) - HISTORICAL_DATA_DELAY:
        # Capturing the values in the map metadata makes the result
        # reproducible after the download cache changes.
        try:
            weather = SpaceWeather.from_date(utc_time)
        except Exception as error:
            raise RuntimeError(
                "Historical solar indices were unavailable. Check your internet "
                "connection and pymsis cache, or use an explicit assumed scenario."
            ) from error
        source = "historical observations"
    else:
        # Future (and recent) launches cannot have a complete observed
        # centered 81-day solar-flux average; use the configured scenario.
        weather = SpaceWeather(float(CONFIG.F107), float(CONFIG.F107A), float(CONFIG.AP))
        source = "configured assumptions"

    indices = np.array([weather.f107, weather.f107a, *weather.ap_array()])
    if not np.isfinite(indices).all() or indices.min() < 0:
        raise ValueError("Invalid F10.7 or Ap space-weather indices.")
    return weather, source



def map_filename():
    # Respect the existing SixDOF/Maps/... config path regardless of whether
    # this file is launched from its own folder or from the parent directory.
    root = Path(__file__).resolve().parent
    filename = Path(CONFIG.ATMOSPHERE_MAP)
    if not filename.is_absolute():
        filename = (root.parent if filename.parts[0] == root.name else root) / filename
    filename.parent.mkdir(parents=True, exist_ok=True)
    return filename



def map_values(table):
    """Launch-relative altitudes [m] and every map output from an openatm AtmosphereTable."""
    columns = table.as_dict()
    altitude = columns["alt"] - float(CONFIG.ELEVATION)

    # The table starts at the pad; drop anything below it.
    keep = altitude >= 0.0
    altitude = altitude[keep]
    values = {output: columns[field][keep] for output, field in OUTPUT_FIELDS.items()}
    values["gravity"] = gravity_wgs84(CONFIG.LATITUDE, float(CONFIG.ELEVATION) + altitude)

    for name, value in values.items():
        if not np.isfinite(value).all():
            raise ValueError(f"openatm produced nonfinite {name} values.")
    for name in ("pressure", "temperature", "density", "speed_of_sound", "dynamic_viscosity"):
        if np.any(values[name] <= 0):
            raise ValueError(f"openatm produced nonpositive {name} values.")
    return altitude, values



def write_group(filename, group, altitude, values, metadata):
    index = {float(a): i for i, a in enumerate(altitude)}

    def atmosphere_properties(altitude):
        i = index.get(float(altitude))
        if i is None:
            raise ValueError(f"Unexpected map altitude: {altitude}")
        return {name: float(values[name][i]) for name in OUTPUTS}

    fplt.generate_map(
        filename,
        group=group,
        axes=[fplt.Axis.values("altitude", values=altitude, units="m")],
        outputs=OUTPUTS,
        evaluate=atmosphere_properties,
        metadata=metadata,
        overwrite=True,
        raise_errors=True,
    )



def generate():
    try:
        import openatm
        from openatm import Atmosphere, Site, SpaceWeather
    except ImportError as error:
        raise RuntimeError(
            "Atmosphere map generation requires openatm (python3 -m pip install openatm), "
            "or use a pre-generated ATMOSPHERE_MAPS.h5."
        ) from error

    utc_time = launch_time_utc()

    max_altitude = float(CONFIG.ATMOSPHERE_MAX_ALTITUDE)
    resolution = float(CONFIG.ATMOSPHERE_RESOLUTION)
    if not np.isfinite([max_altitude, resolution]).all() or max_altitude <= 0 or resolution <= 0:
        raise ValueError("Atmosphere maximum altitude and resolution must be positive and finite.")
    if float(CONFIG.ELEVATION) < 0.0:
        raise ValueError("Invalid geodetic heights for NRLMSIS.")

    weather, solar_source = space_weather(utc_time, SpaceWeather)

    site = Site(
        "launch site",
        float(CONFIG.LATITUDE),
        float(CONFIG.LONGITUDE),
        float(CONFIG.ELEVATION),
        z0_m=float(CONFIG.ATMOSPHERE_ROUGHNESS),
    )
    atmosphere = Atmosphere(
        site,
        utc_time,
        space_weather=weather,
        climatology=CONFIG.ATMOSPHERE_CLIMATOLOGY,
        top_km=(float(CONFIG.ELEVATION) + max_altitude) / 1000.0,
    )

    print(f"Launch time (UTC): {utc_time.isoformat()}")
    print(f"Space weather: {solar_source} (F107={weather.f107:g}, F107A={weather.f107a:g}, Ap={weather.ap_array()[0]:g})")
    print(f"Atmosphere: openatm {openatm.__version__}, climatology {CONFIG.ATMOSPHERE_CLIMATOLOGY}")

    filename = map_filename()
    metadata = {
        "model": f"openatm {openatm.__version__}",
        "climatology": CONFIG.ATMOSPHERE_CLIMATOLOGY,
        "launch_utc": utc_time.isoformat(),
        "latitude_geodetic_deg": float(CONFIG.LATITUDE),
        "longitude_geodetic_deg": float(CONFIG.LONGITUDE),
        "altitude_reference": "metres above launch pad (launch-relative)",
        "model_height_reference": "WGS84 geodetic ellipsoidal height, metres",
        "launch_height_wgs84_m": float(CONFIG.ELEVATION),
        "launch_height_assumption": "CONFIG.ELEVATION treated as WGS84 ellipsoidal height; geoid correction not yet applied",
        "gravity_model": "WGS84 Somigliana normal gravity with second-order altitude correction",
        "gravity_units": "m/s^2 (downward magnitude)",
        "wind_frame": "inertial east, north, up (X, Y, Z)",
        "solar_source": solar_source,
        "pressure_units": "Pa",
        "temperature_units": "K",
        "density_units": "kg/m^3",
        "speed_of_sound_units": "m/s",
        "dynamic_viscosity_units": "Pa*s",
        "wind_units": "m/s",
    }

    # ---- Mean Atmosphere ---- #
    mean = atmosphere.mean_profile()
    altitude, values = map_values(atmosphere.mean_table(dz=resolution))
    print(f"Writing the mean atmosphere at {len(altitude)} altitudes...")
    write_group(filename, CONFIG.ATMOSPHERE_GROUP, altitude, values, {
        **metadata,
        "source": mean.meta.get("source"),
        "realization_seed": None,
        "f107_previous_day": weather.f107,
        "f107a_centered_81_day": weather.f107a,
        "ap_indices": [float(ap) for ap in weather.ap_array()],
    })

    # ---- Dispersed Atmospheres ---- #
    realizations = int(CONFIG.ATMOSPHERE_REALIZATIONS)
    for number, realization in enumerate(atmosphere.realizations(realizations, seed=CONFIG.ATMOSPHERE_SEED), start=1):
        group = f"{CONFIG.ATMOSPHERE_GROUP}_{number:04d}"
        altitude, values = map_values(realization.table(dz=resolution))
        dispersed = realization.space_weather
        write_group(filename, group, altitude, values, {
            **metadata,
            "source": mean.meta.get("source"),
            "realization_seed": int(realization.seed),
            "master_seed": int(CONFIG.ATMOSPHERE_SEED),
            "f107_previous_day": dispersed.f107,
            "f107a_centered_81_day": dispersed.f107a,
            "ap_indices": [float(ap) for ap in dispersed.ap_array()],
        })
        print(f"Wrote dispersed atmosphere {number}/{realizations} to group {group}")

    print(f"Wrote {filename}")
    return filename



if __name__ == "__main__":
    generate()

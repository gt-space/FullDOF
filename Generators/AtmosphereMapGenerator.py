"""Generate the openatm atmosphere and wind map over the pad: the mean plus dispersed realizations."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import h5py
import numpy as np
from scipy.interpolate import interpn

import CONFIGURATION as CONFIG
from .MapData import write_maps


# ---- Map Settings ---- #
MAX_ALTITUDE = 200000.0
ALTITUDE_RESOLUTION = 100.0
BELOW_PAD_MARGIN = 100.0
ROUGHNESS_LENGTH = 0.0005  # only used without a climatology

# ---- Space Weather ---- #
SPACE_WEATHER = "auto"  # "auto" or "assumed"
F107 = 150.0
F107A = 150.0
AP = 4.0
HISTORICAL_DATA_DELAY = timedelta(days=45)

# Map output: openatm field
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
POSITIVE_OUTPUTS = ("pressure", "temperature", "density", "speed_of_sound", "dynamic_viscosity")



def launch_time_utc():
    local_time = datetime(
        CONFIG.YEAR, CONFIG.MONTH, CONFIG.DAY,
        CONFIG.HOUR, CONFIG.MINUTE, CONFIG.SECOND,
        tzinfo=ZoneInfo(CONFIG.TIMEZONE),
    )
    return local_time.astimezone(timezone.utc)



def space_weather(utc_time, SpaceWeather):
    if SPACE_WEATHER not in ("auto", "assumed"):
        raise ValueError('SPACE_WEATHER must be "auto" or "assumed".')

    if SPACE_WEATHER == "auto" and utc_time < datetime.now(timezone.utc) - HISTORICAL_DATA_DELAY:
        try:
            weather = SpaceWeather.from_date(utc_time)
        except Exception as error:
            raise RuntimeError(
                "Historical solar indices were unavailable. Check your internet "
                'connection and pymsis cache, or set SPACE_WEATHER = "assumed".'
            ) from error
        source = "historical observations"
    else:
        # Future (and recent) launches cannot have a complete observed
        # centered 81-day solar-flux average; use the configured scenario.
        weather = SpaceWeather(float(F107), float(F107A), float(AP))
        source = "configured assumptions"

    indices = np.array([weather.f107, weather.f107a, *weather.ap_array()], dtype=float)
    if not np.isfinite(indices).all() or indices.min() < 0:
        raise ValueError("Invalid F10.7 or Ap space-weather indices.")
    return weather, source



def terrain_heights():
    root = Path(__file__).resolve().parents[1]
    with h5py.File(root / CONFIG.TERRAIN_MAP, "r") as file:
        terrain = file[CONFIG.TERRAIN_GROUP]
        height = terrain["outputs/height"][:]
        pad_height = float(interpn(
            (terrain["axes/latitude"][:], terrain["axes/longitude"][:]),
            height,
            [[CONFIG.LATITUDE, CONFIG.LONGITUDE]],
        )[0])
    return pad_height, float(np.min(height))



def column(table, geoid, floor):
    columns = table.as_dict()
    altitude = columns["alt"] + geoid
    values = {output: np.asarray(columns[field], dtype=float) for output, field in OUTPUT_FIELDS.items()}

    # Hold the surface values below the pad
    if floor < altitude[0]:
        altitude = np.insert(altitude, 0, floor)
        values = {name: np.insert(value, 0, value[0]) for name, value in values.items()}

    for name, value in values.items():
        if not np.isfinite(value).all():
            raise ValueError(f"openatm produced nonfinite {name} values.")
    for name in POSITIVE_OUTPUTS:
        if np.any(values[name] <= 0.0):
            raise ValueError(f"openatm produced nonpositive {name} values.")
    return altitude, values



def generate():
    try:
        import openatm
        from openatm import Atmosphere, Site, SpaceWeather
    except ImportError as error:
        raise RuntimeError(
            "Atmosphere map generation requires openatm "
            "(python -m pip install -e path/to/openatm), or use a pre-generated ATMOSPHERE_MAP.h5."
        ) from error
    from .TerrainMapGenerator import geoid_height

    realizations = int(CONFIG.ATMOSPHERE_REALIZATIONS)
    if realizations < 0:
        raise ValueError("ATMOSPHERE_REALIZATIONS must be nonnegative.")
    if not np.isfinite([MAX_ALTITUDE, ALTITUDE_RESOLUTION]).all() or min(MAX_ALTITUDE, ALTITUDE_RESOLUTION) <= 0.0:
        raise ValueError("Invalid atmosphere top or resolution.")

    utc_time = launch_time_utc()
    weather, solar_source = space_weather(utc_time, SpaceWeather)

    pad_height, lowest_terrain = terrain_heights()
    geoid = float(geoid_height([CONFIG.LATITUDE], [CONFIG.LONGITUDE])[0, 0])
    floor = lowest_terrain - BELOW_PAD_MARGIN

    site = Site(
        "launch pad",
        float(CONFIG.LATITUDE),
        float(CONFIG.LONGITUDE),
        pad_height - geoid,  # height above mean sea level
        z0_m=ROUGHNESS_LENGTH,
    )
    atmosphere = Atmosphere(
        site,
        utc_time.replace(tzinfo=None).isoformat(),
        space_weather=weather,
        climatology=CONFIG.ATMOSPHERE_CLIMATOLOGY,
        top_km=(MAX_ALTITUDE - geoid) / 1000.0,
        dz_m=ALTITUDE_RESOLUTION,
    )

    print(f"Launch time (UTC): {utc_time.isoformat()}")
    print(f"Space weather: {solar_source} (F107={weather.f107:g}, F107A={weather.f107a:g}, Ap={weather.ap_array()[0]:g})")
    print(f"Atmosphere: openatm {openatm.__version__}, climatology {CONFIG.ATMOSPHERE_CLIMATOLOGY}")
    print(f"Pad: {pad_height:.1f} m ellipsoidal, geoid {geoid:+.2f} m, held down to {floor:.1f} m")

    metadata = {
        "model": f"openatm {openatm.__version__}",
        "climatology": CONFIG.ATMOSPHERE_CLIMATOLOGY,
        "launch_utc": utc_time.isoformat(),
        "latitude_geodetic_deg": float(CONFIG.LATITUDE),
        "longitude_geodetic_deg": float(CONFIG.LONGITUDE),
        "altitude_reference": "WGS84 ellipsoid",
        "pad_height_m": pad_height,
        "geoid_height_m": geoid,
        "below_pad": f"surface values held down to {floor:.1f} m",
        "altitude_resolution_m": ALTITUDE_RESOLUTION,
        "roughness_length_m": ROUGHNESS_LENGTH if CONFIG.ATMOSPHERE_CLIMATOLOGY is None else None,
        "wind_frame": "east, north, up (launch frame X, Y, Z)",
        "solar_source": solar_source,
        "pressure_units": "Pa",
        "temperature_units": "K",
        "density_units": "kg/m^3",
        "speed_of_sound_units": "m/s",
        "dynamic_viscosity_units": "Pa*s",
        "wind_units": "m/s",
    }

    def space_weather_metadata(sw):
        return {
            "f107_previous_day": float(sw.f107),
            "f107a_centered_81_day": float(sw.f107a),
            "ap_indices": [float(ap) for ap in sw.ap_array()],
        }

    # ---- Mean Atmosphere ---- #
    altitude, values = column(atmosphere.mean_table(dz=ALTITUDE_RESOLUTION), geoid, floor)
    axes = [("altitude", altitude, "m")]
    maps = {
        CONFIG.ATMOSPHERE_GROUP: (axes, values, {
            **metadata,
            **space_weather_metadata(weather),
            "realization": 0,
            "realizations": realizations,
            "master_seed": int(CONFIG.ATMOSPHERE_SEED),
        }),
    }

    # ---- Dispersed Atmospheres ---- #
    seeds = atmosphere.realizations(realizations, seed=int(CONFIG.ATMOSPHERE_SEED))
    for number, realization in enumerate(seeds, start=1):
        dispersed_altitude, values = column(realization.table(dz=ALTITUDE_RESOLUTION), geoid, floor)
        if not np.array_equal(dispersed_altitude, altitude):
            raise ValueError(f"Realization {number} has a different altitude grid from the mean.")
        maps[f"{CONFIG.ATMOSPHERE_GROUP}_{number:04d}"] = (axes, values, {
            **metadata,
            **space_weather_metadata(realization.space_weather),
            "realization": number,
            "realization_seed": int(realization.seed),
            "master_seed": int(CONFIG.ATMOSPHERE_SEED),
        })
    print(f"Built the mean and {realizations} dispersed atmospheres on {len(altitude)} altitudes")

    # Drop realizations left over from an earlier, larger map
    prefix = f"{CONFIG.ATMOSPHERE_GROUP}_"
    filename = Path(__file__).resolve().parents[1] / CONFIG.ATMOSPHERE_MAP
    write_maps(
        filename,
        maps,
        drop=lambda name: name.startswith(prefix) and name[len(prefix):].isdigit(),
    )
    print(f"Wrote {filename}")
    return filename


if __name__ == "__main__":
    generate()

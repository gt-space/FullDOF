"""Generate the openatm atmosphere map and wind map on a geodetic grid: the mean plus dispersed realizations of each."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import h5py
import numpy as np
from scipy.interpolate import interpn

import CONFIGURATION as CONFIG
from .MapData import write_maps


# ---- Map Settings ---- #
MIN_ALTITUDE = 0.0
MAX_ALTITUDE = 200000.0
ALTITUDE_RESOLUTION = 100.0
LATITUDE_RESOLUTION = 1.0   # finer grids multiply the map's size and each Monte Carlo worker's memory
LONGITUDE_RESOLUTION = 1.0

# ---- Space Weather ---- #
SPACE_WEATHER = "auto"  # "auto" or "assumed"
F107 = 150.0
F107A = 150.0
AP = 4.0
HISTORICAL_DATA_DELAY = timedelta(days=45)

ATMOSPHERE_OUTPUTS = ("pressure", "temperature", "density", "speed_of_sound", "dynamic_viscosity")
WIND_OUTPUTS = ("wind_east", "wind_north", "wind_up")
WIND_PRECISION = 1.0 / 128.0  # m/s; rounding nearly halves the file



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



def terrain_region():
    root = Path(__file__).resolve().parents[1]
    with h5py.File(root / CONFIG.TERRAIN_MAP, "r") as file:
        terrain = file[CONFIG.TERRAIN_GROUP]
        latitude = terrain["axes/latitude"][:]
        longitude = terrain["axes/longitude"][:]
        pad_height = float(interpn(
            (latitude, longitude),
            terrain["outputs/height"][:],
            [[CONFIG.LATITUDE, CONFIG.LONGITUDE]],
        )[0])
    return latitude, longitude, pad_height



def horizontal_axis(values, pad, resolution):
    """Grid over the terrain map, with the pad exactly on a node."""
    def span(lower, upper):
        return np.linspace(lower, upper, max(2, int(np.ceil((upper - lower) / resolution)) + 1))

    return np.concatenate([span(float(values[0]), pad), span(pad, float(values[-1]))[1:]])



def map_outputs(atmosphere, names):
    outputs = {}
    for name in names:
        values = getattr(atmosphere, name)
        if not np.isfinite(values).all() or (name in ATMOSPHERE_OUTPUTS and np.any(values <= 0.0)):
            raise ValueError(f"openatm produced invalid {name} values.")
        if name in WIND_OUTPUTS:
            values = np.round(values / WIND_PRECISION) * WIND_PRECISION
        outputs[name] = values.astype(np.float32)  # single precision compresses to half the size
    return outputs



def generate():
    try:
        import openatm
        from openatm import Atmosphere, Site, SpaceWeather
    except ImportError as error:
        raise RuntimeError(
            "Atmosphere map generation requires openatm (python -m pip install openatm), "
            "or use the pre-generated ATMOSPHERE_MAP.h5 and WIND_MAP.h5."
        ) from error
    from .TerrainMapGenerator import geoid_height

    # filename, group, outputs, realizations
    products = [
        (CONFIG.ATMOSPHERE_MAP, CONFIG.ATMOSPHERE_GROUP, ATMOSPHERE_OUTPUTS, int(CONFIG.ATMOSPHERE_REALIZATIONS)),
        (CONFIG.WIND_MAP, CONFIG.WIND_GROUP, WIND_OUTPUTS, int(CONFIG.WIND_REALIZATIONS)),
    ]
    if min(realizations for *_, realizations in products) < 0:
        raise ValueError("ATMOSPHERE_REALIZATIONS and WIND_REALIZATIONS must be nonnegative.")
    if min(ALTITUDE_RESOLUTION, LATITUDE_RESOLUTION, LONGITUDE_RESOLUTION) <= 0.0 or MAX_ALTITUDE <= MIN_ALTITUDE:
        raise ValueError("Invalid atmosphere bounds or resolution.")

    utc_time = launch_time_utc()
    weather, solar_source = space_weather(utc_time, SpaceWeather)

    terrain_latitude, terrain_longitude, pad_height = terrain_region()
    geoid = float(geoid_height([CONFIG.LATITUDE], [CONFIG.LONGITUDE])[0, 0])

    altitude = np.unique(np.append(np.arange(MIN_ALTITUDE, MAX_ALTITUDE, ALTITUDE_RESOLUTION), MAX_ALTITUDE))
    latitude = horizontal_axis(terrain_latitude, float(CONFIG.LATITUDE), LATITUDE_RESOLUTION)
    longitude = horizontal_axis(terrain_longitude, float(CONFIG.LONGITUDE), LONGITUDE_RESOLUTION)

    pad = Site(
        "launch pad",
        float(CONFIG.LATITUDE),
        float(CONFIG.LONGITUDE),
        pad_height - geoid,  # height above mean sea level
    )

    # openatm uses the climatology of the launch site closest to the pad
    def atmosphere(realization=None):
        return Atmosphere(
            altitude - geoid,
            latitude,
            longitude,
            utc_time,
            realization,
            space_weather=weather,
            site=pad,
            top_km=(MAX_ALTITUDE - geoid) / 1000.0,
        )

    mean = atmosphere()

    print(f"Launch time (UTC): {utc_time.isoformat()}")
    print(f"Space weather: {solar_source} (F107={weather.f107:g}, F107A={weather.f107a:g}, Ap={weather.ap_array()[0]:g})")
    print(f"Atmosphere: openatm {openatm.__version__}, climatology {mean.climatology}")
    print(f"Pad: {pad_height:.1f} m ellipsoidal, geoid {geoid:+.2f} m")
    print(f"Grid: {len(altitude)} x {len(latitude)} x {len(longitude)}, mean, {CONFIG.ATMOSPHERE_REALIZATIONS} atmospheres and {CONFIG.WIND_REALIZATIONS} winds")

    metadata = {
        "model": f"openatm {openatm.__version__}",
        "climatology": mean.climatology,
        "launch_utc": utc_time.isoformat(),
        "latitude_geodetic_deg": float(CONFIG.LATITUDE),
        "longitude_geodetic_deg": float(CONFIG.LONGITUDE),
        "altitude_reference": "WGS84 ellipsoid",
        "pad_height_m": pad_height,
        "geoid_height_m": geoid,
        "below_pad": "surface values held",
        "altitude_resolution_m": ALTITUDE_RESOLUTION,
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

    axes = [
        ("altitude", altitude, "m"),
        ("latitude", latitude, "deg"),
        ("longitude", longitude, "deg"),
    ]
    # Atmosphere i and wind i share a seed, so together they are one consistent day
    seeds = np.random.SeedSequence(int(CONFIG.ATMOSPHERE_SEED)).generate_state(max(count for *_, count in products))

    maps = {filename: {} for filename, *_ in products}
    for number, seed in enumerate([None, *(int(seed) for seed in seeds)]):
        result = mean if number == 0 else atmosphere(seed)
        for filename, group, names, realizations in products:
            if number > realizations:
                continue
            maps[filename][group if number == 0 else f"{group}_{number:04d}"] = (axes, map_outputs(result, names), {
                **metadata,
                **space_weather_metadata(result.space_weather),
                "realization": number,
                "realizations": realizations,
                "realization_seed": seed,
                "master_seed": int(CONFIG.ATMOSPHERE_SEED),
            })

    root = Path(__file__).resolve().parents[1]
    for filename, group, *_ in products:
        # Drop realizations left over from an earlier, larger map
        prefix = f"{group}_"
        write_maps(
            root / filename,
            maps[filename],
            drop=lambda name: name.startswith(prefix) and name[len(prefix):].isdigit(),
        )
        print(f"Wrote {root / filename}")
    return [root / filename for filename, *_ in products]


if __name__ == "__main__":
    generate()

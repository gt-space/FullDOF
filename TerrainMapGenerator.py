"""Generate a terrain map of ground height around the launch site.

Elevation: Copernicus GLO-30 DEM (1 arcsec, heights above the EGM2008 geoid).
Geoid: EGM2008 (PROJ grid us_nga_egm08_25), downloaded automatically the first time.
Output: ground height above the WGS84 ellipsoid on a (latitude, longitude) grid,
plus exact pad values in the map metadata.

Self-contained: does not import Environment (its __init__ loads the maps).
Run from the repository root:  python TerrainMapGenerator.py
"""

import datetime
import json
import math
import os
import urllib.request

import h5py
import numpy as np
import rasterio
from rasterio.windows import Window
from pyproj import Transformer
from pyproj.datadir import get_user_data_dir

import CONFIGURATION as CONFIG


# ---- Output File and Group ---- #
FILENAME = CONFIG.TERRAIN_MAP
GROUP = CONFIG.TERRAIN_GROUP

# ---- Map Settings ---- #
HALF_WIDTH = 80000.0       # Box half-width around the pad [m]
RESOLUTION = 15            # Map grid spacing [arcsec], a whole number of 1 arcsec DEM pixels

# ---- Copernicus GLO-30 Tiles (public AWS bucket, 1 deg x 1 deg, named by south-west corner) ---- #
DEM_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"
DEM_PIXEL = 1.0 / 3600.0   # [deg]

# ---- EGM2008 Geoid Grid (PROJ CDN, 2.5 arcmin, global) ---- #
GEOID_GRID = "us_nga_egm08_25.tif"
GEOID_URL = f"https://cdn.proj.org/{GEOID_GRID}"

# ---- WGS84 ---- #
SEMI_MAJOR_AXIS = 6378137.0
FLATTENING = 1.0 / 298.257223563
ECCENTRICITY_SQUARED = FLATTENING * (2.0 - FLATTENING)




# ---- Map Box ---- #
def map_box(latitude_deg, longitude_deg, half_width):
    """South, north, west, east edges [deg] of a box +/- half_width [m] around a point,
    snapped outward to multiples of RESOLUTION so it holds whole averaging blocks."""
    latitude = math.radians(latitude_deg)
    w = 1.0 - ECCENTRICITY_SQUARED * math.sin(latitude)**2

    M = SEMI_MAJOR_AXIS * (1.0 - ECCENTRICITY_SQUARED) / w**1.5    # North-south radius of curvature
    N = SEMI_MAJOR_AXIS / math.sqrt(w)                              # East-west radius of curvature

    d_lat = math.degrees(half_width / M)
    d_lon = math.degrees(half_width / (N * math.cos(latitude)))

    step = RESOLUTION / 3600.0
    return (
        math.floor((latitude_deg - d_lat) / step) * step,
        math.ceil((latitude_deg + d_lat) / step) * step,
        math.floor((longitude_deg - d_lon) / step) * step,
        math.ceil((longitude_deg + d_lon) / step) * step,
    )


# ---- DEM Tiles ---- #
def tile_urls(south, north, west, east):
    """URLs of every 1 deg x 1 deg Copernicus tile that may hold pixels inside the box.
    Padded by one pixel because pixel centres sit on whole degrees at tile edges."""
    urls = []

    for lat in range(math.floor(south - DEM_PIXEL), math.floor(north) + 1):
        for lon in range(math.floor(west - DEM_PIXEL), math.floor(east) + 1):
            ns = f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}"
            ew = f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}"
            name = f"Copernicus_DSM_COG_10_{ns}_00_{ew}_00_DEM"
            urls.append(DEM_URL.format(name=name))

    return urls


def read_dem(south, north, west, east):
    """Heights above the EGM2008 geoid [m] over the box, on the DEM's own 1 arcsec pixel grid.
    Returns heights (rows south -> north) and pixel-centre latitude/longitude [deg]."""
    heights = None

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):   # Skip slow S3 directory listing
        for url in tile_urls(south, north, west, east):
            with rasterio.open(url) as dataset:

                if not np.allclose(dataset.res, (DEM_PIXEL, DEM_PIXEL)):
                    raise ValueError(f"Unexpected DEM pixel size {dataset.res} in {url}")

                # Centre of the tile's top-left pixel
                top = dataset.transform.f + 0.5 * dataset.transform.e
                left = dataset.transform.c + 0.5 * dataset.transform.a

                if heights is None:
                    # Box grid: first pixel centre at or past the south/west edge
                    lat0 = top + math.ceil((south - top) / DEM_PIXEL - 1e-6) * DEM_PIXEL
                    lon0 = left + math.ceil((west - left) / DEM_PIXEL - 1e-6) * DEM_PIXEL
                    n_lat = round((north - south) / DEM_PIXEL)
                    n_lon = round((east - west) / DEM_PIXEL)
                    heights = np.full((n_lat, n_lon), np.nan, dtype=np.float32)

                # Box row of the tile's top pixel, box column of its left pixel
                k_top = round((top - lat0) / DEM_PIXEL)
                j_left = round((left - lon0) / DEM_PIXEL)

                # Box rows/columns this tile covers
                k0, k1 = max(k_top - dataset.height + 1, 0), min(k_top, n_lat - 1)
                j0, j1 = max(j_left, 0), min(j_left + dataset.width - 1, n_lon - 1)

                if k0 > k1 or j0 > j1:
                    continue    # Tile does not overlap the box

                window = Window(
                    col_off=j0 - j_left,
                    row_off=k_top - k1,
                    width=j1 - j0 + 1,
                    height=k1 - k0 + 1,
                )
                block = dataset.read(1, window=window).astype(np.float32)

                if dataset.nodata is not None:
                    block[block == dataset.nodata] = np.nan

                heights[k0:k1 + 1, j0:j1 + 1] = block[::-1]    # Tile rows run north -> south

    if heights is None or not np.isfinite(heights).all():
        raise ValueError("DEM has gaps inside the map box")

    latitude = lat0 + np.arange(n_lat) * DEM_PIXEL
    longitude = lon0 + np.arange(n_lon) * DEM_PIXEL

    return heights, latitude, longitude


def interpolate_dem(heights, latitude, longitude, lat, lon):
    """Bilinear interpolation of DEM heights [m] at one point, at full 1 arcsec resolution."""
    i = int(np.searchsorted(latitude, lat)) - 1
    j = int(np.searchsorted(longitude, lon)) - 1

    if not (0 <= i < len(latitude) - 1 and 0 <= j < len(longitude) - 1):
        raise ValueError("Point is outside the DEM box")

    t = (lat - latitude[i]) / (latitude[i + 1] - latitude[i])
    u = (lon - longitude[j]) / (longitude[j + 1] - longitude[j])

    return float(
        (1.0 - t) * (1.0 - u) * heights[i, j]
        + (1.0 - t) * u * heights[i, j + 1]
        + t * (1.0 - u) * heights[i + 1, j]
        + t * u * heights[i + 1, j + 1]
    )


# ---- Block Average ---- #
def block_average(heights, latitude, longitude):
    """Average B x B blocks of DEM pixels down to the map grid (B = RESOLUTION pixels).
    Returns block-mean heights [m] and block-centre latitude/longitude [deg]."""
    B = round(RESOLUTION / 3600.0 / DEM_PIXEL)
    n_lat, n_lon = heights.shape[0] // B, heights.shape[1] // B

    if heights.shape != (n_lat * B, n_lon * B):
        raise ValueError(f"DEM shape {heights.shape} is not a whole number of {B} x {B} blocks")

    averaged = heights.reshape(n_lat, B, n_lon, B).mean(axis=(1, 3), dtype=np.float64)
    block_latitude = latitude.reshape(n_lat, B).mean(axis=1)
    block_longitude = longitude.reshape(n_lon, B).mean(axis=1)

    return averaged, block_latitude, block_longitude


# ---- Geoid ---- #
def ensure_geoid_grid():
    """Download the EGM2008 geoid grid into PROJ's user folder if it is not there yet (one time)."""
    path = os.path.join(get_user_data_dir(create=True), GEOID_GRID)

    if not os.path.exists(path):
        print(f"Downloading {GEOID_GRID} (one time)...", flush=True)
        partial = path + ".part"
        urllib.request.urlretrieve(GEOID_URL, partial)
        os.replace(partial, path)    # Only a complete download gets the real name

    return path


def geoid_height(latitude, longitude):
    """EGM2008 geoid height N [m] above the WGS84 ellipsoid on a latitude x longitude grid.
    Ellipsoidal height = height above sea level + N."""
    ensure_geoid_grid()

    transformer = Transformer.from_crs(
        "EPSG:4326+3855",        # WGS84 latitude/longitude + EGM2008 (sea-level) height
        "EPSG:4979",             # WGS84 latitude/longitude/ellipsoidal height
        always_xy=True,          # Arguments in (longitude, latitude) order
        only_best=True,          # Error instead of silently skipping the geoid
    )

    lon, lat = np.meshgrid(longitude, latitude)
    _, _, N = transformer.transform(lon, lat, np.zeros_like(lon))
    N = np.asarray(N, dtype=float)

    bad = ~np.isfinite(N)

    if bad.any() or np.all(N == 0.0):
        raise ValueError(
            f"Geoid heights invalid: {bad.sum()} of {N.size} non-finite, all zero = {np.all(N == 0.0)}. "
            "The EGM2008 grid was probably not applied."
        )

    return N


# ---- Write Map ---- #
def write_map(filename, group, axes, outputs, metadata):
    """Write a rectangular-grid map in one shot, in the same layout as fullplot.generate_map
    (readable by fullflow Map.from_hdf5). axes: list of (name, values, units); outputs: {name: array}.
    Writes a temporary file and renames it at the end, so a failed run never leaves a partial map."""
    shape = tuple(len(values) for _, values, _ in axes)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    temporary = filename + ".tmp"

    with h5py.File(temporary, "w") as file:
        file.attrs["fullplot_format"] = "fullplot-hdf5"
        file.attrs["fullplot_schema_version"] = 1
        file.attrs["map_schema"] = "rectangular-grid-map-v1"
        file.attrs["created_utc"] = now
        file.attrs["updated_utc"] = now

        map_group = file.create_group(group)
        map_group.attrs["kind"] = "map"
        map_group.attrs["name"] = group
        map_group.attrs["map_format"] = "rectangular-grid-map-v1"
        map_group.attrs["created_utc"] = now
        map_group.attrs["axis_order"] = json.dumps([name for name, _, _ in axes])
        map_group.attrs["output_names"] = json.dumps(list(outputs))
        map_group.attrs["constants"] = json.dumps({})
        map_group.attrs["metadata"] = json.dumps(metadata)

        for name, values, units in axes:
            dataset = map_group.create_dataset(f"axes/{name}", data=np.asarray(values, dtype=float))
            dataset.attrs["name"] = name
            dataset.attrs["units"] = units
            dataset.attrs["spacing"] = "values"

        for name, values in outputs.items():
            values = np.asarray(values, dtype=float)

            if values.shape != shape or not np.isfinite(values).all():
                raise ValueError(f"Output '{name}' must be finite with shape {shape}, got {values.shape}")

            map_group.create_dataset(f"outputs/{name}", data=values, compression="gzip", shuffle=True)

        map_group.create_dataset("status/success", data=np.ones(shape, dtype=bool), compression="gzip")

    os.replace(temporary, filename)




# ---- Generate Map ---- #
def generate():
    pad_lat = float(CONFIG.LATITUDE)
    pad_lon = float(CONFIG.LONGITUDE)

    # Box and DEM
    south, north, west, east = map_box(pad_lat, pad_lon, HALF_WIDTH)
    print(f"Map box [deg]: lat {south:.6f} to {north:.6f}, lon {west:.6f} to {east:.6f}", flush=True)
    print("Reading Copernicus GLO-30 tiles...", flush=True)
    dem, dem_lat, dem_lon = read_dem(south, north, west, east)

    # Map grid: block means above sea level -> above the WGS84 ellipsoid
    grid, grid_lat, grid_lon = block_average(dem, dem_lat, dem_lon)
    geoid = geoid_height(grid_lat, grid_lon)
    ground = grid + geoid

    # Pad at full resolution
    pad_msl = interpolate_dem(dem, dem_lat, dem_lon, pad_lat, pad_lon)
    pad_geoid = float(geoid_height(np.array([pad_lat]), np.array([pad_lon]))[0, 0])
    pad_ground = pad_msl + pad_geoid

    print(f"Grid: {grid.shape[0]} x {grid.shape[1]} at {RESOLUTION} arcsec")
    print(f"Geoid height over the box [m]: {geoid.min():.2f} to {geoid.max():.2f}")
    print(f"Ground above ellipsoid [m]: {ground.min():.1f} to {ground.max():.1f}")
    print(f"Pad [m]: {pad_msl:.2f} above sea level, geoid {pad_geoid:.2f}, {pad_ground:.2f} above ellipsoid", flush=True)

    print(f"Writing {FILENAME}/{GROUP}...", flush=True)
    write_map(
        FILENAME,
        GROUP,
        axes=[
            ("latitude", grid_lat, "deg"),
            ("longitude", grid_lon, "deg"),
        ],
        outputs={"ground_height": ground},
        metadata={
            "elevation_source": "Copernicus GLO-30 DEM (heights above EGM2008 geoid)",
            "geoid_source": f"EGM2008 via PROJ grid {GEOID_GRID}",
            "ground_height": "Ground height above the WGS84 ellipsoid [m], block means",
            "resolution_arcsec": RESOLUTION,
            "half_width_m": HALF_WIDTH,
            "pad_latitude_deg": pad_lat,
            "pad_longitude_deg": pad_lon,
            "pad_height_msl_m": pad_msl,
            "pad_geoid_height_m": pad_geoid,
            "pad_ground_height_m": pad_ground,
        },
    )
    print(f"Wrote {FILENAME}")
    return FILENAME


if __name__ == "__main__":
    generate()
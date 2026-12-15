"""Generate a regional terrain map of WGS84 ellipsoidal heights [m].

Copernicus GLO-30 elevations are converted from EGM2008 using PROJ.
Run from the repository root: python TerrainMapGenerator.py
"""

from contextlib import ExitStack
import datetime
import json
import math
import os
import ssl
import shutil
import tempfile
import time
import urllib.request
from pathlib import Path

import certifi

import h5py
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge
from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError
from scipy.interpolate import interpn
from pyproj.datadir import get_user_data_dir

import CONFIGURATION as CONFIG


# ---- Output File and Group ---- #
FILENAME = CONFIG.TERRAIN_MAP
GROUP = CONFIG.TERRAIN_GROUP

# ---- Map Settings ---- #
HALF_WIDTH = 80000.0       # Box half-width around the pad [m]
RESOLUTION = 15            # Map grid spacing [arcsec], a whole number of 1 arcsec DEM pixels

DEM_DIRECTORY = None       # Optional directory containing original Copernicus GeoTIFFs
GEOID_FILE = None          # Optional local EGM2008 GeoTIFF
CA_BUNDLE = None           # Optional PEM bundle containing trusted certificate authorities

# ---- Copernicus GLO-30 Tiles (public AWS bucket, 1 deg x 1 deg, named by south-west corner) ---- #
DEM_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"
DEM_PIXEL = 1.0 / 3600.0   # [deg]

# ---- EGM2008 Geoid Grid (PROJ CDN, 2.5 arcmin, global) ---- #
GEOID_GRID = "us_nga_egm08_25.tif"
GEOID_URL = f"https://cdn.proj.org/{GEOID_GRID}"

# ---- Map Box ---- #
def map_box(latitude_deg, longitude_deg, half_width):
    """South, north, west, east edges [deg] of a box +/- half_width [m] around a point,
    snapped outward to multiples of RESOLUTION so it holds whole averaging blocks."""
    if not (math.isfinite(latitude_deg) and math.isfinite(longitude_deg)
            and math.isfinite(half_width) and half_width > 0.0
            and -90.0 < latitude_deg < 90.0
            and -180.0 <= longitude_deg <= 180.0):
        raise ValueError("Invalid map center or half-width")

    if RESOLUTION < 1 or int(RESOLUTION) != RESOLUTION:
        raise ValueError("Terrain resolution must be a positive whole number of arcseconds")

    ellipsoid = CRS.from_epsg(4326).ellipsoid
    a = ellipsoid.semi_major_metre
    f = 1.0 / ellipsoid.inverse_flattening
    e2 = f * (2.0 - f)
    latitude = math.radians(latitude_deg)
    w = 1.0 - e2 * math.sin(latitude)**2

    M = a * (1.0 - e2) / w**1.5
    N = a / math.sqrt(w)

    d_lat = math.degrees(half_width / M)
    d_lon = math.degrees(half_width / (N * math.cos(latitude)))

    step = RESOLUTION / 3600.0
    south, north, west, east = (
        math.floor((latitude_deg - d_lat) / step) * step,
        math.ceil((latitude_deg + d_lat) / step) * step,
        math.floor((longitude_deg - d_lon) / step) * step,
        math.ceil((longitude_deg + d_lon) / step) * step,
    )

    if south <= -90.0 or north >= 90.0 or west <= -180.0 or east >= 180.0:
        raise ValueError("Terrain boxes crossing a pole or the antimeridian are not supported")

    return south, north, west, east


# ---- Network ---- #
def certificate_bundle():
    return CA_BUNDLE or os.environ.get("SSL_CERT_FILE") or os.environ.get("CURL_CA_BUNDLE") or os.environ.get("REQUESTS_CA_BUNDLE")


def ssl_context():
    bundle = certificate_bundle()
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=os.fspath(bundle or certifi.where()))
    return context


def gdal_options():
    options = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
    if DEM_DIRECTORY is None:
        options.update(GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_CONNECTTIMEOUT="20",
                       GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="2",
                       GDAL_HTTP_SSL_VERIFYPEER="YES")
        options["CURL_CA_BUNDLE"] = os.fspath(certificate_bundle() or certifi.where())
    return options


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
    """Merge tiles onto a 1 arcsec grid, with rows running south to north."""
    half = DEM_PIXEL / 2.0
    bounds = (west - half, south - half, east - half, north - half)

    with rasterio.Env(**gdal_options()), ExitStack() as stack:
        datasets = []

        for url in tile_urls(south, north, west, east):
            source = url
            if DEM_DIRECTORY is not None:
                source = Path(DEM_DIRECTORY) / url.rsplit("/", 1)[-1]
                if not source.is_file():
                    raise FileNotFoundError(f"Missing local DEM tile: {source}. Source: {url}")
            try:
                dataset = stack.enter_context(rasterio.open(source))
            except rasterio.errors.RasterioIOError as error:
                raise RuntimeError(
                    f"Cannot read DEM tile {source}. Check coverage, HTTPS/proxy settings, "
                    "CA_BUNDLE, or provide DEM_DIRECTORY."
                ) from error

            if dataset.crs != rasterio.crs.CRS.from_epsg(4326):
                raise ValueError(f"Unexpected DEM coordinate system in {url}")

            datasets.append(dataset)

        data, transform = merge(
            datasets, bounds=bounds, res=DEM_PIXEL, nodata=np.nan,
            dtype="float32", indexes=[1], resampling=Resampling.nearest,
            method="last",
        )

    heights = data[0, ::-1, :]

    if not np.isfinite(heights).all():
        raise ValueError("DEM has gaps inside the map box")

    n_lat, n_lon = heights.shape
    if (n_lat, n_lon) != (round((north - south) / DEM_PIXEL), round((east - west) / DEM_PIXEL)):
        raise ValueError("Unexpected DEM grid shape")

    latitude = transform.f + (n_lat - np.arange(n_lat) - 0.5) * transform.e
    longitude = transform.c + (np.arange(n_lon) + 0.5) * transform.a

    return heights, latitude, longitude


def interpolate_dem(heights, latitude, longitude, lat, lon):
    return float(interpn((latitude, longitude), heights, [[lat, lon]])[0])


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
def geoid_transformer(path):
    # PROJ pipeline uses the selected grid directly, without implicit network access.
    return Transformer.from_pipeline(
        '+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad '
        f'+step +proj=vgridshift +grids="{path.as_posix()}" +multiplier=1 '
        '+step +proj=unitconvert +xy_in=rad +xy_out=deg'
    )



def validate_geoid_grid(path):
    transformer = geoid_transformer(path)
    _, _, height = transformer.transform(float(CONFIG.LONGITUDE), float(CONFIG.LATITUDE), 0.0, errcheck=True)
    if not math.isfinite(height) or abs(height) > 200.0:
        raise ValueError(f"Invalid EGM2008 undulation at map center: {height}")


def ensure_geoid_grid():
    if GEOID_FILE is not None:
        path = Path(GEOID_FILE).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Missing EGM2008 grid: {path}")
        return path

    path = Path(get_user_data_dir(create=True)) / GEOID_GRID
    if path.is_file():
        return path

    print(f"Downloading {GEOID_GRID} (one time)...", flush=True)
    context = ssl_context()
    for attempt in range(3):
        partial = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tif", delete=False) as file:
                partial = Path(file.name)
                with urllib.request.urlopen(GEOID_URL, context=context, timeout=60) as response:
                    shutil.copyfileobj(response, file)
                    size = response.headers.get("Content-Length")
                    if size is not None and file.tell() != int(size):
                        raise OSError("Incomplete EGM2008 download")
        except (OSError, ValueError) as error:
            if partial is not None:
                partial.unlink(missing_ok=True)
            if attempt == 2:
                raise RuntimeError(
                    f"Cannot download {GEOID_URL}. Check HTTPS/proxy settings, "
                    "CA_BUNDLE, or provide GEOID_FILE."
                ) from error
            time.sleep(2 ** attempt)
            continue

        try:
            validate_geoid_grid(partial)
            os.replace(partial, path)
            return path
        except (ValueError, OSError, ProjError) as error:
            raise RuntimeError(f"Downloaded EGM2008 grid could not be used by PROJ: {error}") from error
        finally:
            if partial is not None:
                partial.unlink(missing_ok=True)


def geoid_height(latitude, longitude):
    """EGM2008 geoid height N [m] above the WGS84 ellipsoid on a latitude x longitude grid.
    Ellipsoidal height = height above sea level + N."""
    path = ensure_geoid_grid()
    transformer = geoid_transformer(path)

    lon, lat = np.meshgrid(longitude, latitude)
    _, _, N = transformer.transform(lon, lat, np.zeros_like(lon), errcheck=True)
    N = np.asarray(N, dtype=float)

    if not np.isfinite(N).all():
        raise ValueError("EGM2008 returned non-finite geoid heights")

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
    height = grid + geoid

    # Pad at full resolution
    pad_msl = interpolate_dem(dem, dem_lat, dem_lon, pad_lat, pad_lon)
    pad_geoid = float(geoid_height(np.array([pad_lat]), np.array([pad_lon]))[0, 0])
    pad_height = pad_msl + pad_geoid

    print(f"Grid: {grid.shape[0]} x {grid.shape[1]} at {RESOLUTION} arcsec")
    print(f"Geoid height over the box [m]: {geoid.min():.2f} to {geoid.max():.2f}")
    print(f"Ground above ellipsoid [m]: {height.min():.1f} to {height.max():.1f}")
    print(f"Pad [m]: {pad_msl:.2f} above sea level, geoid {pad_geoid:.2f}, {pad_height:.2f} above ellipsoid", flush=True)

    print(f"Writing {FILENAME}/{GROUP}...", flush=True)
    write_map(
        FILENAME,
        GROUP,
        axes=[
            ("latitude", grid_lat, "deg"),
            ("longitude", grid_lon, "deg"),
        ],
        outputs={"height": height},
        metadata={
            "elevation_source": "Copernicus GLO-30 DEM (heights above EGM2008 geoid)",
            "geoid_source": f"EGM2008 via PROJ grid {GEOID_GRID}",
            "height_reference": "WGS84 ellipsoid",
            "height_units": "m",
            "height_sampling": "block means",
            "resolution_arcsec": RESOLUTION,
            "half_width_m": HALF_WIDTH,
            "pad_latitude_deg": pad_lat,
            "pad_longitude_deg": pad_lon,
            "pad_height_msl_m": pad_msl,
            "pad_geoid_height_m": pad_geoid,
            "pad_height_m": pad_height,
        },
    )
    print(f"Wrote {FILENAME}")
    return FILENAME


if __name__ == "__main__":
    generate()

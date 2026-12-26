"""Positions on an ellipsoid. Angles are in radians."""

import numpy as np


def east_north_up(latitude, longitude):
    """Matrix from east, north and up at a place to Earth axes."""

    sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
    sin_lon, cos_lon = np.sin(longitude), np.cos(longitude)

    return np.array([
        [-sin_lon, -sin_lat * cos_lon, cos_lat * cos_lon],
        [cos_lon, -sin_lat * sin_lon, cos_lat * sin_lon],
        [0.0, cos_lat, sin_lat],
    ])


def geodetic_to_earth(latitude, longitude, height, radius, flattening):

    eccentricity_squared = flattening * (2.0 - flattening)
    N = radius / np.sqrt(1.0 - eccentricity_squared * np.sin(latitude)**2)

    return np.array([
        (N + height) * np.cos(latitude) * np.cos(longitude),
        (N + height) * np.cos(latitude) * np.sin(longitude),
        (N * (1.0 - eccentricity_squared) + height) * np.sin(latitude),
    ])


def earth_to_geodetic(position, radius, flattening):
    """Latitude, longitude and height. Each pass is about 300 times closer, so six are plenty."""

    x, y, z = position
    p = np.sqrt(x * x + y * y)
    eccentricity_squared = flattening * (2.0 - flattening)

    latitude = np.arctan2(z, p * (1.0 - eccentricity_squared))

    for _ in range(6):
        N = radius / np.sqrt(1.0 - eccentricity_squared * np.sin(latitude)**2)
        latitude = np.arctan2(z + eccentricity_squared * N * np.sin(latitude), p)

    height = (
        p * np.cos(latitude)
        + z * np.sin(latitude)
        - radius * np.sqrt(1.0 - eccentricity_squared * np.sin(latitude)**2)
    )

    return latitude, np.arctan2(y, x), height

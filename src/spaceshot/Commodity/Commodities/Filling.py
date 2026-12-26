"""Which elements of a container are full, when only some of its volume is.

Elements that are farther along fill first: the lowest ones for a liquid, and the ones that burn last
for a grain. The surface is spread over an element to each side of it, so that the masses change
smoothly as it moves."""

import numpy as np


def element_width(container, direction):
    """Size of the largest element along a direction. They are boxes, so their inertia has their size."""

    inertias = container.element_inertia_per_mass.value
    diagonal = np.stack((inertias[:, 0, 0], inertias[:, 1, 1], inertias[:, 2, 2]), axis=1)
    sizes = np.sqrt(np.maximum(6.0 * (diagonal.sum(axis=1)[:, None] - 2.0 * diagonal), 0.0))

    return (sizes @ np.abs(direction)).max()


def fill(volume, volumes, places, width):
    """How much of each element is full, from 0 to 1, and where the surface is."""

    volume = min(max(volume, 0.0), volumes.sum())
    low = places.min() - width
    high = places.max() + width
    surface = high - (high - low) * volume / volumes.sum()

    # Newton's method, kept between the two ends
    for _ in range(100):

        filled = share_past(surface, places, width)
        error = filled @ volumes - volume

        if np.abs(error) <= 1e-13 * volumes.sum():
            break

        if error > 0.0:
            low = surface
        else:
            high = surface

        slope = np.maximum(1.0 - np.abs(places - surface) / width, 0.0) @ volumes / width
        surface = surface + error / slope if slope > 0.0 else high

        if not low < surface < high:
            surface = 0.5 * (low + high)

    return share_past(surface, places, width), surface


def share_past(surface, places, width):

    x = np.minimum(np.maximum((places - surface) / width, -1.0), 1.0)

    return 0.5 + x - 0.5 * x * np.abs(x)

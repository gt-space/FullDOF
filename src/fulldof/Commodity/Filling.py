"""Filling the elements of a container up to a level.

Each element has a place along the way that the container fills, and the ones that are farthest
along fill first. The level is spread over an element to each side of it, so that the masses change
smoothly as it moves."""

import numpy as np


def element_sizes(container):
    """Length of every element along each body axis. They are boxes, so their inertia has it."""

    inertias = container.element_inertia_per_mass.value
    diagonal = np.stack((inertias[:, 0, 0], inertias[:, 1, 1], inertias[:, 2, 2]), axis=1)

    return np.sqrt(np.maximum(6.0 * (diagonal.sum(axis=1)[:, None] - 2.0 * diagonal), 0.0))


def shares_above(level, places, width):
    """How much of each element is past the level, from 0 to 1."""

    x = np.minimum(np.maximum((places - level) / width, -1.0), 1.0)

    return 0.5 + x - 0.5 * x * np.abs(x)


def find_level(filled, places, width, volumes):
    """The level that leaves a volume past it, and how much of each element that fills."""

    low = places.min() - width
    high = places.max() + width
    level = high - (high - low) * filled / volumes.sum()

    # Newton's method, kept between the two ends
    for _ in range(100):

        shares = shares_above(level, places, width)
        error = shares @ volumes - filled

        if np.abs(error) <= 1e-13 * volumes.sum():
            break

        if error > 0.0:
            low = level
        else:
            high = level

        slope = np.maximum(1.0 - np.abs(places - level) / width, 0.0) @ volumes / width
        middle = 0.5 * (low + high)
        level = level + error / slope if slope > 0.0 else middle

        if not low < level < high:
            level = middle

    return level, shares_above(level, places, width)


def liquid_masses(container, direction, liquid_mass, density, gas_mass):
    """Mass in each element when the liquid settles along a direction, and how deep it is."""

    volumes = container.element_volume.value
    volume = volumes.sum()
    filled = liquid_mass / density

    if filled > volume * (1.0 + 1e-9):
        raise ValueError(f"{container.name} holds {volume:.6g}, and has {filled:.6g} of liquid in it")

    places = container.elements.value @ direction
    width = (element_sizes(container) @ np.abs(direction)).max()
    level, shares = find_level(min(max(filled, 0.0), volume), places, width, volumes)

    wet = shares * volumes
    dry = volumes - wet
    masses = density * wet

    if gas_mass != 0.0:
        masses = masses + gas_mass * dry / max(dry.sum(), 1e-12 * volume)

    lowest = places.max() + 0.5 * width
    highest = places.min() - 0.5 * width

    return masses, lowest - min(max(level, highest), lowest)

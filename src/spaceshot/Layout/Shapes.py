"""Measures solids from the CAD reader, and divides them into elements. Everything is in its units."""

import numpy as np


# ---- Volume, Center, and Inertia About That Center for a Density of One ---- #
def measure(solid):

    from build123d import CenterOf

    return (
        solid.volume,
        np.array(tuple(solid.center(CenterOf.MASS))),
        np.array(solid.matrix_of_inertia),
    )


# ---- The Same for Several Solids Together ---- #
def combine(measured):

    volume = sum(v for v, _, _ in measured)
    center = sum(v * c for v, c, _ in measured) / volume
    inertia = np.zeros((3, 3))

    for v, c, i in measured:
        offset = c - center
        inertia += i + v * (offset @ offset * np.eye(3) - np.outer(offset, offset))

    return volume, center, inertia


# ---- Elements on a Regular Grid, Cut to the Shape of the Solids ---- #
def divide(solids, count):
    """What measure() gives for each element.

    Together the elements are exactly the solids. There are about as many as the count."""

    from build123d import Box, Pos

    low = np.min([tuple(solid.bounding_box().min) for solid in solids], axis=0)
    high = np.max([tuple(solid.bounding_box().max) for solid in solids], axis=0)

    shape = np.maximum(np.round((high - low) / (np.prod(high - low) / count) ** (1 / 3)).astype(int), 1)
    size = (high - low) / shape

    elements = []

    for cell in np.ndindex(*shape):

        corner = low + np.array(cell) * size

        # The outer boxes reach past the solids. A rounded end that only just touches one can be lost.
        start = corner - size * (np.array(cell) == 0)
        end = corner + size * (1 + (np.array(cell) == shape - 1))
        box = Pos(*((start + end) / 2)) * Box(*(end - start))
        pieces = []

        for solid in solids:
            inside = solid & box
            if inside is not None:
                pieces.extend(piece for piece in inside.solids() if piece.volume > 0.0)

        if pieces:
            elements.append(combine([measure(piece) for piece in pieces]))

    whole = sum(solid.volume for solid in solids)

    if abs(sum(volume for volume, _, _ in elements) - whole) > 1e-3 * whole:
        raise ValueError("The elements do not add up to the container. Try another number of them.")

    return elements

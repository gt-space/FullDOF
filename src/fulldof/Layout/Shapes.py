"""Measures solids from the CAD reader, and divides them into elements."""

import numpy as np
from scipy.constants import milli       # STEP files are read in millimeters


# ---- Volume [m^3], Center [m], and Inertia About That Center for a Density of One [m^5] ---- #
def measure(solid):

    from build123d import CenterOf

    return (
        solid.volume * milli**3,
        np.array(tuple(solid.center(CenterOf.MASS))) * milli,
        np.array(solid.matrix_of_inertia) * milli**5,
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
    """What measure() gives for each element, and the pairs that touch with the area between them [m^2].

    Together the elements are exactly the solids. There are about as many as the count."""

    from build123d import Box, Pos

    low = np.min([tuple(solid.bounding_box().min) for solid in solids], axis=0)
    high = np.max([tuple(solid.bounding_box().max) for solid in solids], axis=0)

    shape = np.maximum(np.round((high - low) / (np.prod(high - low) / count) ** (1 / 3)).astype(int), 1)
    size = (high - low) / shape

    elements, sides, number = [], [], {}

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
            number[cell] = len(elements)
            elements.append(combine([measure(piece) for piece in pieces]))
            sides.append([flat_areas(pieces, edge) for edge in (corner, corner + size)])

    whole = sum(solid.volume for solid in solids) * milli**3

    if abs(sum(volume for volume, _, _ in elements) - whole) > 1e-3 * whole:
        raise ValueError("The elements do not add up to the container. Try another number of them.")

    neighbors = []

    for cell, first in number.items():
        for axis, step in enumerate(np.eye(3, dtype=int)):

            second = number.get(tuple(np.array(cell) + step))

            # A wall can lie right between the two, so only the smaller side is open
            area = min(sides[first][1][axis], sides[second][0][axis]) if second is not None else 0.0

            if area > 0.0:
                neighbors.append((first, second, area))

    return elements, neighbors


def flat_areas(pieces, corner):
    """Area of the faces that lie flat at the x, at the y and at the z of a corner [m^2]."""

    areas = np.zeros(3)

    for face in (face for piece in pieces for face in piece.faces()):
        box = face.bounding_box()
        low, high = np.array(tuple(box.min)), np.array(tuple(box.max))
        areas += face.area * milli**2 * ((np.abs(low - corner) < 1e-4) & (np.abs(high - corner) < 1e-4))

    return areas

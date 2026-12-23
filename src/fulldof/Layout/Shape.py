import numpy as np


class Shape:
    """Volume, center and inertia of something solid. It has no mass until a Part gives it one.

    The center is in the body frame [m]. The inertia is about that center, in body axes, per unit
    density [m^5]. Give several of each to see them as one solid."""

    def __init__(self, volume, center, inertia, parts=()):

        volume = np.atleast_1d(np.asarray(volume, dtype=float))
        center = np.reshape(np.asarray(center, dtype=float), (len(volume), 3))
        inertia = np.reshape(np.asarray(inertia, dtype=float), (len(volume), 3, 3))

        if not np.all(volume > 0.0):
            raise ValueError("Every part of a Shape needs a volume above zero")

        self.parts = tuple(parts)       # which parts of a Layout these are
        self.volume = float(volume.sum())
        self.center = volume @ center / self.volume
        self.inertia = inertia.sum(axis=0) + point_inertia(volume, center - self.center).sum(axis=0)

    # A Shape never changes, so FullFlow does not have to copy it at every step
    def __deepcopy__(self, memo):
        return self


class Container:
    """Space that a liquid fills from the aft end, tabulated against how full it is.

    Each row is the liquid below one surface: where the surface is along x [m], and the volume
    [m^3], center [m] and inertia per unit density about that center [m^5] of what is under it."""

    def __init__(self, surface, volume, center, inertia):

        self.surface = np.asarray(surface, dtype=float)
        self.volume = np.asarray(volume, dtype=float)
        self.center = np.asarray(center, dtype=float)
        self.inertia = np.asarray(inertia, dtype=float)

    @property
    def capacity(self):
        return float(self.volume[-1])

    def __deepcopy__(self, memo):
        return self


# ---- Inertia of Point Masses About the Point They Are Measured From, shape (n, 3, 3) ---- #
def point_inertia(mass, position):

    squared = np.sum(position**2, axis=1)

    return (
        (mass * squared)[:, None, None] * np.eye(3)
        - mass[:, None, None] * position[:, :, None] * position[:, None, :]
    )

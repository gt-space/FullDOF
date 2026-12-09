import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)




class FluidDistribution(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        file,
        group: str,
        liquid_volume,
        settling_direction: State | StateArray,
        liquid_first_moment: State = None,
        liquid_inertia: State = None,
        surface_offset: State = None,
    ):
        self.setup()



        self.total_volume, self._cell_volume, self._cell_first, self._cell_inertia = load_geometry(file, group)

        self.total_first_moment = self._cell_first.sum(axis=0)
        self.total_inertia = self._cell_inertia.sum(axis=0)

        self._centroid = self._cell_first / self._cell_volume[:, None]

        self._cached_direction = None
        self._cache = None

        del self.file


    def evaluate_states(self):

        volume = float(self.liquid_volume.value)
        direction = np.asarray(self.settling_direction.value, dtype=float)

        norm = np.linalg.norm(direction)

        if not np.isfinite(volume) or volume < -1e-12 or volume > self.total_volume + 1e-12:
            raise ValueError("Liquid volume is outside container capacity")

        if direction.shape != (3,) or not np.isfinite(norm) or norm <= 0:
            raise ValueError("Invalid settling direction")

        volume = float(np.clip(volume, 0.0, self.total_volume))
        n = direction / norm

        if volume == 0.0:

            first = np.zeros(3)
            inertia = np.zeros((3, 3))
            surface = np.inf

        else:

            if not np.array_equal(n, self._cached_direction):

                self._cache = prepare_direction(
                    self._centroid,
                    self._cell_volume,
                    self._cell_first,
                    self._cell_inertia,
                    n,
                )

                self._cached_direction = n.copy()

            v, q, T, offsets = self._cache

            if volume == self.total_volume:
                first = self.total_first_moment.copy()
                inertia = self.total_inertia.copy()
                surface = float(offsets[-1])
            else:
                index = max(1, min(np.searchsorted(v, volume, side="left"), len(offsets)))
                lo = index - 1
                fraction = np.clip((volume - v[lo]) / (v[index] - v[lo]), 0.0, 1.0,)
                first = q[lo] + fraction * (q[index] - q[lo])
                inertia = T[lo] + fraction * (T[index] - T[lo])
                surface = float(np.interp(volume, 0.5 * (v[:-1] + v[1:]), offsets))

        self.liquid_first_moment.value = first
        self.liquid_inertia.value = inertia
        self.surface_offset.value = surface








def load_geometry(file, group):

    version = int(file.read("schema_version"))

    # Version 3: body +X toward the nose. Version 2 maps (+Z toward the nose) are refused.
    if version != 3:
        raise ValueError(f"Unsupported layout map version: {version}")

    path = f"containers/{group}"

    volume = np.asarray(file.read(f"{path}/cell_volume"), dtype=float)
    first = np.asarray(file.read(f"{path}/cell_first_moment"), dtype=float)
    inertia = np.asarray(file.read(f"{path}/cell_inertia"), dtype=float)
    total = float(file.read(f"{path}/total_volume"))

    n = volume.size

    if (
        n == 0
        or volume.shape != (n,)
        or first.shape != (n, 3)
        or inertia.shape != (n, 3, 3)
        or not np.all(np.isfinite(volume))
        or not np.all(np.isfinite(first))
        or not np.all(np.isfinite(inertia))
        or np.any(volume <= 0)
        or not np.isfinite(total)
        or total <= 0
        or not np.isclose(total, np.sum(volume), rtol=1e-10, atol=1e-12)
    ):
        raise ValueError(f"{group}: Invalid layout geometry")

    return total, volume, first, inertia










def prepare_direction(centroid, volume, first, inertia, direction):

    projection = centroid @ direction
    order = np.argsort(-projection, kind="stable")
    projection = projection[order]

    tolerance = 1e-12 * max(1.0, float(np.ptp(projection)))

    starts = np.r_[0, np.flatnonzero(np.diff(projection) < -tolerance) + 1]

    v = np.add.reduceat(volume[order], starts)
    q = np.add.reduceat(first[order], starts, axis=0)
    T = np.add.reduceat(inertia[order], starts, axis=0)

    return (
        np.r_[0.0, np.cumsum(v)],
        np.concatenate((np.zeros((1, 3)), np.cumsum(q, axis=0))),
        np.concatenate((np.zeros((1, 3, 3)), np.cumsum(T, axis=0))),
        projection[starts],
    )

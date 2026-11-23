import numpy as np
import fullplot as fplt

import CONFIGURATION as CONFIG


class Distribution:

    def __init__(self, group: str):

        file = fplt.open(CONFIG.LAYOUT_MAP)

        try:
            version = int(file.read("schema_version"))
        except Exception as exc:
            raise ValueError("Layout map has no schema version") from exc

        if version != 2:
            raise ValueError(f"Unsupported layout map version: {version}")

        path = f"containers/{group}"

        self.cell_volume = np.asarray(file.read(f"{path}/cell_volume"), dtype=float)
        self.cell_first_moment = np.asarray(file.read(f"{path}/cell_first_moment"), dtype=float)
        self.cell_inertia = np.asarray(file.read(f"{path}/cell_inertia"), dtype=float)

        n = len(self.cell_volume)

        if (
            n == 0
            or self.cell_first_moment.shape != (n, 3)
            or self.cell_inertia.shape != (n, 3, 3)
            or not np.all(np.isfinite(self.cell_volume))
            or not np.all(np.isfinite(self.cell_first_moment))
            or not np.all(np.isfinite(self.cell_inertia))
            or np.any(self.cell_volume <= 0)
        ):
            raise ValueError(f"{group}: Invalid layout distribution")

        self.centroid = self.cell_first_moment / self.cell_volume[:, None]

        self.volume = float(np.sum(self.cell_volume))
        self.first_moment = np.sum(self.cell_first_moment, axis=0)
        self.inertia = np.sum(self.cell_inertia, axis=0)

        self._cached_direction = None

    def at(self, volume, direction):

        volume = float(volume)

        if not np.isfinite(volume) or volume < -1e-12 or volume > self.volume + 1e-12:
            raise ValueError("Liquid volume is outside container capacity")

        volume = float(np.clip(volume, 0.0, self.volume))

        direction = np.asarray(direction, dtype=float)

        if direction.shape != (3,) or not np.all(np.isfinite(direction)):
            raise ValueError("Settling direction must be a finite 3D vector")

        norm = np.linalg.norm(direction)

        if norm <= 0:
            raise ValueError("Settling direction cannot be zero")

        n = direction / norm

        if volume == 0.0:
            return 0.0, np.zeros(3), np.zeros((3, 3)), np.inf

        if volume == self.volume:
            return volume, self.first_moment.copy(), self.inertia.copy(), -np.inf

        if self._cached_direction is None or not np.array_equal(n, self._cached_direction):

            projection = self.centroid @ n
            order = np.argsort(-projection, kind="stable")

            sorted_projection = projection[order]
            tolerance = 1e-12 * max(1.0, float(np.ptp(sorted_projection)))

            starts = np.r_[
                0,
                np.flatnonzero(np.diff(sorted_projection) < -tolerance) + 1,
            ]

            grouped_volume = np.add.reduceat(self.cell_volume[order], starts)
            grouped_first = np.add.reduceat(self.cell_first_moment[order], starts, axis=0)
            grouped_inertia = np.add.reduceat(self.cell_inertia[order], starts, axis=0)

            self._surface_offsets = sorted_projection[starts]

            self._volume_cumulative = np.r_[
                0.0,
                np.cumsum(grouped_volume),
            ]

            self._first_cumulative = np.concatenate((
                np.zeros((1, 3)),
                np.cumsum(grouped_first, axis=0),
            ))

            self._inertia_cumulative = np.concatenate((
                np.zeros((1, 3, 3)),
                np.cumsum(grouped_inertia, axis=0),
            ))

            self._cached_direction = n.copy()

        index = np.searchsorted(self._volume_cumulative, volume, side="left")
        index = max(1, min(index, len(self._surface_offsets)))

        lo = index - 1

        fraction = (
            (volume - self._volume_cumulative[lo])
            / (self._volume_cumulative[index] - self._volume_cumulative[lo])
        )

        fraction = np.clip(fraction, 0.0, 1.0)

        first = (
            self._first_cumulative[lo]
            + fraction * (self._first_cumulative[index] - self._first_cumulative[lo])
        )

        inertia = (
            self._inertia_cumulative[lo]
            + fraction * (self._inertia_cumulative[index] - self._inertia_cumulative[lo])
        )

        return volume, first, inertia, float(self._surface_offsets[lo])
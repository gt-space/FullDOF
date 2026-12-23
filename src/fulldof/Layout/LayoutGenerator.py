from hashlib import sha256
from os.path import commonprefix
from pathlib import Path

import h5py
import numpy as np


MILLIMETER = 1e-3       # STEP files are read in millimeters


class LayoutGenerator:
    """Reads every part in a STEP file and saves its shape to a map, for a Layout to use.

    Use it once each time the CAD changes. It is the only thing that needs the CAD reader, so the
    map works anywhere.

    The body frame can be anything fixed to the structure. The origin is where it sits in the CAD
    [m], and the x and y axes are the directions they point in the CAD. The z axis follows from
    those two.

    Every part is also cut into slices across the x axis. Parts with the same path are saved
    together as one."""

    def __init__(
        self,
        step_file,
        map_file,
        origin=(0.0, 0.0, 0.0),
        x_axis=(1.0, 0.0, 0.0),
        y_axis=(0.0, 1.0, 0.0),
        slices=50,
    ):
        self.step_file = Path(step_file)
        self.map_file = Path(map_file)
        self.origin = np.asarray(origin, dtype=float)
        self.x_axis = np.asarray(x_axis, dtype=float)
        self.y_axis = np.asarray(y_axis, dtype=float)
        self.slices = slices

        self._save(self._read())


    # ---- STEP File ---- #
    def _read(self):
        """The solids at each path, moved into the body frame."""

        try:
            from build123d import import_step
        except ImportError:
            raise ImportError(
                'Reading a STEP file needs the CAD reader: pip3 install "FullDOF[cad]". '
                "It needs Python 3.12 or newer."
            ) from None

        if not self.step_file.is_file():
            raise FileNotFoundError(f"There is no STEP file at {self.step_file}")

        to_body = self._to_body()
        leaves = import_step(self.step_file).leaves
        names = [[node.label.replace("/", "-") or "Unnamed" for node in leaf.path] for leaf in leaves]

        # Paths leave out the assemblies that everything is in, since those are the whole vehicle
        shared = len(commonprefix([name[:-1] for name in names]))

        parts = {}

        for leaf, name in zip(leaves, names):

            path = "/".join(name[shared:])

            # Each part is placed relative to the assembly it is in
            solid = to_body * leaf.located(leaf.global_location)

            if not solid.solids():
                print(f"Skipped {path}: it has no solid")
                continue

            if not solid.is_valid or solid.volume <= 0.0:
                raise ValueError(f"{path} is not a valid solid in {self.step_file.name}. Export it again.")

            parts.setdefault(path, []).append(solid)

        if not parts:
            raise ValueError(f"{self.step_file.name} has no solids in it")

        return parts


    def _to_body(self):
        """Takes a solid from the CAD frame to the body frame."""

        from build123d import Location, Plane

        x, y = self.x_axis, self.y_axis
        z = np.cross(x, y)

        if not np.any(z) or abs(x @ y) > 1e-6 * np.linalg.norm(x) * np.linalg.norm(y):
            raise ValueError("The x and y axes have to be perpendicular")

        frame = Plane(origin=tuple(self.origin / MILLIMETER), x_dir=tuple(x), z_dir=tuple(z))

        return Location(frame).inverse()


    # ---- Map File ---- #
    def _save(self, parts):

        columns = {}

        for number, (path, solids) in enumerate(parts.items(), start=1):

            print(f"\rMeasuring part {number} of {len(parts)}", end="", flush=True)

            volume, center, inertia = combine(*zip(*[measure(solid) for solid in solids]))

            row = {
                "path": path,
                "count": len(solids),
                "volume": volume,
                "center": center,
                "inertia_per_density": inertia,
                **self._slice(solids),
            }

            for name, value in row.items():
                columns.setdefault(name, []).append(value)

        self.map_file.parent.mkdir(parents=True, exist_ok=True)

        with h5py.File(self.map_file, "w") as file:

            for name, column in columns.items():
                file[name] = column

            file.attrs["step_file"] = self.step_file.name
            file.attrs["step_file_sha256"] = sha256(self.step_file.read_bytes()).hexdigest()
            file.attrs["origin"] = self.origin
            file.attrs["x_axis"] = self.x_axis
            file.attrs["y_axis"] = self.y_axis
            file.attrs["units"] = "m, m^3, and m^5 for inertia per density"

        print(f"\rWrote {len(parts)} parts to {self.map_file}")


    def _slice(self, solids):
        """Cut the solids at one path into slices, from aft to fore."""

        from build123d import Box, Pos

        boxes = [solid.bounding_box() for solid in solids]
        edges = np.linspace(min(box.min.X for box in boxes), max(box.max.X for box in boxes), self.slices + 1)

        volumes, centers, inertias = [], [], []

        for aft, fore in zip(edges[:-1], edges[1:]):

            pieces = []

            for solid, box in zip(solids, boxes):

                # Wide enough to cover the solid, which can be off to the side
                middle = box.center()
                slab = Pos((aft + fore) / 2, middle.Y, middle.Z) * Box(fore - aft, 2 * box.size.Y, 2 * box.size.Z)

                piece = solid & slab

                if piece and piece.volume > 0.0:
                    pieces.append(measure(piece))

            if pieces:
                volume, center, inertia = combine(*zip(*pieces))
            else:
                volume, center, inertia = 0.0, np.array([(aft + fore) / 2 * MILLIMETER, 0.0, 0.0]), np.zeros((3, 3))

            volumes.append(volume)
            centers.append(center)
            inertias.append(inertia)

        return {
            "slice_edges": edges * MILLIMETER,
            "slice_volumes": volumes,
            "slice_centers": centers,
            "slice_inertias_per_density": inertias,
        }


# ---- Volume [m^3], Center [m], and Inertia About That Center for a Density of One [m^5] ---- #
def measure(solid):

    from build123d import CenterOf

    return (
        solid.volume * MILLIMETER**3,
        np.array(tuple(solid.center(CenterOf.MASS))) * MILLIMETER,
        np.array(solid.matrix_of_inertia) * MILLIMETER**5,
    )


# ---- The Same for Several Solids Together ---- #
def combine(volumes, centers, inertias):

    volume = sum(volumes)
    center = sum(v * c for v, c in zip(volumes, centers)) / volume
    inertia = np.zeros((3, 3))

    for v, c, i in zip(volumes, centers, inertias):
        offset = c - center
        inertia += i + v * (offset @ offset * np.eye(3) - np.outer(offset, offset))

    return volume, center, inertia

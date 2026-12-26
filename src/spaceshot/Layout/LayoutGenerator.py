from hashlib import sha256
from os.path import commonprefix
from pathlib import Path

import h5py
import numpy as np
from scipy.constants import centi, foot, inch, kilo, milli

from .Shapes import combine, divide, measure


LENGTHS = {"mm": milli, "cm": centi, "m": 1.0, "km": kilo, "in": inch, "ft": foot}


class LayoutGenerator:
    """Reads the shape of every part in a STEP file and saves it to a map, for a Layout to use.

    Use it once each time the CAD changes. It is the only thing that needs the CAD reader, so the
    map works anywhere.

    Containers are the names of solids that stand for the inside of something. They are empty
    space and not parts, so they never have a mass. Each one is divided into about as many elements
    as you ask for, on a regular grid along the body axes and cut to its shape.

    The length unit is what everything in the map is in, whatever the CAD was drawn in. It can be mm,
    cm, m, km, in or ft.

    The body frame is the same as the frame of the CAD, unless you say otherwise. The origin is where
    the body origin is in the CAD, in the length unit, and the x and y axes are the directions they
    point in the CAD. The z axis follows from those two.

    Parts with the same path are saved together as one."""

    def __init__(
        self,
        step_file,
        map_file,
        containers=(),
        origin=(0.0, 0.0, 0.0),
        x_axis=(1.0, 0.0, 0.0),
        y_axis=(0.0, 1.0, 0.0),
        elements=200,
        length_unit="m",
    ):
        if length_unit not in LENGTHS:
            raise ValueError(f"The length unit has to be one of: {', '.join(LENGTHS)}")

        self.step_file = Path(step_file)
        self.map_file = Path(map_file)
        self.containers = tuple(containers)
        self.origin = np.asarray(origin, dtype=float)
        self.x_axis = np.asarray(x_axis, dtype=float)
        self.y_axis = np.asarray(y_axis, dtype=float)
        self.elements = elements
        self.length_unit = length_unit
        self.scale = milli / LENGTHS[length_unit]       # the CAD reader works in millimeters

        self._save(self._read())


    # ---- STEP File ---- #
    def _read(self):
        """The solids at each path, moved into the body frame."""

        try:
            from build123d import import_step
        except ImportError:
            raise ImportError(
                'Reading a STEP file needs the CAD reader: pip3 install "SpaceShot[cad]". '
                "It needs Python 3.12 or newer."
            ) from None

        if not self.step_file.is_file():
            raise FileNotFoundError(f"There is no STEP file at {self.step_file}")

        to_body = self._to_body()
        leaves = import_step(self.step_file).leaves
        names = [[node.label.replace("/", "-").strip() or "Unnamed" for node in leaf.path] for leaf in leaves]

        # Paths leave out the assemblies that everything is in, since those are the whole design
        shared = len(commonprefix([name[:-1] for name in names]))

        shapes = {}

        for leaf, name in zip(leaves, names):

            path = "/".join(name[shared:])

            # Each part is placed relative to the assembly it is in
            solid = to_body * leaf.located(leaf.global_location)

            if not solid.solids():
                print(f"Skipped {path}: it has no solid")
                continue

            if not solid.is_valid or solid.volume <= 0.0:
                raise ValueError(f"{path} is not a valid solid in {self.step_file.name}. Export it again.")

            shapes.setdefault(path, []).append(solid)

        if not shapes:
            raise ValueError(f"{self.step_file.name} has no solids in it")

        missing = set(self.containers) - {path.split("/")[-1] for path in shapes}

        if missing:
            raise ValueError(f"{self.step_file.name} has no container called: {', '.join(sorted(missing))}")

        return shapes


    def _to_body(self):
        """Takes a solid from the CAD frame to the body frame."""

        from build123d import Location, Plane

        x, y = self.x_axis, self.y_axis
        z = np.cross(x, y)

        if not np.any(z) or abs(x @ y) > 1e-6 * np.linalg.norm(x) * np.linalg.norm(y):
            raise ValueError("The x and y axes have to be perpendicular")

        frame = Plane(origin=tuple(self.origin / self.scale), x_dir=tuple(x), z_dir=tuple(z))

        return Location(frame).inverse()


    # ---- Map File ---- #
    def _save(self, shapes):

        tables = {"parts": {}, "containers": {}, "elements": {}}

        for number, (path, solids) in enumerate(shapes.items(), start=1):

            print(f"\rMeasuring {number} of {len(shapes)}", end="", flush=True)

            table = "containers" if path.split("/")[-1] in self.containers else "parts"

            add_row(
                tables[table],
                path=path,
                count=len(solids),
                **self._scaled(combine([measure(solid) for solid in solids])),
            )

            if table == "containers":
                self._divide(solids, tables)

        self.map_file.parent.mkdir(parents=True, exist_ok=True)

        with h5py.File(self.map_file, "w") as file:

            for name, columns in tables.items():
                table = file.create_group(name)
                for column, values in columns.items():
                    table[column] = values

            file.attrs["step_file"] = self.step_file.name
            file.attrs["step_file_sha256"] = sha256(self.step_file.read_bytes()).hexdigest()
            file.attrs["origin"] = self.origin
            file.attrs["x_axis"] = self.x_axis
            file.attrs["y_axis"] = self.y_axis
            file.attrs["length_unit"] = self.length_unit

        parts, containers = len(tables["parts"].get("path", [])), len(tables["containers"].get("path", []))
        print(f"\rWrote {parts} parts and {containers} containers to {self.map_file}")


    def _divide(self, solids, tables):

        container = len(tables["containers"]["path"]) - 1

        for element in divide(solids, self.elements):
            add_row(tables["elements"], container=container, **self._scaled(element))


    def _scaled(self, measured):
        """What measure() gives, in the length unit."""

        volume, center, inertia = measured

        return {
            "volume": volume * self.scale**3,
            "center": center * self.scale,
            "inertia_per_density": inertia * self.scale**5,
        }


# ---- One More Row in a Table ---- #
def add_row(table, **row):
    for column, value in row.items():
        table.setdefault(column, []).append(value)

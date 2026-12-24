from hashlib import sha256
from os.path import commonprefix
from pathlib import Path

import h5py
import numpy as np


MILLIMETER = 1e-3           # STEP files are read in millimeters
SLICES = 500                # along the whole vehicle


class LayoutGenerator:
    """Reads the shape of every part in a STEP file and saves it to a map, for a Layout to use.

    Use it once each time the CAD changes. It is the only thing that needs the CAD reader, so the
    map works anywhere.

    Containers are the names of solids that stand for the inside of a tank. They are empty space
    and not parts, so they never have a mass.

    The body frame has its origin at the very tip of the nose, with x pointing out of it. If the
    CAD is not drawn that way, the origin is where the tip is in the CAD [m], and the x and y axes
    are the directions they point in the CAD. The z axis follows from those two.

    Parts with the same path are saved together as one."""

    def __init__(
        self,
        step_file,
        map_file,
        containers=(),
        origin=(0.0, 0.0, 0.0),
        x_axis=(1.0, 0.0, 0.0),
        y_axis=(0.0, 1.0, 0.0),
    ):
        self.step_file = Path(step_file)
        self.map_file = Path(map_file)
        self.containers = tuple(containers)
        self.origin = np.asarray(origin, dtype=float)
        self.x_axis = np.asarray(x_axis, dtype=float)
        self.y_axis = np.asarray(y_axis, dtype=float)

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
        names = [[node.label.replace("/", "-").strip() or "Unnamed" for node in leaf.path] for leaf in leaves]

        # Paths leave out the assemblies that everything is in, since those are the whole vehicle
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

        frame = Plane(origin=tuple(self.origin / MILLIMETER), x_dir=tuple(x), z_dir=tuple(z))

        return Location(frame).inverse()


    # ---- Map File ---- #
    def _save(self, shapes):

        boxes = {path: [solid.bounding_box() for solid in solids] for path, solids in shapes.items()}
        every_box = [box for group in boxes.values() for box in group]

        # Every part is cut at the same places along the vehicle
        edges = np.linspace(
            min(box.min.X for box in every_box),
            max(box.max.X for box in every_box),
            SLICES + 1,
        )

        tables = {"parts": {}, "containers": {}, "slices": {}}

        for number, (path, solids) in enumerate(shapes.items(), start=1):

            print(f"\rMeasuring {number} of {len(shapes)}", end="", flush=True)

            volume, center, inertia = combine([measure(solid) for solid in solids])
            table = "containers" if path.split("/")[-1] in self.containers else "parts"

            add_row(
                tables[table],
                path=path,
                count=len(solids),
                volume=volume,
                center=center,
                inertia_per_density=inertia,
            )

            for aft, fore, (volume, center, inertia) in cut(solids, boxes[path], edges):
                add_row(
                    tables["slices"],
                    path=path,
                    aft=aft * MILLIMETER,
                    fore=fore * MILLIMETER,
                    volume=volume,
                    center=center,
                    inertia_per_density=inertia,
                )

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
            file.attrs["units"] = "m, m^3, and m^5 for inertia per density"

        parts, containers = len(tables["parts"].get("path", [])), len(tables["containers"].get("path", []))
        print(f"\rWrote {parts} parts and {containers} containers to {self.map_file}")


# ---- One More Row in a Table ---- #
def add_row(table, **row):
    for column, value in row.items():
        table.setdefault(column, []).append(value)


# ---- The Solids at One Path, Cut Across the x Axis, From Aft to Fore ---- #
def cut(solids, boxes, edges):

    from build123d import Box, Pos

    slices = []

    for aft, fore in zip(edges[:-1], edges[1:]):

        pieces = []

        for solid, box in zip(solids, boxes):

            if box.max.X <= aft or box.min.X >= fore:
                continue

            # Small parts often fit in one slice, and then there is nothing to cut
            if box.min.X >= aft and box.max.X <= fore:
                pieces.append(measure(solid))
                continue

            # Wide enough to cover the solid, which can be off to the side
            middle = box.center()
            slab = Pos((aft + fore) / 2, middle.Y, middle.Z) * Box(fore - aft, 2 * box.size.Y, 2 * box.size.Z)
            piece = solid & slab

            if piece and piece.volume > 1e-9 * solid.volume:
                pieces.append(measure(piece))

        if pieces:
            slices.append((aft, fore, combine(pieces)))

    return slices


# ---- Volume [m^3], Center [m], and Inertia About That Center for a Density of One [m^5] ---- #
def measure(solid):

    from build123d import CenterOf

    return (
        solid.volume * MILLIMETER**3,
        np.array(tuple(solid.center(CenterOf.MASS))) * MILLIMETER,
        np.array(solid.matrix_of_inertia) * MILLIMETER**5,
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

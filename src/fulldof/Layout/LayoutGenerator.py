from hashlib import sha256
from os.path import commonprefix
from pathlib import Path

import h5py
import numpy as np


MM = 1e-3       # STEP files are read in millimeters


class LayoutGenerator:
    """Reads a STEP file and saves what a Layout needs from it.

    Use it once each time the CAD changes. It is the only thing that needs the CAD reader, so the
    file it saves works anywhere.

    The body frame can be anything fixed to the structure. The origin is where it sits in the CAD
    [m], and the x and y axes are the directions they point in the CAD. The z axis follows from
    those two.

    Fluids are the names of solids that stand for the inside of a tank. They are kept apart from
    the parts and saved as Containers, with one row for each layer."""

    def __init__(
        self,
        filename,
        origin=(0.0, 0.0, 0.0),
        x_axis=(1.0, 0.0, 0.0),
        y_axis=(0.0, 1.0, 0.0),
        fluids=(),
        layers=100,
    ):
        self.filename = Path(filename)
        self.origin = np.asarray(origin, dtype=float)
        self.x_axis = np.asarray(x_axis, dtype=float)
        self.y_axis = np.asarray(y_axis, dtype=float)
        self.fluids = (fluids,) if isinstance(fluids, str) else tuple(fluids)
        self.layers = layers


    def save(self, output):
        """Read the CAD and write the layout file."""

        parts, containers = self._read()
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)

        with h5py.File(output, "w") as file:

            file.attrs["source"] = self.filename.name
            file.attrs["source_sha256"] = sha256(self.filename.read_bytes()).hexdigest()
            file.attrs["units"] = "m, m^3, and m^5 for inertia per unit density"
            file.attrs["origin"] = self.origin
            file.attrs["x_axis"] = self.x_axis
            file.attrs["y_axis"] = self.y_axis

            group = file.create_group("parts")
            group["path"] = [path for path, _ in parts]
            group["volume"] = [solid.volume * MM**3 for _, solid in parts]
            group["center"] = [center(solid) for _, solid in parts]
            group["inertia"] = [inertia(solid) for _, solid in parts]

            for path, solid in containers:
                group = file.create_group(f"containers/{path}")
                for name, column in zip(("surface", "volume", "center", "inertia"), self._fill(solid)):
                    group[name] = column

        print(f"Wrote {output}: {len(parts)} parts and {len(containers)} containers")


    def _read(self):
        """Every solid in the CAD with its path, moved into the body frame."""

        try:
            from build123d import import_step
        except ImportError:
            raise ImportError(
                'Reading a STEP file needs the CAD reader: pip3 install "FullDOF[cad]". '
                "It needs Python 3.12 or newer."
            ) from None

        if not self.filename.is_file():
            raise FileNotFoundError(f"There is no STEP file at {self.filename}")

        assembly = import_step(self.filename)
        to_body = self._to_body()

        parts = []
        containers = []
        found = set()

        leaves = assembly.leaves
        names_of = [[node.label.replace("/", "-") or "Unnamed" for node in leaf.path] for leaf in leaves]

        # Paths leave out the assemblies that everything is in, since those are the whole vehicle
        shared = len(commonprefix([names[:-1] for names in names_of]))

        for leaf, names in zip(leaves, names_of):

            path = "/".join(names[shared:])

            # Each part is placed relative to the assembly it is in
            solid = to_body * leaf.located(leaf.global_location)

            if not solid.solids():
                print(f"Skipped {path}: it has no solid")
                continue

            if not solid.is_valid or solid.volume <= 0.0:
                raise ValueError(f"{path} is not a valid solid in {self.filename.name}. Export it again.")

            if names[-1] in self.fluids:
                if names[-1] in found:
                    raise ValueError(f"There is more than one fluid called {names[-1]}")
                found.add(names[-1])
                containers.append((names[-1], solid))
            else:
                parts.append((path, solid))

        missing = set(self.fluids) - found
        if missing:
            raise ValueError(f"{self.filename.name} has no solid called {', '.join(sorted(missing))}")

        return parts, containers


    def _to_body(self):
        """Takes a solid from the CAD frame to the body frame."""

        from build123d import Location, Plane

        x, y = self.x_axis, self.y_axis

        if np.linalg.norm(np.cross(x, y)) == 0.0 or abs(x @ y) > 1e-6 * np.linalg.norm(x) * np.linalg.norm(y):
            raise ValueError("The x and y axes have to be perpendicular")

        frame = Plane(origin=tuple(self.origin / MM), x_dir=tuple(x), z_dir=tuple(np.cross(x, y)))

        return Location(frame).inverse()


    def _fill(self, solid):
        """What is below each surface as the solid fills up from the aft end."""

        from build123d import Box, Pos

        box = solid.bounding_box()
        aft, fore = box.min.X, box.max.X

        # Wide enough to cover the solid, which can be off to the side
        middle = box.center()
        width, height = 2.0 * box.size.Y, 2.0 * box.size.Z

        rows = [(aft * MM, 0.0, np.array([aft * MM, 0.0, 0.0]), np.zeros((3, 3)))]

        for surface in np.linspace(aft, fore, self.layers + 1)[1:]:

            block = Pos((aft + surface) / 2, middle.Y, middle.Z) * Box(surface - aft, width, height)
            liquid = solid & block if surface < fore else solid

            rows.append((surface * MM, liquid.volume * MM**3, center(liquid), inertia(liquid)))

        # An empty container has its center where the first drop would sit
        rows[0][2][1:] = rows[1][2][1:]

        if np.any(np.diff([volume for _, volume, *_ in rows]) <= 0.0):
            raise ValueError("A fluid has to get fuller with every layer")

        return zip(*rows)


# ---- Center of Volume [m] ---- #
def center(solid):
    from build123d import CenterOf
    return np.array(tuple(solid.center(CenterOf.MASS))) * MM


# ---- Inertia About That Center, per Unit Density [m^5] ---- #
def inertia(solid):
    return np.array(solid.matrix_of_inertia) * MM**5

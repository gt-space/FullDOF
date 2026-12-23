from fnmatch import fnmatchcase

import h5py

from .Part import Part
from .Shape import Container, Shape


class Layout:
    """Shapes of every part of a vehicle, from a file made by a LayoutGenerator.

    Pick parts by name, such as layout["Fin"]. A name can be a part or an assembly, and it means
    everything called that. Use a path to be more exact, as in "Fin Can/Fin", and * or ? to match
    more than one name, as in "* Stringer"."""

    def __init__(self, filename):

        self.filename = filename

        with h5py.File(filename, "r") as file:

            parts = file["parts"]

            self.paths = [path.decode() for path in parts["path"][()]]
            self.volume = parts["volume"][()]
            self.center = parts["center"][()]
            self.inertia = parts["inertia"][()]

            self.containers = {
                name: Container(**{column: group[column][()] for column in group})
                for name, group in file.get("containers", {}).items()
            }


    def __getitem__(self, name):
        """Every part that matches, as one Shape."""

        index = [i for i, path in enumerate(self.paths) if matches(path, name)]

        if not index:
            raise KeyError(f"{self.filename} has no part or assembly called {name!r}")

        return Shape(self.volume[index], self.center[index], self.inertia[index], [(self, i) for i in index])


    def missing(self, vehicle):
        """Paths of the parts that no Part on this vehicle covers yet."""
        covered = self._covered(vehicle)
        return [path for i, path in enumerate(self.paths) if i not in covered]


    def report(self, vehicle):
        """Print every part and which Part on this vehicle gives it a mass."""

        covered = self._covered(vehicle)

        for i, path in enumerate(self.paths):
            print(f"{path:<60}{covered.get(i, '--- no mass ---')}")

        print(f"\n{len(self.paths) - len(covered)} of {len(self.paths)} have no mass")


    def _covered(self, vehicle):
        """Name of the Part that covers each of these parts."""

        covered = {}

        for part in vehicle.component_list:

            if not isinstance(part, Part):
                continue

            for layout, i in part.shape.parts:

                if layout is not self:
                    continue

                if i in covered:
                    raise ValueError(f"{self.paths[i]} is in both {covered[i]} and {part.name}")

                covered[i] = part.name

        return covered


# ---- True if the Name Is Anywhere in the Path, One Level of the Path at a Time ---- #
def matches(path, name):

    levels = path.split("/")
    names = name.split("/")

    return any(
        all(level == pattern or fnmatchcase(level, pattern) for level, pattern in zip(levels[i:], names))
        for i in range(len(levels) - len(names) + 1)
    )

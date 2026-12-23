from fnmatch import fnmatchcase

import h5py

from .Part import Part
from .Shape import Container, Shape


class Layout:
    """Shapes of every part of a vehicle, from a file made by a LayoutGenerator.

    Pick parts by name, such as layout["Fin"]. A name can be a part or an assembly, and it means
    everything called that. Use a path to be more exact, as in "Fin Can/Fin", and * or ? to match
    more than one name, as in "* Stringer".

    Print it to see every part, and which Part on the vehicle gives it a mass."""

    def __init__(self, filename, vehicle):

        self.filename = filename
        self.vehicle = vehicle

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


    @property
    def missing(self):
        """Paths of the parts that have no mass yet."""
        return [path for path, names in zip(self.paths, self._covered()) if not names]


    @property
    def repeated(self):
        """Paths of the parts that more than one Part gives a mass to."""
        return [path for path, names in zip(self.paths, self._covered()) if len(names) > 1]


    def __str__(self):

        width = max(len(path) for path in self.paths)
        lines = [f"{'Part':<{width}}  {'Volume [L]':>10}   Mass from"]

        for path, volume, names in zip(self.paths, self.volume, self._covered()):
            source = " AND ".join(names) or "---"
            lines.append(f"{path:<{width}}  {volume * 1000.0:>10.4f}   {source}")

        lines.append(f"\n{len(self.missing)} of {len(self.paths)} parts have no mass")

        if self.repeated:
            lines.append(f"{len(self.repeated)} parts are counted more than once")

        return "\n".join(lines)


    def _covered(self):
        """For each part, the names of the Parts on the vehicle that include it."""

        covered = [[] for _ in self.paths]

        for part in self.vehicle.component_list:
            if isinstance(part, Part):
                for layout, i in part.shape.parts:
                    if layout is self:
                        covered[i].append(part.name)

        return covered


# ---- True if the Name Is Anywhere in the Path, One Level of the Path at a Time ---- #
def matches(path, name):

    levels = path.split("/")
    names = name.split("/")

    return any(
        all(level == pattern or fnmatchcase(level, pattern) for level, pattern in zip(levels[i:], names))
        for i in range(len(levels) - len(names) + 1)
    )

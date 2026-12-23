from difflib import get_close_matches

import h5py
from fullflow import Component, State, StateArray


class Layout:
    """Every part of a vehicle, from a map made by a LayoutGenerator.

    Get a part by its path, such as layout["Fin Can/Boattail"]. It is a component that is added to
    the vehicle the first time you ask for it, with these States:

        volume                  [m^3]
        center                  center of its volume, in the body frame [m]
        inertia_per_density     about that center, for a density of one [m^5]
        mass                    empty until you give it one [kg]

    Parts that you never ask for are not in the simulation. Print the layout to see every part."""

    def __init__(self, map_file, vehicle):

        self.map_file = map_file
        self.vehicle = vehicle
        self.parts = {}     # the ones that have been asked for

        with h5py.File(map_file, "r") as file:
            self.paths = [path.decode() for path in file["path"][()]]
            self.data = {name: file[name][()] for name in file if name != "path"}


    def __getitem__(self, path):

        if path not in self.parts:
            self.parts[path] = self._make_part(path)

        return self.parts[path]


    def __str__(self):

        width = max(len(path) for path in self.paths)
        lines = [f"{'Part':<{width}}  {'Count':>5}  {'Volume [L]':>10}  {'Center [m]':>28}"]

        for path, count, volume, center in zip(
            self.paths, self.data["count"], self.data["volume"], self.data["center"]
        ):
            x, y, z = center.round(4) + 0.0     # no negative zeros
            lines.append(f"{path:<{width}}  {count:>5}  {volume * 1000.0:>10.4f}  {x:>10.4f}{y:>9.4f}{z:>9.4f}")

        return "\n".join(lines)


    def slices(self, path):
        """The same part cut across the x axis, from aft to fore.

        This is how a part is spread out along the vehicle, which is what a fluid level or a beam
        needs. Slice i is between edges i and i + 1. These are fixed, so they are not States."""

        i = self._find(path)

        return {
            "edges": self.data["slice_edges"][i],
            "volumes": self.data["slice_volumes"][i],
            "centers": self.data["slice_centers"][i],
            "inertias_per_density": self.data["slice_inertias_per_density"][i],
        }


    def _make_part(self, path):

        i = self._find(path)

        part = Component(path, self.vehicle)

        part.volume = State(float(self.data["volume"][i]))
        part.center = StateArray([State(float(x)) for x in self.data["center"][i]])
        part.inertia_per_density = State(self.data["inertia_per_density"][i])
        part.mass = State().add_label(f"{path}:mass")

        return part


    def _find(self, path):

        if path not in self.paths:
            raise KeyError(self._not_found(path))

        return self.paths.index(path)


    def _not_found(self, path):

        inside = [p for p in self.paths if p.startswith(f"{path}/")]
        same_name = [p for p in self.paths if p.split("/")[-1] == path]
        close = inside or same_name or get_close_matches(path, self.paths)

        message = f"{self.map_file} has no part at {path!r}."

        if inside:
            message += " That is an assembly, and it has: "
        elif close:
            message += " Did you mean: "

        return message + ", ".join(close)

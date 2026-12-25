from difflib import get_close_matches

import h5py
import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)
from rich import box
from rich.console import Console
from rich.table import Table
from rich.text import Text
from scipy.constants import liter

from .BillOfMaterials import read_bill_of_materials
from .Container import Container
from .Inertia import offset_inertia
from .Part import Part


class Layout(Component):
    """Every part of a design, and what they add up to.

    The map comes from a LayoutGenerator and has the shapes. The bill of materials is a CSV from the
    CAD, and has the material and mass of one of each part. The masses need units, such as 2.44 kg.

    Get a part by its path, such as layout["Assembly/Part"]. It is a Part, which is added to the
    network the first time you ask for it. Its mass can be changed, and it can be turned or slid
    during a run. The totals follow.

    Use add() for a mass that the CAD leaves out. It becomes a part like the others. The path of
    every part is in layout.parts.

    A container is empty space. It is a Container, which is divided into elements for whatever goes
    in it.

    Print the layout to see everything in it.

    The mass, center of gravity and inertia are for all of it together. The first moment rate and
    the internal angular momentum come from parts that are moving, and are zero otherwise."""

    def __init__(
        self,
        name: str,
        network: Network,
        map_file: str,
        bill_of_materials: str,
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment_rate: State = None,
        internal_angular_momentum: State = None,
    ):
        self.setup()

        self._read(map_file, bill_of_materials)
        self._add_up()      # so that the totals can be read right away


    # ---- Parts ---- #
    @property
    def parts(self):
        """The path of every part."""
        return list(self._parts["path"])


    def add(self, path: str, mass: State, center: StateArray[3], inertia_per_mass: State = np.zeros((3, 3))):
        """Add a mass that is not in the CAD, under any path that is not taken.

        The mass [kg] is at the center, in the body frame [m]. It is a single point unless it has an
        inertia per mass [m^2], which is about its own center in body axes."""

        if path in self._parts["path"] or path in self._containers["path"]:
            raise ValueError(f"{self.name} already has {path!r}")

        part = Part(
            f"{self.name}/{path}",
            self.network,
            volume=0.0,
            center=center,
            inertia_per_mass=inertia_per_mass,
            material="",
            mass=mass,
        )
        part.place()        # so that it can be read right away

        row = {"path": path, "count": 1, "material": "", "volume": 0.0, "mass": part.mass.value, "center": part.center.value}

        for column, value in row.items():
            self._parts[column].append(value)

        self._components[path] = part
        self._add_up_the_rest()
        self._add_up()

        return part


    def __getitem__(self, path):

        if path not in self._components:

            if path in self._parts["path"]:
                self._components[path] = self._make_part(path)
                self._add_up_the_rest()
            elif path in self._containers["path"]:
                self._components[path] = self._make_container(path)
            else:
                raise KeyError(self._not_found(path))

        return self._components[path]


    # ---- Printing ---- #
    def __str__(self):

        # Outside of a terminal, such as in a log file, there is no width to fit in
        console = Console(force_jupyter=False)
        console.width = console.width if console.is_terminal else 140

        with console.capture() as capture:
            console.print(self._parts_table())
            if self._containers["path"]:
                console.print(self._containers_table())
            console.print(self._totals_table())

        return capture.get().rstrip("\n")


    def _parts_table(self):

        parts = self._parts
        table = new_table(f"{self.network.name} Parts", "Part", "Count", "Material", "Mass [kg]", "x [m]", "y [m]", "z [m]")
        assembly = None

        rows = zip(parts["path"], parts["count"], parts["material"], parts["mass"], parts["center"])
        assemblies = [path.split("/")[0] for path in parts["path"]]

        # An added part goes with the others in its assembly
        for path, count, material, mass, center in sorted(rows, key=lambda row: assemblies.index(row[0].split("/")[0])):

            if path in self._components:
                self._components[path].place()
                mass = self._components[path].mass.value
                center = self._components[path].center_of_gravity.value

            if assembly not in (None, path.split("/")[0]):
                table.add_section()

            assembly = path.split("/")[0]
            material = Text(material) if material else Text("none", style="yellow")

            table.add_row(path_text(path), str(count), material, f"{mass:.3f}", *position_text(center))

        # Some CAD programs give a part a made up mass until it has a material. Added ones have no volume.
        if any(volume and not material for volume, material in zip(parts["volume"], parts["material"])):
            table.caption = "Some parts have no material. Check that their masses are right."

        return table


    def _containers_table(self):

        containers = self._containers
        table = new_table(f"{self.network.name} Containers", "Container", "Volume [L]", "x [m]", "y [m]", "z [m]")

        for path, volume, center in zip(containers["path"], containers["volume"], containers["center"]):
            table.add_row(path_text(path), f"{volume / liter:.3f}", *position_text(center))

        return table


    def _totals_table(self):

        self._add_up()

        table = new_table(f"{self.network.name} Totals", "", "", "x", "y", "z")
        table.add_row(Text("Mass [kg]"), f"{self.mass.value:.3f}")
        table.add_row(Text("Center of gravity [m]"), "", *position_text(self.center_of_gravity.value))
        table.add_row(Text("Inertia [kg m^2]"), "", *(f"{moment:.2f}" for moment in np.diag(self.inertia.value)))

        return table


    # ---- Totals ---- #
    def evaluate_states(self):

        self._add_up()

        first_moment_rate = np.zeros(3)
        internal_angular_momentum = np.zeros(3)

        for part in self._live_parts:
            first_moment_rate = first_moment_rate + part.first_moment_rate.value
            internal_angular_momentum = internal_angular_momentum + part.internal_angular_momentum.value

        self.first_moment_rate.value = first_moment_rate
        self.internal_angular_momentum.value = internal_angular_momentum


    def _add_up(self):

        # Parts that were never asked for do not change, so they are already added up
        mass = self._rest_mass
        first_moment = self._rest_first_moment
        inertia_about_origin = self._rest_inertia

        for part in self._live_parts:
            center = part.center_of_gravity.value
            mass = mass + part.mass.value
            first_moment = first_moment + part.mass.value * center
            inertia_about_origin = inertia_about_origin + part.inertia.value + offset_inertia(part.mass.value, center)

        center_of_gravity = first_moment / mass

        self.mass.value = mass
        self.center_of_gravity.value = center_of_gravity
        self.inertia.value = inertia_about_origin - offset_inertia(mass, center_of_gravity)


    def _add_up_the_rest(self):
        """Add up every part that has not been asked for, about the origin."""

        parts = self._parts
        rest = [i for i, path in enumerate(parts["path"]) if path not in self._components]

        self._live_parts = [self._components[path] for path in parts["path"] if path in self._components]
        self._rest_mass = float(sum(parts["mass"][i] for i in rest))
        self._rest_first_moment = np.zeros(3)
        self._rest_inertia = np.zeros((3, 3))

        for i in rest:
            mass, center = parts["mass"][i], parts["center"][i]
            density = mass / parts["volume"][i]
            self._rest_first_moment += mass * center
            self._rest_inertia += density * parts["inertia_per_density"][i] + offset_inertia(mass, center)


    # ---- Making Components ---- #
    def _make_part(self, path):

        parts = self._parts
        i = parts["path"].index(path)

        part = Part(
            f"{self.name}/{path}",
            self.network,
            volume=float(parts["volume"][i]),
            center=parts["center"][i],
            inertia_per_mass=parts["inertia_per_density"][i] / parts["volume"][i],
            material=parts["material"][i],
            mass=parts["mass"][i],
        )
        part.place()        # so that it can be read right away

        return part


    def _make_container(self, path):

        i = self._containers["path"].index(path)
        divided = {}

        # A map that was made before there were elements has none
        if self._elements:
            volume = rows_of(self._elements, "volume", i)

            divided = {
                "elements": rows_of(self._elements, "center", i),
                "element_volume": volume,
                "element_inertia_per_mass": rows_of(self._elements, "inertia_per_density", i) / volume[:, None, None],
                "neighbors": rows_of(self._neighbors, "pair", i),
                "neighbor_area": rows_of(self._neighbors, "area", i),
            }

        return Container(
            f"{self.name}/{path}",
            self.network,
            volume=float(self._containers["volume"][i]),
            center=self._containers["center"][i],
            **divided,
        )


    # ---- Reading Files ---- #
    def _read(self, map_file, bill_of_materials):

        with h5py.File(map_file, "r") as file:
            self._parts = read_table(file["parts"])
            self._containers = read_table(file["containers"])
            self._elements = read_table(file["elements"]) if "elements" in file else {}
            self._neighbors = read_table(file["neighbors"]) if "neighbors" in file else {}

        names = [path.split("/")[-1] for path in self._parts["path"]]
        listed = read_bill_of_materials(bill_of_materials, names)
        missing = sorted({name for name in names if listed.get(name, (None, ""))[0] is None})

        if missing:
            raise ValueError(f"These parts have no mass in {bill_of_materials}: {', '.join(missing)}")

        self._parts["mass"] = [listed[name][0] * int(n) for name, n in zip(names, self._parts["count"])]
        self._parts["material"] = [listed[name][1] for name in names]

        if not sum(self._parts["mass"]) > 0.0:
            raise ValueError(f"Every part in {bill_of_materials} has a mass of zero")

        self._components = {}       # the ones that have been asked for
        self._add_up_the_rest()


    def _not_found(self, path):

        paths = self._parts["path"] + self._containers["path"]

        inside = [p for p in paths if p.startswith(f"{path}/")]
        same_name = [p for p in paths if p.split("/")[-1] == path]
        close = inside or same_name or get_close_matches(path, paths)

        message = f"There is no part at {path!r}."

        if inside:
            message += " That is an assembly, and it has: "
        elif close:
            message += " Did you mean: "

        return message + ", ".join(close)


# ---- One Table of the Map ---- #
def read_table(group):

    table = {column: list(group[column][()]) for column in group}
    table["path"] = [path.decode() for path in table.get("path", [])]

    for column in ("volume", "center"):
        table.setdefault(column, [])

    return table


# ---- What Belongs to One Container ---- #
def rows_of(table, column, container):
    return np.array([row for row, owner in zip(table.get(column, []), table.get("container", [])) if owner == container])


# ---- Pieces of a Printed Table ---- #
def new_table(title, first, *others):

    # Text() keeps rich from reading the [kg] in a heading as formatting
    table = Table(title=Text(title), box=box.SIMPLE_HEAVY, header_style="bold")
    table.add_column(Text(first), overflow="fold")

    for heading in others:
        table.add_column(Text(heading), justify="left" if heading == "Material" else "right")

    return table


def path_text(path):
    assembly, slash, name = path.rpartition("/")
    return Text.assemble((assembly + slash, "dim"), name)


def position_text(position):
    return [f"{value:.3f}" for value in np.round(position, 3) + 0.0]      # no negative zeros

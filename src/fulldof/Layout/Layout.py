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

from .BillOfMaterials import read_bill_of_materials
from .Inertia import offset_inertia
from .Part import Part


class Layout(Component):
    """Every fixed part of a vehicle, and what they add up to.

    The map comes from a LayoutGenerator and has the shapes. The bill of materials is a CSV from the
    CAD, and has the material and mass of one of each part. The masses need units, such as 2.44 kg.

    Get a part by its path, such as layout["Fin Can/Boattail"]. It is a Part, which is added to the
    vehicle the first time you ask for it. Its mass can be changed, and it can be turned or slid
    during the flight. The totals follow.

    A container only has a volume and a center. Print the layout to see everything in it.

    The unmodeled mass is whatever the CAD leaves out, such as paint, glue and wiring. It is spread
    out in the same way as the parts, and the offset moves it away from their center of gravity.

    The mass, center of gravity and inertia are for all of it together. The first moment rate and
    the internal angular momentum come from parts that are moving, and are zero otherwise."""

    def __init__(
        self,
        name: str,
        network: Network,
        map_file: str,
        bill_of_materials: str,
        unmodeled_mass: State = 0.0,
        unmodeled_mass_offset: StateArray[3] = (0.0, 0.0, 0.0),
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

        for path, count, material, mass, center in zip(
            parts["path"], parts["count"], parts["material"], parts["mass"], parts["center"]
        ):
            if path in self._components:
                self._components[path].place()
                mass = self._components[path].mass.value
                center = self._components[path].center_of_gravity.value

            if assembly not in (None, path.split("/")[0]):
                table.add_section()

            assembly = path.split("/")[0]
            material = Text(material) if material else Text("none", style="yellow")

            table.add_row(path_text(path), str(count), material, f"{mass:.3f}", *position_text(center))

        # Some CAD programs give a part a made up mass until it has a material
        if "" in parts["material"]:
            table.caption = "Some parts have no material. Check that their masses are right."

        return table


    def _containers_table(self):

        containers = self._containers
        table = new_table(f"{self.network.name} Containers", "Container", "Volume [L]", "x [m]", "y [m]", "z [m]")

        for path, volume, center in zip(containers["path"], containers["volume"], containers["center"]):
            table.add_row(path_text(path), f"{volume * 1000.0:.3f}", *position_text(center))

        return table


    def _totals_table(self):

        self._add_up()

        table = new_table(f"{self.network.name} Totals", "", "", "x", "y", "z")
        table.add_row(Text("Unmodeled mass [kg]"), f"{self.unmodeled_mass.value:.3f}")
        table.add_row(Text("Mass [kg]"), f"{self.mass.value:.3f}")
        table.add_row(Text("Center of gravity [m]"), "", *position_text(self.center_of_gravity.value))
        table.add_row(Text("Inertia [kg m^2]"), "", *(f"{moment:.2f}" for moment in np.diag(self.inertia.value)))

        return table


    # ---- Totals ---- #
    def evaluate_states(self):

        self._add_up()

        first_moment_rate = np.zeros(3)
        internal_angular_momentum = np.zeros(3)
        mass = self.mass.value - self.unmodeled_mass.value

        for part in self._live_parts:
            first_moment_rate = first_moment_rate + part.first_moment_rate.value
            internal_angular_momentum = internal_angular_momentum + part.internal_angular_momentum.value

        self.first_moment_rate.value = self.mass.value / mass * first_moment_rate
        self.internal_angular_momentum.value = self.mass.value / mass * internal_angular_momentum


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
        inertia = inertia_about_origin - offset_inertia(mass, center_of_gravity)

        # Spread like the parts, so it adds to the inertia in the same proportion
        unmodeled_mass = self.unmodeled_mass.value
        offset = self.unmodeled_mass_offset.value
        total = mass + unmodeled_mass

        self.mass.value = total
        self.center_of_gravity.value = center_of_gravity + unmodeled_mass / total * offset
        self.inertia.value = inertia * total / mass + offset_inertia(mass * unmodeled_mass / total, offset)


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

        container = Component(f"{self.name}/{path}", self.network)

        container.volume = State(float(self._containers["volume"][i]))
        container.center = StateArray(self._containers["center"][i])

        return container


    # ---- Reading Files ---- #
    def _read(self, map_file, bill_of_materials):

        with h5py.File(map_file, "r") as file:
            self._parts = read_table(file["parts"])
            self._containers = read_table(file["containers"])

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

    table = {column: group[column][()] for column in group}
    table["path"] = [path.decode() for path in table.get("path", [])]

    for column in ("volume", "center"):
        table.setdefault(column, [])

    return table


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

"""
Airframe aerodynamics map: normal and axial load along the body for the current layout.

Run: python -m Generators.AerodynamicsMapGenerator

Reads the layout map and the RASAero II deck, Resources/dragmodel.h5. The deck covers a whole
family of vehicles and is too large for the repository, so it has to be added by hand to
regenerate this map. Flights only read the generated map.

The deck gives a normal force slope and a center of pressure for each part of the vehicle, and
the drag split by source. Each part is spread along the body under the deck's own assumptions,
then lumped onto evenly spaced stations in a way that keeps its total force and first moment.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np
from scipy.constants import inch
from scipy.interpolate import RegularGridInterpolator

from .MapData import write_map

import CONFIGURATION as CONFIG


# ---- Files ---- #
ROOT = Path(__file__).resolve().parents[1]
FILENAME = ROOT / CONFIG.AERODYNAMICS_MAP
LAYOUT = ROOT / CONFIG.LAYOUT_MAP
DECK = ROOT / CONFIG.DRAG_DECK

# ---- Map Settings ---- #
STATIONS = 200          # in the map
FINE_STATIONS = 4000    # used to integrate the load shapes

# ---- Deck Conventions ---- #
NOSE_PROFILES = {"von_karman": "vonkarman", "ogive": "ogive", "conical": "conical"}
FIN_COUNT = 4
TRANSONIC = (0.9, 1.05)  # RASAero II blends its results linearly in Mach between these

# Layout values that set the aerodynamics. They are copied into the map so that a flight can
# tell whether the map still matches the layout.
LAYOUT_VALUES = (
    "geometry/features/airframe/length",
    "geometry/features/airframe/diameter",
    "geometry/features/nosecone/profile",
    "geometry/features/nosecone/length",
    "geometry/features/boattail/length",
    "geometry/features/boattail/aft_diameter",
    "geometry/features/fins/count",
    "geometry/features/fins/root_chord",
    "geometry/features/fins/tip_chord",
    "geometry/features/fins/span",
    "geometry/features/fins/thickness",
    "geometry/features/fins/tip_leading_edge_offset",
    "geometry/features/fins/root_leading_edge_station",
    "ports/nozzle_exit/area",
)


# ---- Layout ---- #
def read_layout():
    """Layout values by path, and the same vehicle in the deck's variables and inches."""
    with h5py.File(LAYOUT, "r") as file:
        missing = [path for path in LAYOUT_VALUES if path not in file]
        if missing:
            raise ValueError(f"The deck describes a finned rocket, and the layout has no {', '.join(missing)}")
        values = {path: file[path][()] for path in LAYOUT_VALUES}

    airframe, nosecone, boattail, fins = (
        {path.rsplit("/", 1)[1]: value for path, value in values.items() if f"/{group}/" in path}
        for group in ("airframe", "nosecone", "boattail", "fins")
    )

    profile = nosecone["profile"]
    profile = profile.decode() if isinstance(profile, bytes) else str(profile)

    if profile not in NOSE_PROFILES:
        raise ValueError(f"The deck has no {profile!r} nose; it covers {sorted(NOSE_PROFILES)}")
    if fins["count"] != FIN_COUNT:
        raise ValueError(f"The deck covers {FIN_COUNT} fins, not {fins['count']}")

    # The deck only covers fins that end at the aft plane or at the start of the boattail.
    fin_end = fins["root_leading_edge_station"] + fins["root_chord"]
    if np.isclose(fin_end, airframe["length"]):
        on_boattail = True
    elif np.isclose(fin_end, airframe["length"] - boattail["length"]):
        on_boattail = False
    else:
        raise ValueError("The deck needs the fin root to end at the aft plane or at the start of the boattail")

    vehicle = {
        "omld": airframe["diameter"] / inch,
        "length": airframe["length"] / inch,
        "fineness": nosecone["length"] / airframe["diameter"],
        "boattail_aft": boattail["aft_diameter"] / inch,
        "boattail_length": boattail["length"] / inch,
        "exit": 2 * np.sqrt(values["ports/nozzle_exit/area"] / np.pi) / inch,
        "span": fins["span"] / inch,
        "root": fins["root_chord"] / inch,
        "tip": fins["tip_chord"] / inch,
        "sweep_fraction": fins["tip_leading_edge_offset"] / (fins["root_chord"] - fins["tip_chord"]),
        "thickness": fins["thickness"] / inch,
    }
    return values, {name: float(value) for name, value in vehicle.items()}, NOSE_PROFILES[profile], on_boattail


# ---- Deck ---- #
class Deck:
    """The deck evaluated for one vehicle. Lengths are in inches and slopes are per radian."""

    def __init__(self, file, vehicle, nose, finish):
        self.file = file
        self.vehicle = vehicle
        self.bounds = {axis["name"]: (axis["low"], axis["high"]) for axis in json.loads(file.attrs["space"])["axes"]}
        self.check_range()

        self.mach = file["mach"][()]
        self.alpha = np.radians(file["alpha"][()])
        machs = len(self.mach)

        # Area-referenced values are stored on a fixed area; this returns them to the vehicle's own.
        scale = (vehicle["omld"] / float(file.attrs["d0"]))**2

        # Drag at zero angle of attack, engine off, and what a firing engine takes off the base drag
        fins = self.grid(file[f"fins/{finish}"], "delta")[:, 0]
        self.drag = (self.polynomial(file[f"body/{nose}_{finish}"]).reshape(machs, -1)[:, 0] + fins) / scale
        self.power_on_credit = file["power_on/ladder"][()] * (vehicle["exit"] / vehicle["omld"])**2
        self.drag_parts = self.split_drag(file["casplit"], file[f"casplit/{nose}_{finish}"], fins, scale)

        # Normal force slope and center of pressure of each part
        group = file[f"bodyparts/{nose}"]
        columns = json.loads(group.attrs["columns"])
        values = self.polynomial(group)
        self.parts = dict(zip(columns, values[:machs * len(columns)].reshape(machs, -1).T))
        self.viscous = values[machs * len(columns):].reshape(machs, -1) / scale

        group = file["finparts/grid"]
        self.parts.update(zip(json.loads(group.attrs["columns"]), self.grid(group, "vals").T))
        for name in self.parts:
            if name.endswith("_cna"):
                self.parts[name] = self.parts[name] / scale

        self.correct_short_tube(file["shorttube"])
        self.move_fins(group.attrs)

    def check_range(self):
        for name in self.bounds:
            low, high = self.limits(name)
            if not low - 1e-6 <= self.vehicle[name] <= high + 1e-6:
                raise ValueError(f"{name} = {self.vehicle[name]:.4f} is outside the deck's range, {low:.4f} to {high:.4f}")

    def limits(self, name):
        """A bound is a number, another variable's value, or [factor, variable]."""
        def value(bound):
            if isinstance(bound, str):
                return self.vehicle[bound]
            if isinstance(bound, list):
                return bound[0] * self.vehicle[bound[1]]
            return float(bound)

        return tuple(value(bound) for bound in self.bounds[name])

    def unit_point(self, axes):
        limits = [self.limits(name) for name in axes]
        return np.clip([(self.vehicle[name] - low) / (high - low) for name, (low, high) in zip(axes, limits)], 0.0, 1.0)

    def polynomial(self, group):
        """Chebyshev fit over the body variables."""
        point = 2.0 * self.unit_point(json.loads(group.attrs["axes"])) - 1.0
        powers = group["powers"][()].astype(int)
        return np.prod(np.cos(powers * np.arccos(point)), axis=1) @ group["coef"][()]

    def grid(self, group, dataset):
        """Linear interpolation over the fin variables."""
        axes = json.loads(group.attrs["axes"])
        levels = np.broadcast_to(group.attrs["levels"], len(axes))
        nodes = [np.linspace(0.0, 1.0, int(count)) for count in levels]
        return RegularGridInterpolator(nodes, group[dataset][()])(self.unit_point(axes))[0]

    def split_drag(self, split, group, fins, scale):
        """Zero-angle drag by source. The deck has no split inside the transonic blend."""
        names = json.loads(split.attrs["classes"])
        known = np.asarray(split.attrs["fit_mask"]).astype(bool)

        parts = self.polynomial(group).reshape(int(known.sum()), -1) / scale
        parts[:, names.index("fins")] += fins[known] / scale
        shares = parts / parts.sum(axis=1, keepdims=True)

        return {
            name: self.drag * np.interp(self.mach, self.mach[known], shares[:, i])
            for i, name in enumerate(names)
        }

    def correct_short_tube(self, group):
        """Scale the fin slopes for tubes shorter than the deck's reference."""
        vehicle = self.vehicle
        tube = (vehicle["length"] - vehicle["boattail_length"]) / vehicle["omld"] - vehicle["fineness"]
        axes = json.loads(group.attrs["axes"])
        nodes = [group[name][()] for name in axes]

        if tube >= nodes[axes.index("tube_d")][-1]:
            return
        if tube < nodes[axes.index("tube_d")][0]:
            raise ValueError(f"The body tube is {tube:.1f} diameters long, shorter than the deck covers")

        point = {**vehicle, "tube_d": tube, "span_cal": vehicle["span"] / vehicle["omld"]}
        point = [np.clip(point[name], values[0], values[-1]) for name, values in zip(axes, nodes)]
        factors = RegularGridInterpolator(nodes, group["k"][()])(point)[0]
        for name, factor in zip(json.loads(group.attrs["columns"]), factors.T):
            self.parts[name] = self.parts[name] * factor

    def move_fins(self, reference):
        """The fin stations are stored for a reference vehicle's length."""
        aft = self.vehicle["length"] - reference["ref_length"]
        tube = aft - self.vehicle["boattail_length"] + reference["ref_boattail_length"]
        for name in ("fin_cp", "carry_cp"):
            self.parts[name] = self.parts[name] + tube
            self.parts[f"{name}_bt"] = self.parts[f"{name}_bt"] + aft


# ---- Load Shapes ---- #
def scaled(x, shape, total):
    """Scale a shape so that it integrates to a total."""
    return shape * (total / np.trapezoid(shape, x))


def tilted(x, shape, centroid):
    """Tilt a shape linearly to move its centroid, without letting it change sign."""
    area = np.trapezoid(shape, x)
    middle = np.trapezoid(shape * x, x) / area
    tilt = (centroid - middle) / (np.trapezoid(shape * (x - middle)**2, x) / area)
    loaded = x[shape != 0]
    tilt = np.clip(tilt, -1.0 / (loaded[-1] - middle), 1.0 / (middle - loaded[0]))
    return scaled(x, shape * (1.0 + tilt * (x - middle)), area)


def hump(x, start, end, centroid):
    """Smooth load between two stations with a given centroid."""
    u = np.clip((x - start) / (end - start), 0.0, 1.0)
    middle = np.clip((centroid - start) / (end - start), 0.05, 0.95)
    if middle >= 0.5:
        return u**((3.0 * middle - 1.0) / (1.0 - middle)) * (1.0 - u)
    return u * (1.0 - u)**((2.0 - 3.0 * middle) / middle)


def lump(x, density, stations):
    """Collect a load density onto evenly spaced stations, keeping its force and first moment."""
    load = density * np.gradient(x)
    load[[0, -1]] *= 0.5
    position = x / (stations[1] - stations[0])
    index = np.minimum(position.astype(int), len(stations) - 2)
    aft = position - index
    return (np.bincount(index, load * (1.0 - aft), len(stations))
            + np.bincount(index + 1, load * aft, len(stations)))


class Body:
    """Outer profile in inches from the nose tip."""

    def __init__(self, vehicle, nose, on_boattail):
        diameter, aft = vehicle["omld"], vehicle["boattail_aft"]
        self.nose_length = vehicle["fineness"] * diameter
        self.tail_start = vehicle["length"] - vehicle["boattail_length"]
        self.length = vehicle["length"]
        self.fin_end = self.length if on_boattail else self.tail_start
        self.fin_start = self.fin_end - vehicle["root"]
        self.suffix = "_bt" if on_boattail else ""

        self.x = x = np.linspace(0.0, self.length, FINE_STATIONS)
        self.in_nose, self.in_tail = x <= self.nose_length, x >= self.tail_start
        self.diameter = np.interp(x, [self.tail_start, self.length], [diameter, aft])
        self.diameter[self.in_nose] = diameter * nose_shape(nose, x[self.in_nose] / self.nose_length, vehicle["fineness"])
        self.area_slope = np.abs(np.gradient(np.pi / 4 * self.diameter**2, x))

        # Planform areas and centroids of the nose, tube and boattail, as RASAero II takes them
        tube, tail = self.tail_start - self.nose_length, vehicle["boattail_length"]
        nose_area, nose_centroid = (1 / 2, 2 / 3) if nose == "conical" else (2 / 3, 5 / 8)
        self.planform = [
            (self.in_nose, nose_area * self.nose_length * diameter, nose_centroid * self.nose_length),
            (~self.in_nose & ~self.in_tail, tube * diameter, self.nose_length + tube / 2),
            (self.in_tail, tail * (diameter + aft) / 2,
             self.tail_start + tail * (diameter + 2 * aft) / (3 * (diameter + aft))),
        ]

        # One fin's chord-wise area: up the leading edge, along the tip, down the trailing edge
        sweep = vehicle["sweep_fraction"] * (vehicle["root"] - vehicle["tip"])
        tip_start = self.fin_start + sweep
        tip_end = tip_start + vehicle["tip"]
        self.fin_area = np.interp(x, [self.fin_start, tip_start, tip_end, max(self.fin_end, tip_end + 1e-6)],
                                  [0.0, 1.0, 1.0, 0.0], left=0.0, right=0.0)


def nose_shape(nose, u, fineness):
    """Nose diameter over body diameter at a fraction of the nose length."""
    if nose == "conical":
        return u
    if nose == "ogive":
        rho = fineness**2 + 0.25
        return 2.0 * (np.sqrt(rho**2 - (fineness * (1.0 - u))**2) + 0.5 - rho)
    theta = np.arccos(1.0 - 2.0 * u)
    return np.sqrt((theta - np.sin(2.0 * theta) / 2.0) / np.pi)


def normal_slope(deck, body, i):
    """Normal force slope per inch at one deck Mach number."""
    x, part = body.x, {name: values[i] for name, values in deck.parts.items()}

    # RASAero II's nose term includes the lift of the body behind it
    lift = part["nose_cna"] - part["nose0_cna"]
    load = tilted(x, scaled(x, body.area_slope * body.in_nose, part["nose0_cna"]), part["nose0_cp"])
    if abs(lift) > 1e-9:
        centroid = (part["nose_cna"] * part["nose_cp"] - part["nose0_cna"] * part["nose0_cp"]) / lift
        # It acts on the tube, reaching onto the nose only if its centroid is too far forward for that
        start = min(body.nose_length, (centroid - 0.05 * body.tail_start) / 0.95)
        load += scaled(x, hump(x, max(start, 0.0), body.tail_start, centroid), lift)

    if abs(part["btail_cna"]) > 1e-9:
        load += tilted(x, scaled(x, body.area_slope * body.in_tail, part["btail_cna"]), part["btail_cp"])

    for name in ("fin", "carry"):
        load += scaled(x, hump(x, body.fin_start, body.fin_end, part[f"{name}_cp{body.suffix}"]), part[f"{name}_cna"])
    return load


def axial_load(deck, body, i):
    """Axial force coefficient per inch at one deck Mach number, without the base drag."""
    x = body.x
    slope = np.gradient(body.diameter / 2, x)
    ends = body.in_nose | body.in_tail

    shapes = {
        "friction": body.diameter * np.sqrt(1.0 + slope**2) * np.maximum(x, x[1] / 2)**-0.2,
        "form": body.area_slope * ends,
        "nose wave": body.area_slope * slope**2 / (1.0 + slope**2) * body.in_nose,
        "boattail wave": body.area_slope * body.in_tail,
        "fins": body.fin_area,
    }
    return sum(scaled(x, shape, deck.drag_parts[name][i]) for name, shape in shapes.items())


def crossflow_shape(body):
    """Share of the viscous crossflow force per inch."""
    total = sum(area for _, area, _ in body.planform)
    return sum(
        tilted(body.x, scaled(body.x, body.diameter * section, area / total), centroid)
        for section, area, centroid in body.planform
    )


def crossflow_curve(deck):
    """Viscous crossflow force over sin(alpha)^2, which depends only on the crossflow Mach number."""
    sine = np.sin(deck.alpha[1:])
    crossflow_mach = np.outer(deck.mach, sine).ravel()
    coefficient = (deck.viscous[:, 1:] / sine**2).ravel()
    crossflow_mach, first = np.unique(np.round(crossflow_mach, 9), return_index=True)
    coefficient = coefficient[first]

    # Hold the end values from rest up to flow straight across the body
    return (np.r_[0.0, crossflow_mach, deck.mach[-1]],
            np.r_[coefficient[0], coefficient, coefficient[-1]])


# ---- Generate Map ---- #
def generate():
    if not DECK.is_file():
        raise FileNotFoundError(
            f"{DECK} is needed to generate the aerodynamics map. It is too large for the repository, "
            "so copy it there by hand. Flights do not need it."
        )

    print(f"Generating {FILENAME}...", flush=True)

    layout, vehicle, nose, on_boattail = read_layout()
    with h5py.File(DECK, "r") as file:
        deck = Deck(file, vehicle, nose, CONFIG.SURFACE_FINISH)
        source = {"deck": DECK.name, "solver": str(file.attrs["solver"]), "created": str(file.attrs["created"]),
                  "finish": CONFIG.SURFACE_FINISH, "conditions": "sea level at every Mach number"}

    body = Body(vehicle, nose, on_boattail)
    stations = np.linspace(0.0, body.length, STATIONS)

    normal = np.array([lump(body.x, normal_slope(deck, body, i), stations) for i in range(len(deck.mach))])
    axial = np.array([lump(body.x, axial_load(deck, body, i), stations) for i in range(len(deck.mach))])
    axial[:, -1] += deck.drag_parts["base"]

    # Inside the transonic blend, interpolate between its two ends as RASAero II does
    low, high = (int(np.argmin(np.abs(deck.mach - mach))) for mach in TRANSONIC)
    for i in range(low + 1, high):
        share = (deck.mach[i] - deck.mach[low]) / (deck.mach[high] - deck.mach[low])
        normal[i] = (1.0 - share) * normal[low] + share * normal[high]

    # Hold the lowest Mach number's coefficients down to rest
    mach = np.r_[0.0, deck.mach]
    hold = lambda values: np.concatenate((values[:1], values))
    crossflow_mach, crossflow = crossflow_curve(deck)

    mach_axis = ("mach", mach, "1")
    station_axis = ("station", stations * inch, "m", "linear")

    FILENAME.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=FILENAME.parent) as directory:
        pending = Path(directory) / FILENAME.name

        write_map(pending, "airframe", [mach_axis, station_axis],
                  {"normal_slope": hold(normal), "axial": hold(axial)}, source)
        write_map(pending, "base", [mach_axis], {"power_on_credit": hold(deck.power_on_credit)}, source)
        write_map(pending, "crossflow", [("crossflow_mach", crossflow_mach, "1")], {"coefficient": crossflow}, source)
        write_map(pending, "crossflow_shape", [station_axis],
                  {"share": lump(body.x, crossflow_shape(body), stations)}, source)

        with h5py.File(pending, "a") as file:
            for name, value, units in (
                ("area", np.pi / 4 * layout["geometry/features/airframe/diameter"]**2, "m^2"),
                ("diameter", layout["geometry/features/airframe/diameter"], "m"),
                ("maximum_angle_of_attack", deck.alpha[-1], "rad"),
            ):
                file.create_dataset(f"reference/{name}", data=value).attrs["units"] = units
            file.create_dataset("layout/paths", data=json.dumps(list(layout)))
            for path, value in layout.items():
                file.create_dataset(f"layout/{path}", data=value)

        os.replace(pending, FILENAME)

    print(f"  {FILENAME.stat().st_size / 1000:.0f} kB, {len(mach)} Mach numbers, {STATIONS} stations", flush=True)


if __name__ == "__main__":
    generate()

"""Generate the Elytra 3D layout map.

The generator is vehicle-specific; the HDF5 schema is shared by all vehicles.
The body origin is the dry CG, with +X toward the nose.
Geometric fluid moments are about the fixed dry-CG origin.

Run: python -m Generators.LayoutMapGenerator
Output: Maps/LAYOUT_MAP.h5
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np
import yaml
from thermoprop import Material

import CONFIGURATION as CONFIG


ROOT = Path(__file__).resolve().parents[1]
SIZER_CONFIG = ROOT / "Resources/Sizer_CODR_Config.yaml"
OUTPUT = ROOT / CONFIG.LAYOUT_MAP
COMPOSITE_DENSITIES = {"carbon_fiber": 1550.0}
GAUSS_POINTS, GAUSS_WEIGHTS = np.polynomial.legendre.leggauss(32)


# ---- Geometry Features ---- #
# Measurements for consumers that need more than the mesh, with their units. A layout only holds
# the ones its vehicle has, and each consumer checks for those it needs. None marks a text value.
FEATURE_UNITS = {
    "airframe/length": "m",
    "airframe/diameter": "m",
    "airframe/nose_tip_position_body": "m",
    "airframe/axis_body": "1",
    "nosecone/profile": None,
    "nosecone/length": "m",
    "boattail/length": "m",
    "boattail/aft_diameter": "m",
    "fins/count": "1",
    "fins/root_chord": "m",
    "fins/tip_chord": "m",
    "fins/span": "m",
    "fins/thickness": "m",
    "fins/tip_leading_edge_offset": "m",
    "fins/root_leading_edge_station": "m",
    "fins/cant_angle": "rad",
}


def material_density(name):
    if name in COMPOSITE_DENSITIES:
        return COMPOSITE_DENSITIES[name]
    return float(Material(name, temperature=298.15).density)


def dry_inertia_tensor(sections, dry_station, length, diameter, nose_length, boattail_length, aft_diameter):
    """Dry inertia about the dry CG, with each axial cell's mass in a thin ring at the local outer radius."""
    axial = roll = 0.0

    for mass, moment in sections.values():
        mass, moment = mass[mass > 0], moment[mass > 0]
        station = moment / mass

        radius = np.interp(station, [length - boattail_length, length], [diameter / 2, aft_diameter / 2])
        nose = station < nose_length
        radius[nose] = nose_radius(station[nose], nose_length, diameter / 2)

        axial += float(np.sum(mass * (station - dry_station)**2))
        roll += float(np.sum(mass * radius**2))

    return np.diag([roll, axial + roll / 2, axial + roll / 2])


def grid(start, length, spacing):
    if length <= 0 or spacing <= 0:
        raise ValueError("Geometric length and spacing must be positive")
    edges = np.linspace(start, start + length, max(2, int(np.ceil(length / spacing))) + 1)
    return edges


def integrate(edges, integrand):
    width = np.diff(edges)
    s = 0.5 * (edges[1:, None] + edges[:-1, None]) + 0.5 * width[:, None] * GAUSS_POINTS
    values = np.asarray(integrand(s), dtype=float)
    return 0.5 * width * np.sum(values * GAUSS_WEIGHTS[None, :], axis=1)


def uniform_mass(edges, mass):
    m = float(mass) * np.diff(edges) / (edges[-1] - edges[0])
    return m, m * (edges[:-1] + edges[1:]) / 2


def overlap(edges, fore, aft):
    lo = np.maximum(edges[:-1], fore)
    hi = np.minimum(edges[1:], aft)
    width = np.maximum(hi - lo, 0.0)
    return width, (lo + hi) / 2


def nose_radius(s, length, radius):
    theta = np.arccos(np.clip(1.0 - 2.0 * np.asarray(s) / length, -1.0, 1.0))
    return radius / np.sqrt(np.pi) * np.sqrt(np.maximum(theta - 0.5 * np.sin(2 * theta), 0.0))


def nose_shell_density(s, length, diameter, thickness, density):
    theta = np.arccos(np.clip(1.0 - 2.0 * s / length, -1.0, 1.0))
    f = np.maximum(theta - 0.5 * np.sin(2 * theta), 1.e-30)
    radius = nose_radius(s, length, diameter / 2)
    slope = diameter * np.sin(theta) / (length * np.sqrt(np.pi * f))
    return density * thickness * 2 * np.pi * radius * np.hypot(1.0, slope)


def head_area_density(s, start, length, head, radius):
    distance = np.asarray(s) - start
    barrel = length - 2 * head
    t = np.where(
        distance < head,
        (distance - head) / head,
        np.where(distance > head + barrel, (distance - head - barrel) / head, 0.0),
    )
    active = (distance < head) | (distance > head + barrel)
    root = np.sqrt(np.maximum(1.0 - t * t, 1.e-30))
    return np.where(
        active,
        2 * np.pi * radius * root * np.hypot(1.0, -radius * t / (head * root)),
        0.0,
    )


def ellipsoid_outer_radius_squared(s, start, length, head, radius):
    u = np.asarray(s) - start
    barrel = length - 2 * head
    t = np.where(
        u < head,
        (u - head) / head,
        np.where(u > head + barrel, (u - head - barrel) / head, 0.0),
    )
    return radius**2 * np.maximum(1.0 - t * t, 0.0)


def spatial_fluid_geometry(
    start,
    length,
    head,
    radius,
    passage,
    spacing,
    dry_station,
    target_volume,
    radial_bins=4,
    angular_bins=16,
):

    edges = grid(start, length, spacing)
    width = np.diff(edges)

    s = (
        0.5 * (edges[1:, None] + edges[:-1, None])
        + 0.5 * width[:, None] * GAUSS_POINTS
    )

    r2 = ellipsoid_outer_radius_squared(s, start, length, head, radius)
    available = np.maximum(r2 - passage**2, 0.0)
    x = dry_station - s
    weights = 0.5 * width[:, None] * GAUSS_WEIGHTS[None, :]

    radial = np.linspace(0.0, 1.0, radial_bins + 1)

    lo2 = (
        passage**2
        + available[:, None, :] * radial[:-1][None, :, None]
    )
    hi2 = (
        passage**2
        + available[:, None, :] * radial[1:][None, :, None]
    )

    d2 = hi2 - lo2
    d3 = hi2**1.5 - lo2**1.5
    d4 = hi2**2 - lo2**2
    w = weights[:, None, :]

    R2 = np.sum(w * d2, axis=-1)
    R3 = np.sum(w * d3, axis=-1)
    R4 = np.sum(w * d4, axis=-1)
    XR2 = np.sum(w * x[:, None, :] * d2, axis=-1)
    X2R2 = np.sum(w * x[:, None, :]**2 * d2, axis=-1)
    XR3 = np.sum(w * x[:, None, :] * d3, axis=-1)

    # Angle about the body axis, from +Y toward +Z
    theta = np.linspace(0.0, 2 * np.pi, angular_bins + 1)
    a, b = theta[:-1], theta[1:]

    area = (b - a) / 2
    cy = (np.sin(b) - np.sin(a)) / 3
    cz = (np.cos(a) - np.cos(b)) / 3
    yy = ((b - a) / 2 + (np.sin(2*b) - np.sin(2*a)) / 4) / 4
    zz = ((b - a) / 2 - (np.sin(2*b) - np.sin(2*a)) / 4) / 4
    yz = (np.sin(b)**2 - np.sin(a)**2) / 8

    volume = R2[:, :, None] * area

    first = np.empty(volume.shape + (3,))
    first[..., 0] = XR2[:, :, None] * area
    first[..., 1] = R3[:, :, None] * cy
    first[..., 2] = R3[:, :, None] * cz

    inertia = np.zeros(volume.shape + (3, 3))

    inertia[..., 0, 0] = R4[:, :, None] * (yy + zz)
    inertia[..., 1, 1] = (
        R4[:, :, None] * zz
        + X2R2[:, :, None] * area
    )
    inertia[..., 2, 2] = (
        R4[:, :, None] * yy
        + X2R2[:, :, None] * area
    )
    inertia[..., 0, 1] = inertia[..., 1, 0] = -XR3[:, :, None] * cy
    inertia[..., 0, 2] = inertia[..., 2, 0] = -XR3[:, :, None] * cz
    inertia[..., 1, 2] = inertia[..., 2, 1] = -R4[:, :, None] * yz

    volume = volume.reshape(-1)
    first = first.reshape(-1, 3)
    inertia = inertia.reshape(-1, 3, 3)

    keep = volume > max(target_volume * 1e-15, 1e-20)
    volume, first, inertia = volume[keep], first[keep], inertia[keep]

    if len(volume) == 0:
        raise ValueError("Container has no usable internal volume")

    scale = target_volume / float(np.sum(volume))

    volume *= scale
    first *= scale
    inertia *= scale

    if not np.all(np.isfinite(inertia)):
        raise ValueError("Non-finite container moments")

    return volume, first, inertia


def build_geometry(cfg):

    definitions = {s["name"]: s for s in cfg["vehicle"]["sections"]}
    spacing = float(cfg["vehicle"]["dx"])
    diameter = float(cfg["vehicle"]["OMLD"])

    nose = cfg["nosecone"]
    nose_length = diameter * float(nose["fineness_ratio"])

    sections = {}
    containers = {}

    # ---- Nosecone ---- #
    edges = grid(0.0, nose_length, spacing)

    mass = integrate(
        edges,
        lambda s: nose_shell_density(
            s,
            nose_length,
            diameter,
            float(nose["wall_thickness"]),
            material_density(nose["material"]),
        ),
    )

    moment = integrate(
        edges,
        lambda s: s * nose_shell_density(
            s,
            nose_length,
            diameter,
            float(nose["wall_thickness"]),
            material_density(nose["material"]),
        ),
    )

    nose_extra = dict(definitions["nosecone"].get("masses", {}))
    tip = float(nose_extra.pop("titanium_tip", 0.0))

    extra_mass, extra_moment = uniform_mass(edges, sum(nose_extra.values()))

    mass += extra_mass
    moment += extra_moment
    mass[0] += tip

    sections["nosecone"] = (mass, moment)

    # ---- Avionics Bay ---- #
    avi_start = nose_length - float(cfg["avi_bay"]["length"])
    edges = grid(avi_start, float(cfg["avi_bay"]["length"]), spacing)

    sections["avi_bay"] = uniform_mass(
        edges,
        sum(definitions["avi_bay"]["masses"].values()),
    )

    # ---- Vehicle Sections ---- #
    s_start = nose_length

    for name in ("COPV", "IT1", "oxidizer_tank", "IT2", "fuel_tank", "IT3", "fin_can"):

        definition = definitions[name]
        section_type = definition["type"]
        extras = float(sum(definition.get("masses", {}).values()))

        if section_type == "press_tank":

            tank = cfg["tanks"][definition["tank_id"]]

            capacity = float(tank["volume"])
            dry_catalog_mass = float(tank["mass"])

            if not (
                np.isclose(capacity, 0.055)
                and np.isclose(dry_catalog_mass, 29.5)
            ):
                raise ValueError(
                    "This COPV approximation requires the 55 L / 29.5 kg catalog tank"
                )

            outer_radius = 0.140
            vessel_length = 1.290
            overall_length = 1.354

            ratio = float(tank["ellipse_ratio"])
            outer_head = outer_radius / ratio
            barrel = vessel_length - 2 * outer_head

            lo, hi = 0.0, outer_radius

            for _ in range(70):
                inner_radius = (lo + hi) / 2
                guess = np.pi * inner_radius**2 * (
                    barrel + 4 * inner_radius / (3 * ratio)
                )

                if guess < capacity:
                    lo = inner_radius
                else:
                    hi = inner_radius

            inner_radius = (lo + hi) / 2
            inner_head = inner_radius / ratio

            bore_start = (
                s_start
                + (overall_length - vessel_length) / 2
                + outer_head
                - inner_head
            )

            bore_length = barrel + 2 * inner_head

            edges = grid(s_start, overall_length, spacing)

            mass, moment = uniform_mass(
                edges, dry_catalog_mass + extras
            )

            containers["copv"] = (
                bore_start,
                bore_length,
                inner_head,
                inner_radius,
                0.0,
                capacity,
            )

        elif section_type == "prop_tank":

            tank_id = definition["tank_id"]
            tank = cfg["tanks"][tank_id]
            advanced = cfg["advanced"]

            pressure = (
                CONFIG.OX_TANK_PRESSURE
                if tank_id == "ox_tank"
                else CONFIG.FUEL_TANK_PRESSURE
            ) * 1.1

            t_required = (
                pressure
                * diameter
                * float(advanced["tank_pressure_fos"])
                / (2 * float(advanced["weld_allowable"]))
            )

            thickness = float(
                tank.get(
                    "wall_thickness",
                    t_required + advanced["tank_wall_thickness_allowance"],
                )
            )

            inner_radius = (diameter - 2 * thickness) / 2
            head = inner_radius / float(tank["ellipse_ratio"])

            passage = float(tank["passthrough_diameter"]) / 2
            passage_wall = float(tank["passthrough_wall_thickness"])

            if not 0 <= passage < inner_radius:
                raise ValueError(f"{tank_id}: invalid pass-through radius")

            beta = np.sqrt(1.0 - (passage / inner_radius)**2)

            heads_volume = (
                4 / 3 * np.pi * inner_radius**2 * head * beta**3
            )

            barrel_area = np.pi * (inner_radius**2 - passage**2)

            liquid_density = (
                CONFIG.OX_REFERENCE_DENSITY
                if tank_id == "ox_tank"
                else CONFIG.FUEL_REFERENCE_DENSITY
            )

            capacity = (
                float(tank["propellant_mass"])
                / liquid_density
                * float(tank["ullage_factor"])
            )

            barrel = (capacity - heads_volume) / barrel_area

            if barrel <= 0:
                raise ValueError(f"{tank_id}: impossible tank capacity")

            length = barrel + 2 * head
            edges = grid(s_start, length, spacing)

            rho = material_density(tank["material"])

            outer_radius = diameter / 2
            outer_head = outer_radius / float(tank["ellipse_ratio"])

            head_area = 4 * np.pi * (
                (
                    outer_radius**3.2
                    + 2 * (outer_radius * outer_head)**1.6
                ) / 3
            )**(1 / 1.6)

            head_mass = (
                rho
                * head_area
                * thickness
                * float(advanced["endcap_mass_multiplier"])
            )

            head_cells = integrate(
                edges,
                lambda s: head_area_density(
                    s, s_start, length, head, outer_radius
                ),
            )

            head_moment = integrate(
                edges,
                lambda s: s * head_area_density(
                    s, s_start, length, head, outer_radius
                ),
            )

            if head_cells.sum() <= 0:
                raise ValueError(f"{tank_id}: missing endcap surface area")

            head_scale = head_mass / head_cells.sum()
            widths, mids = overlap(
                edges, s_start + head, s_start + head + barrel
            )

            barrel_line_mass = (
                rho * np.pi
                * (outer_radius**2 - (outer_radius - thickness)**2)
            )

            tube_line_mass = (
                rho * np.pi
                * (passage**2 - (passage - passage_wall)**2)
            )

            mass = (
                head_cells * head_scale
                + (barrel_line_mass + tube_line_mass) * widths
            )

            moment = (
                head_moment * head_scale
                + (barrel_line_mass + tube_line_mass) * widths * mids
            )

            extra_mass, extra_moment = uniform_mass(edges, extras)

            mass += extra_mass
            moment += extra_moment

            containers[
                "oxidizer_tank" if tank_id == "ox_tank" else "fuel_tank"
            ] = (
                s_start,
                length,
                head,
                inner_radius,
                passage,
                capacity,
            )

        elif section_type == "fin_can":

            fin = cfg["fin_can"]
            length = float(fin["boattail_length"])

            edges = grid(s_start, length, spacing)
            centers = (edges[:-1] + edges[1:]) / 2

            radius = (
                diameter / 2
                + (centers - s_start)
                * (
                    float(fin["boattail_aft_diameter"]) / 2
                    - diameter / 2
                ) / length
            )

            thickness = float(fin["boattail_wall_thickness"])
            rho = material_density(fin["material"])

            shell = (
                np.pi
                * (radius**2 - (radius - thickness)**2)
                * np.diff(edges)
                * rho
            )

            fin_area = (
                (float(fin["root_chord"]) + float(fin["tip_chord"]))
                * float(fin["span"])
                / 2
            )

            fin_mass = (
                rho
                * fin_area
                * float(fin["fin_thickness"])
                * float(fin["fin_count"])
            )

            mass_add, moment_add = uniform_mass(
                edges, fin_mass + extras
            )

            mass = shell + mass_add
            moment = shell * centers + moment_add

        else:

            length = float(definition["length"])
            edges = grid(s_start, length, spacing)
            mass, moment = uniform_mass(edges, extras)

        sections[name] = mass, moment
        s_start = float(edges[-1])

    # ---- Engine ---- #
    fin_start = s_start - float(cfg["fin_can"]["boattail_length"])

    engine_edges = grid(
        fin_start,
        float(cfg["engine"]["length"]),
        spacing,
    )

    sections["engine"] = uniform_mass(
        engine_edges,
        float(cfg["engine"]["mass"]),
    )

    # ---- Dry Vehicle Properties ---- #
    dry_mass = sum(
        float(m.sum()) for m, _ in sections.values()
    )

    dry_station = (
        sum(float(q.sum()) for _, q in sections.values())
        / dry_mass
    )

    dry_inertia = dry_inertia_tensor(
        sections,
        dry_station,
        s_start,
        diameter,
        nose_length,
        float(cfg["fin_can"]["boattail_length"]),
        float(cfg["fin_can"]["boattail_aft_diameter"]),
    )

    # ---- Ports: Body Frame ---- #
    # Each tank drains from the aft end of its internal volume, on the body axis.
    outlets = {
        f"{name}_outlet": {
            "position_body": [dry_station - (containers[name][0] + containers[name][1]), 0.0, 0.0],
            "direction_body": [-1.0, 0.0, 0.0],
        }
        for name in ("oxidizer_tank", "fuel_tank")
    }

    ports = {
        "nozzle_exit": {
            "position_body": [
                dry_station - float(engine_edges[-1]),
                0.0,
                0.0,
            ],
            "direction_body": [-1.0, 0.0, 0.0],
            "area": CONFIG.THROAT_AREA * CONFIG.EXPANSION_RATIO,
        },
        **outlets,
    }

    return dry_mass, dry_station, dry_inertia, s_start, containers, ports, spacing


def build_surface(cfg, length, dry_station):
    vehicle, nose, fin = cfg["vehicle"], cfg["nosecone"], cfg["fin_can"]
    if nose["profile"] != "von_karman":
        raise ValueError(f"Unsupported nose profile {nose['profile']!r}")

    radius = vehicle["OMLD"] / 2
    nose_length = 2 * radius * nose["fineness_ratio"]
    tail_start = length - fin["boattail_length"]
    aft_radius = fin["boattail_aft_diameter"] / 2
    if not (0 < nose_length < tail_start < length and min(radius, aft_radius) > 0):
        raise ValueError("Invalid exterior dimensions")

    # Shared rings at the nose shoulder and both ends of the tapered section.
    theta = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    nose_stations = np.linspace(0, nose_length, 33)[1:]
    stations = np.r_[nose_stations, tail_start, length]
    radii = np.r_[nose_radius(nose_stations, nose_length, radius), radius, aft_radius]
    vertices = [[dry_station, 0., 0.]]
    faces = []
    groups = {}
    group_names = ["nosecone"] * len(nose_stations) + ["body", "boattail"]
    previous = None
    for name, station, ring_radius in zip(group_names, stations, radii):
        ring = len(vertices) + np.arange(len(circle))
        vertices.extend(np.column_stack((np.full(len(ring), dry_station - station), ring_radius * circle)))
        first_face = len(faces)
        if previous is None:
            faces.extend((0, a, b) for a, b in zip(ring, np.roll(ring, -1)))
        else:
            for a, b, c, d in zip(previous, np.roll(previous, -1), ring, np.roll(ring, -1)):
                faces.extend(((a, c, d), (a, d, b)))
        groups.setdefault(name, []).extend(range(first_face, len(faces)))
        previous = ring

    # Nominal fixed-fin layout uses the placement and sweep conventions in
    # Resources/dragmodel.py. The first fin sets the visualization roll datum.
    root, tip, span = fin["root_chord"], fin["tip_chord"], fin["span"]
    thickness, count = fin["fin_thickness"], fin["fin_count"]
    if min(root, tip, span, thickness) <= 0 or not isinstance(count, int) or count < 0:
        raise ValueError("Invalid fixed-fin dimensions or count")
    aft = length if cfg["aero"]["fins_on_boattail"] else tail_start
    fore = aft - root
    tip_fore = fore + fin["sweep_fraction"] * (root - tip)
    if fore < nose_length:
        raise ValueError("Fin extends beyond the modeled mounting surface")
    s = np.array([fore, aft, tip_fore + tip, tip_fore])
    # The tip chord is parallel to the body axis. Span is measured from the
    # root leading edge. The root follows the local outer radius.
    root_radii = np.interp([fore, aft], [tail_start, length], [radius, aft_radius])
    radial = np.r_[root_radii, np.repeat(root_radii[0] + span, 2)]
    x = dry_station - s
    for i, angle in enumerate(np.linspace(0, 2 * np.pi, count, endpoint=False)):
        start = len(vertices)
        for side in (-0.5, 0.5):
            offset = side * thickness
            y = radial * np.cos(angle) - offset * np.sin(angle)
            z = radial * np.sin(angle) + offset * np.cos(angle)
            vertices.extend(np.column_stack((x, y, z)))
        # Two broad faces and three exposed edges. The mounting face is open.
        local = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]
        for a, b in ((1, 2), (2, 3), (3, 0)):
            local.extend(((a, a + 4, b + 4), (a, b + 4, b)))
        groups[f"fin_{i + 1}"] = range(len(faces), len(faces) + len(local))
        faces.extend(tuple(start + n for n in face) for face in local)

    features = {
        "airframe/length": length,
        "airframe/diameter": 2 * radius,
        "airframe/nose_tip_position_body": [dry_station, 0.0, 0.0],
        "airframe/axis_body": [1.0, 0.0, 0.0],
        "nosecone/profile": nose["profile"],
        "nosecone/length": nose_length,
        "boattail/length": length - tail_start,
        "boattail/aft_diameter": 2 * aft_radius,
        "fins/count": count,
        "fins/root_chord": root,
        "fins/tip_chord": tip,
        "fins/span": span,
        "fins/thickness": thickness,
        "fins/tip_leading_edge_offset": tip_fore - fore,
        "fins/root_leading_edge_station": fore,
        "fins/cant_angle": float(cfg["roll"]["fin_cant"]),
    }
    return np.asarray(vertices), np.asarray(faces, dtype=np.int32), groups, features


def validate_mesh(vertices, faces, groups):
    if vertices.ndim != 2 or vertices.shape[1] != 3 or not np.isfinite(vertices).all():
        raise ValueError("Expected finite Cartesian vertices")
    if (faces.ndim != 2 or faces.shape[1] != 3 or len(faces) == 0
            or faces.dtype.kind not in "iu" or faces.min() < 0 or faces.max() >= len(vertices)):
        raise ValueError("Expected triangular faces with valid vertex indices")
    a, b, c = vertices[faces].transpose(1, 0, 2)
    if np.any(np.linalg.norm(np.cross(b - a, c - a), axis=1) == 0):
        raise ValueError("Degenerate triangle")
    if len(np.unique(np.sort(faces, axis=1), axis=0)) != len(faces):
        raise ValueError("Duplicate triangle")
    # Shared edges must have opposite traversal. Open boundary edges are valid.
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    if len(np.unique(edges, axis=0)) != len(edges):
        raise ValueError("Inconsistent winding or nonmanifold edge")
    for name, members in groups.items():
        indices = np.asarray(members)
        if (not name or "/" in name or indices.ndim != 1 or indices.dtype.kind not in "iu"
                or not len(indices) or indices.min() < 0 or indices.max() >= len(faces)
                or len(np.unique(indices)) != len(indices)):
            raise ValueError(f"Invalid face indices for group {name!r}")


def write_map(
    output,
    dry_mass,
    dry_station,
    dry_inertia,
    surface,
    joints,
    containers,
    ports,
    spacing,
    source,
):

    output.parent.mkdir(parents=True, exist_ok=True)

    with h5py.File(output, "w") as file:

        file.attrs["reference_frame"] = "body"
        file.attrs["reference_origin"] = "dry_center_of_gravity"
        file.attrs["axis_convention"] = "+X toward nose, right-handed XYZ"
        file.attrs["position_units"] = "m"
        file.attrs["dry_inertia_reference"] = "dry CG, body axes"
        file.attrs["source_config"] = source.name
        file.attrs["fill_model"] = "3D cell moments; runtime-selected settling direction"

        # ---- Vehicle ---- #
        vehicle = file.create_group("vehicle")

        vehicle.create_dataset(
            "dry_mass", data=dry_mass
        ).attrs["units"] = "kg"

        vehicle.create_dataset(
            "dry_inertia", data=dry_inertia
        ).attrs["units"] = "kg*m^2"

        vehicle.attrs["dry_inertia_source"] = "axial mass cells, thin rings at the local outer radius"
        vehicle.attrs["dry_cg_nose_station_m"] = dry_station

        vertices, faces, groups, features = surface
        validate_mesh(vertices, faces, groups)
        geometry = file.create_group("geometry")
        geometry.attrs["provenance"] = source.name + ", analytical exterior"
        geometry.attrs["approximation"] = (
            "Sharp ideal nose (32 profile segments), 64-sided rings, open aft rim. "
            "Uncanted rectangular-thickness fixed fins, equally spaced from +Y, open roots. "
            "Component surfaces are not joined at fin mounts. Canards omitted."
        )
        geometry.attrs["winding"] = "counterclockwise from outside"
        geometry.attrs["index_base"] = 0
        geometry.create_dataset("vertices", data=vertices, compression="gzip").attrs["units"] = "m"
        geometry.create_dataset("faces", data=faces, compression="gzip")
        for name, indices in groups.items():
            geometry.create_dataset(f"groups/{name}/face_indices", data=indices,
                                    dtype="i4", compression="gzip")
        if not np.allclose(features["airframe/axis_body"], [1.0, 0.0, 0.0]):
            raise ValueError("The body frame must have +X toward the nose")
        for path, value in features.items():
            units = FEATURE_UNITS[path]
            dataset = geometry.create_dataset(f"features/{path}", data=value)
            if units is not None:
                if not np.all(np.isfinite(value)):
                    raise ValueError(f"Invalid feature {path}")
                dataset.attrs["units"] = units

        for name, joint in joints.items():
            if joint["geometry_group"] not in groups:
                raise ValueError(f"{name}: unknown joint geometry group")
            record = file.create_group(f"joints/{name}")
            record.create_dataset("geometry_group", data=joint["geometry_group"])
            write_vector(record, "position_body", joint["position_body"], "m")
            write_vector(record, "axis_body", joint["axis_body"], "1")

        # ---- Fluid Containers ---- #
        group = file.create_group("containers")

        for name, (start, length, head, radius, passage, capacity) in containers.items():

            volume, first, inertia = spatial_fluid_geometry(
                start,
                length,
                head,
                radius,
                passage,
                spacing,
                dry_station,
                capacity,
            )

            if (not np.isfinite(capacity) or capacity <= 0 or np.any(volume <= 0)
                    or not np.isclose(volume.sum(), capacity, rtol=1e-10, atol=0)
                    or not np.isfinite(first).all() or not np.isfinite(inertia).all()
                    or not np.allclose(inertia, inertia.swapaxes(1, 2))):
                raise ValueError(f"{name}: invalid container moments or volume")

            g = group.create_group(name)

            g.create_dataset(
                "total_volume", data=float(np.sum(volume))
            ).attrs["units"] = "m^3"

            for key, values, units in (
                ("cell_volume", volume, "m^3"),
                ("cell_first_moment", first, "m^4"),
                ("cell_inertia", inertia, "m^5"),
            ):
                dataset = g.create_dataset(
                    key,
                    data=values,
                    compression="gzip",
                )
                dataset.attrs["units"] = units

        # ---- Ports ---- #
        port_group = file.create_group("ports")

        for name, values in ports.items():
            port = port_group.create_group(name)
            write_vector(port, "position_body", values["position_body"], "m")
            if "direction_body" in values:
                write_vector(port, "direction_body", values["direction_body"], "1")
            if "area" in values:
                area = values["area"]
                if not np.isfinite(area) or area <= 0:
                    raise ValueError(f"{name}: invalid port area")
                port.create_dataset("area", data=area).attrs["units"] = "m^2"


def write_vector(group, name, value, units):
    vector = np.asarray(value, dtype=float)
    if vector.shape != (3,) or not np.isfinite(vector).all():
        raise ValueError(f"{group.name}/{name}: invalid body vector")
    if units == "1" and not np.isclose(np.linalg.norm(vector), 1.0, rtol=0, atol=1e-10):
        raise ValueError(f"{group.name}/{name}: expected a unit vector")
    group.create_dataset(name, data=vector).attrs["units"] = units


def main():

    with SIZER_CONFIG.open("r", encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)

    mass, dry_station, dry_inertia, length, containers, ports, spacing = build_geometry(cfg)

    if not np.isfinite(mass) or mass <= 0 or not np.isfinite(dry_station):
        raise ValueError("Invalid dry mass or reference origin")

    if not np.isfinite(dry_inertia).all() or not np.allclose(dry_inertia, dry_inertia.T, rtol=0, atol=1e-12):
        raise ValueError("Dry inertia tensor must be finite and symmetric")

    if np.linalg.eigvalsh(dry_inertia).min() <= 0:
        raise ValueError("Dry inertia tensor is not positive definite")

    surface = build_surface(cfg, length, dry_station)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        pending = Path(directory) / OUTPUT.name
        write_map(pending, mass, dry_station, dry_inertia, surface,
                  cfg.get("joints", {}), containers, ports, spacing, SIZER_CONFIG)
        pending.replace(OUTPUT)

    print(f"Generated: {OUTPUT}")
    print(f"Dry mass: {mass:.6f} kg; dry CG: {dry_station:.6f} m aft of nose")

    with h5py.File(OUTPUT, "r") as file:

        for name in file["containers"]:
            v = file[f"containers/{name}/cell_volume"]
            print(
                f"  {name}: {float(np.sum(v)):.9f} m^3 "
                f"({len(v)} volume cells)"
            )

        for name in file["ports"]:
            position = file[f"ports/{name}/position_body"][()]
            print(f"  Port {name}: {position}")


if __name__ == "__main__":
    main()
"""Generate the Elytra 3D layout map.

The generator is vehicle-specific; the HDF5 schema is shared by all vehicles.
The body origin is the dry CG, with +X toward the nose (the roll axis);
+Y and +Z are lateral, right-handed.
Geometric fluid moments are about the fixed dry-CG origin.

Run: python LayoutMapGenerator.py
Output: Maps/LAYOUT_MAPS.h5
"""

from pathlib import Path

import h5py
import numpy as np
import yaml
from thermoprop import Material

import CONFIGURATION as CONFIG


ROOT = Path(__file__).resolve().parent
SIZER_CONFIG = ROOT / "Resources/Sizer_CODR_Config.yaml"
OUTPUT = ROOT / CONFIG.LAYOUT_MAP
COMPOSITE_DENSITIES = {"carbon_fiber": 1550.0}
GAUSS_POINTS, GAUSS_WEIGHTS = np.polynomial.legendre.leggauss(32)


# ---- Dry Vehicle Inertia: Dry CG [kg*m^2] ---- #
DRY_INERTIA_DRY_CG = np.array([
    [4.158555075609413, 0.0, 0.0],
    [0.0, 1950.3444055895884, 0.0],
    [0.0, 0.0, 1950.3444055895884],
])


def material_density(name):
    if name in COMPOSITE_DENSITIES:
        return COMPOSITE_DENSITIES[name]
    return float(Material(name, temperature=298.15).density)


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
    x = dry_station - s  # axial body coordinate, +X toward the nose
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

    # Angular sectors in the lateral plane: y = r cos(theta), z = r sin(theta)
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
    inertia[..., 1, 2] = inertia[..., 2, 1] = -R4[:, :, None] * yz
    inertia[..., 0, 1] = inertia[..., 1, 0] = -XR3[:, :, None] * cy
    inertia[..., 0, 2] = inertia[..., 2, 0] = -XR3[:, :, None] * cz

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

            mounting = float(
                definition.get("masses", {}).get("mounting", 0.0)
            )

            edges = grid(s_start, overall_length, spacing)

            mass, moment = uniform_mass(
                edges, dry_catalog_mass + mounting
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

    # ---- Ports: Body Frame ---- #
    ports = {
        "nozzle_exit": {
            "position_body": [
                dry_station - float(engine_edges[-1]),
                0.0,
                0.0,
            ],
        },
    }

    return dry_mass, dry_station, s_start, diameter, containers, ports, spacing


def write_map(
    output,
    dry_mass,
    dry_station,
    dry_inertia,
    length,
    diameter,
    containers,
    ports,
    spacing,
    source,
):

    output.parent.mkdir(parents=True, exist_ok=True)

    with h5py.File(output, "w") as file:

        file.attrs["schema_version"] = 3
        file.attrs["reference_frame"] = "body"
        file.attrs["reference_origin"] = "dry_center_of_gravity"
        file.attrs["axis_convention"] = "+X toward nose (roll axis), right-handed XYZ"
        file.attrs["position_units"] = "m"
        file.attrs["dry_inertia_reference"] = "dry CG, body axes"
        file.attrs["source_config"] = source.name
        file.attrs["fill_model"] = "3D cell moments; runtime-selected settling direction"

        file.create_dataset("schema_version", data=3)

        # ---- Vehicle ---- #
        vehicle = file.create_group("vehicle")

        vehicle.create_dataset(
            "dry_mass", data=dry_mass
        ).attrs["units"] = "kg"

        vehicle.create_dataset(
            "dry_inertia", data=dry_inertia
        ).attrs["units"] = "kg*m^2"

        vehicle.create_dataset(
            "length", data=length
        ).attrs["units"] = "m"

        vehicle.create_dataset(
            "body_diameter", data=diameter
        ).attrs["units"] = "m"

        vehicle.attrs["dry_inertia_source"] = "generator baseline"
        vehicle.attrs["dry_cg_nose_station_m"] = dry_station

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

        for name, geometry in ports.items():

            port = port_group.create_group(name)

            for key, value in geometry.items():

                dataset = port.create_dataset(
                    key,
                    data=np.asarray(value, dtype=float),
                )

                dataset.attrs["units"] = (
                    "m" if key == "position_body" else "1"
                )


def main():

    with SIZER_CONFIG.open("r", encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)

    mass, dry_station, length, diameter, containers, ports, spacing = build_geometry(cfg)

    dry_inertia = DRY_INERTIA_DRY_CG

    if not np.allclose(dry_inertia, dry_inertia.T, rtol=0, atol=1e-12):
        raise ValueError("Dry inertia tensor is not symmetric")

    if np.linalg.eigvalsh(dry_inertia).min() <= 0:
        raise ValueError("Dry inertia tensor is not positive definite")

    write_map(
        OUTPUT,
        mass,
        dry_station,
        dry_inertia,
        length,
        diameter,
        containers,
        ports,
        spacing,
        SIZER_CONFIG,
    )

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
# TODO(saaketh, 2027-01-13, !medium): Remove this and update fullplot
import datetime
import json
import os
from pathlib import Path

import h5py
import numpy as np


def write_map(filename, group, axes, outputs, metadata):
    """Write one rectangular-grid map group in one shot, in the same layout as fullplot.generate_map
    (readable by fullflow Map.from_hdf5).
    axes: list of (name, values, units) or (name, values, units, spacing); outputs: {name: array}.
    Other groups already in the file are kept. Writes a temporary file and renames it at the end,
    so a failed run never leaves a partial map."""
    write_maps(filename, {group: (axes, outputs, metadata)})


def write_maps(filename, maps, drop=None):
    """Write several groups at once: maps is {group: (axes, outputs, metadata)}.
    Existing groups are kept unless drop(name) is true."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)
    temporary = filename.with_name(filename.name + ".tmp")

    try:
        with h5py.File(temporary, "w") as file:

            # Keep every other group (and the file attributes) from the existing map file
            if filename.is_file():
                with h5py.File(filename, "r") as existing:
                    for key, value in existing.attrs.items():
                        if key not in ("schema_version", "fullplot_schema_version"):
                            file.attrs[key] = value
                    for name in existing:
                        if name in maps or (drop is not None and drop(name)):
                            continue
                        existing.copy(existing[name], file, name=name)
                        if isinstance(file[name], h5py.Group) and file[name].attrs.get("map_format") == "rectangular-grid-map-v1":
                            file[name].attrs["map_format"] = "rectangular-grid-map"

            file.attrs["fullplot_format"] = "fullplot-hdf5"
            file.attrs["map_schema"] = "rectangular-grid-map"
            if "created_utc" not in file.attrs:
                file.attrs["created_utc"] = now
            file.attrs["updated_utc"] = now

            for group, (axes, outputs, metadata) in maps.items():
                _write_group(file, group, axes, outputs, metadata, now)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise

    os.replace(temporary, filename)


def _write_group(file, group, axes, outputs, metadata, now):
    shape = tuple(len(axis[1]) for axis in axes)

    map_group = file.create_group(group)
    map_group.attrs["kind"] = "map"
    map_group.attrs["name"] = group
    map_group.attrs["map_format"] = "rectangular-grid-map"
    map_group.attrs["created_utc"] = now
    map_group.attrs["axis_order"] = json.dumps([axis[0] for axis in axes])
    map_group.attrs["output_names"] = json.dumps(list(outputs))
    map_group.attrs["constants"] = json.dumps({})
    map_group.attrs["metadata"] = json.dumps(metadata)

    for axis in axes:
        name, values, units = axis[:3]
        spacing = axis[3] if len(axis) > 3 else "values"

        dataset = map_group.create_dataset(f"axes/{name}", data=np.asarray(values, dtype=float))
        dataset.attrs["name"] = name
        dataset.attrs["units"] = units
        dataset.attrs["spacing"] = spacing

    for name, values in outputs.items():
        values = np.asarray(values, dtype=float)

        if values.shape != shape or not np.isfinite(values).all():
            raise ValueError(f"{group}: output '{name}' must be finite with shape {shape}, got {values.shape}")

        map_group.create_dataset(f"outputs/{name}", data=values, compression="gzip", shuffle=True)

    map_group.create_dataset("status/success", data=np.ones(shape, dtype=bool), compression="gzip")

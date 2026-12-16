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
    shape = tuple(len(axis[1]) for axis in axes)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)
    temporary = filename.with_name(filename.name + ".tmp")

    with h5py.File(temporary, "w") as file:

        # Keep every other group (and the file attributes) from the existing map file
        if filename.is_file():
            with h5py.File(filename, "r") as existing:
                for key, value in existing.attrs.items():
                    if key not in ("schema_version", "fullplot_schema_version"):
                        file.attrs[key] = value
                for name in existing:
                    if name != group:
                        existing.copy(existing[name], file, name=name)
                        if isinstance(file[name], h5py.Group) and file[name].attrs.get("map_format") == "rectangular-grid-map-v1":
                            file[name].attrs["map_format"] = "rectangular-grid-map"

        file.attrs["fullplot_format"] = "fullplot-hdf5"
        file.attrs["map_schema"] = "rectangular-grid-map"
        if "created_utc" not in file.attrs:
            file.attrs["created_utc"] = now
        file.attrs["updated_utc"] = now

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
                raise ValueError(f"Output '{name}' must be finite with shape {shape}, got {values.shape}")

            map_group.create_dataset(f"outputs/{name}", data=values, compression="gzip", shuffle=True)

        map_group.create_dataset("status/success", data=np.ones(shape, dtype=bool), compression="gzip")

    os.replace(temporary, filename)
from itertools import count
from json import dumps
from pathlib import Path

import numpy as np
from fullflow import write_tables
from fullflow.Exports import safe_group_name


class Results:
    """Select the requested scalar outputs and write one HDF5 campaign."""

    def __init__(self, vehicle, outputs):
        tracks = {record["attribute"] for record in vehicle.tracked_records()}
        options = ("initial", "final", "min", "max", "time_min", "time_max", "trace")
        self.fields = {}

        for name, stats in outputs.items():
            if name not in tracks:
                raise ValueError(f"Unknown Vehicle.track name: {name!r}")
            if isinstance(stats, str):
                stats = (stats,)
            for stat in stats:
                if stat not in options:
                    raise ValueError(f"{name}: choose from {options}")
                column = safe_group_name(name if stat == "trace" else f"{name} {stat}")
                if column in self.fields or column == "time":
                    raise ValueError(f"Duplicate or reserved output column: {column}")
                self.fields[column] = (name, stat)

    def validate(self, vehicle):
        """Check track shapes after the solver has initialized their values."""

        selected = {name for name, _ in self.fields.values()}
        for record in vehicle.tracked_records():
            name = record["attribute"]
            if name in selected and np.ndim(record["value"]):
                raise ValueError(f"{name} is an array. Select a scalar track for export.")

    def collect(self, result):
        """Keep only selected scalars and trace arrays before interprocess transfer."""

        outputs = {}
        traces = {}
        for column, (name, stat) in self.fields.items():
            track = result["tracked"][name]
            if stat == "trace":
                traces[column] = track["values"]
            else:
                outputs[column] = track[stat]

        solver = result["solver"]
        record = {
            "outputs": outputs,
            "diagnostics": {
                "final_time": solver["final_time"],
                "stop_reason": solver["stop_reason"] or "",
            },
        }
        if traces:
            record["traces"] = {"time": result["time"], **traces}
        return record

    def start(self, sampler, samples):
        """Reserve a new file and write shared definitions once."""

        for i in count():
            self.filename = Path(f"Dispersion_{i:03d}.h5" if i else "Dispersion.h5")
            try:
                self.filename.touch(exist_ok=False)
                break
            except FileExistsError:
                continue

        dispersions = []
        for name, (method, distribution, *parameters) in sampler.dispersions.items():
            dispersions.append({
                "name": name,
                "nominal": sampler.nominal[name],
                "method": method,
                "distribution": distribution,
                "parameters": dumps(parameters),
            })

        write_tables(
            self.filename,
            {
                "settings": [{"seed": sampler.seed, "samples": samples}],
                "dispersions": dispersions,
                "outputs": [{"track": name, "statistic": stat} for name, stat in self.fields.values()],
            },
            group_path="metadata",
        )

    def save_case(self, index, record):
        """Write one case, sharing a single time column across its traces."""

        tables = {
            "inputs": [record["inputs"]],
            "outputs": [record["outputs"]] if record.get("outputs") else [],
            "diagnostics": [record["diagnostics"]],
        }
        if "traces" in record:
            columns = record["traces"]
            rows = zip(*columns.values(), strict=True)
            tables["traces"] = [dict(zip(columns, row)) for row in rows]

        write_tables(self.filename, tables, group_path=f"run_{index:06d}")

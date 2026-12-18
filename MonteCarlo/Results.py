from itertools import count
from json import dumps
from pathlib import Path

import numpy as np
from fullflow import write_tables
from fullflow.Exports import safe_group_name


class Results:
    """Select scalar FullFlow summaries and save each flight in one campaign file."""

    def __init__(self, vehicle, outputs):
        tracks = {record["attribute"] for record in vehicle.tracked_records()}
        options = ("initial", "final", "min", "max", "time_min", "time_max")
        self.fields = {}

        for name, stats in outputs.items():
            if name not in tracks:
                raise ValueError(f"Unknown Vehicle.track name: {name!r}")
            if isinstance(stats, str):
                stats = (stats,)
            for stat in stats:
                if stat not in options:
                    raise ValueError(f"{name}: choose from {options} in summary mode")
                column = safe_group_name(f"{name} {stat}")
                if column in self.fields:
                    raise ValueError(f"Duplicate output column: {column}")
                self.fields[column] = (name, stat)

    def validate(self, vehicle):
        """Check track shapes after the solver has initialized their values."""

        selected = {name for name, _ in self.fields.values()}
        for record in vehicle.tracked_records():
            name = record["attribute"]
            if name in selected and np.ndim(record["value"]):
                raise ValueError(f"{name} is an array. Select a scalar track for the summary.")

    def summarize(self, result):
        """Keep only requested statistics and generic solver diagnostics."""

        outputs = {
            column: result["tracked"][name][stat]
            for column, (name, stat) in self.fields.items()
        }
        diagnostics = {
            "final_time": result["solver"]["final_time"],
            "stop_reason": result["solver"]["stop_reason"] or "",
        }
        return outputs, diagnostics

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

    def save_case(self, index, inputs, outputs, diagnostics):
        """Append one case from the parent process."""

        write_tables(
            self.filename,
            {
                "inputs": [inputs],
                "outputs": [outputs] if outputs else [],
                "diagnostics": [diagnostics],
            },
            group_path=f"run_{index:06d}",
        )

from functools import partial
from itertools import count

import numpy as np
from fullflow import write_tables
from fullflow.Exports import hdf5_path, safe_group_name

import CONFIGURATION as CONFIG
from Generators.Generate import generate

if __name__ == "__main__":
    generate()

from Flight import Solver
from Vehicle import Vehicle

from CONFIGURATION import MONTE_CARLO as MC
from MonteCarlo import Sampler, Runner


def selected_outputs():
    """Validate the requested track names and scalar summary statistics."""

    tracks = {record["attribute"] for record in Vehicle.tracked_records()}
    options = ("initial", "final", "min", "max", "time_min", "time_max")
    fields = {}

    for name, stats in MC.MONTE_CARLO_OUTPUTS.items():
        if name not in tracks:
            raise ValueError(f"Unknown Vehicle.track name: {name!r}")
        if isinstance(stats, str):
            stats = (stats,)
        for stat in stats:
            if stat not in options:
                raise ValueError(f"{name}: {stat!r} unavailable in summary mode. Choose from {options}.")
            column = safe_group_name(f"{name} {stat}")
            if column in fields:
                raise ValueError(f"Duplicate output column: {column}")
            fields[column] = (name, stat)

    return fields


def initialize():
    """Initialize the worker and check track shapes before the first case."""

    Solver.initialize(verbose=False, statistics=False)
    for record in Vehicle.tracked_records():
        name = record["attribute"]
        if name in MC.MONTE_CARLO_OUTPUTS and np.ndim(record["value"]):
            raise ValueError(f"{name} is an array. Select a scalar track for the summary.")

    return Vehicle.snapshot()


def fly(case, fields):
    """Return only selected scalar statistics and the solver's stop information."""

    result = Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=None,
        verbose=False,
        statistics=False,
        history="summary",
    )

    return {
        "outputs": {
            column: result["tracked"][name][stat]
            for column, (name, stat) in fields.items()
        },
        "final_time": result["solver"]["final_time"],
        "stop_reason": result["solver"]["stop_reason"] or "",
    }


def create_runner(lock=None):
    """Build a worker using the local network."""

    return Runner(
        uncertainties=MC.UNCERTAINTIES,
        initialize=initialize,
        restore=Vehicle.restore,
        simulate=partial(fly, fields=selected_outputs()),
    )


def save_case(case, filename):
    """Write one completed case from the parent process."""

    result = case["result"]
    if case["error"] is not None:
        diagnostics = {"error": case["error"]}
    else:
        diagnostics = {
            "final_time": result["final_time"],
            "stop_reason": result["stop_reason"],
        }

    write_tables(
        filename,
        {
            "inputs": [case["inputs"]],
            "outputs": [result["outputs"]] if result else [],
            "diagnostics": [diagnostics],
        },
        group_path=f"run_{case['case_id']:06d}",
    )


def start_file(fields):
    """Save campaign settings once, preserving earlier campaign files."""

    base = hdf5_path(MC.FILENAME)
    filename = base
    for index in count(1):
        if not filename.exists():
            break
        filename = base.with_name(f"{base.stem}_{index:03d}{base.suffix}")

    write_tables(
        filename,
        {
            "settings": [{"seed": MC.SEED, "samples": MC.SAMPLES}],
            "outputs": [{"track": name, "statistic": stat} for name, stat in fields.values()],
        },
        group_path="metadata",
    )
    if MC.STATISTICS:
        print(f"Saving Monte Carlo results to {filename}", flush=True)
        print("Summary outputs:", *fields, sep="\n  ", flush=True)
    return filename


if __name__ == "__main__":

    fields = selected_outputs()
    sampler = Sampler(MC.UNCERTAINTIES, MC.SEED)
    cases = sampler.sample(MC.SAMPLES)
    filename = start_file(fields)

    results = Runner.run_parallel(
        cases=cases,
        factory=create_runner,
        workers=MC.WORKERS,
        statistics=MC.STATISTICS,
        on_complete=partial(save_case, filename=filename),
    )

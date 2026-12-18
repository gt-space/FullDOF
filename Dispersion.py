from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import timedelta
from itertools import chain, count, islice
from json import dumps
from multiprocessing import get_context
from pathlib import Path
from time import monotonic
from zlib import crc32

import numpy as np
from fullflow import State, write_tables
from fullflow.Exports import safe_group_name

import CONFIGURATION as CONFIG
from Generators.Generate import generate

if __name__ == "__main__":
    generate()

import Vehicle as model
from Flight import Solver
from Vehicle import Vehicle


def sample_cases():
    """Draw a reproducible column per State, with its nominal value at index zero."""

    n = CONFIG.MONTE_CARLO_SAMPLES
    columns = {}
    targets = set()
    for name, (method, distribution, *parameters) in CONFIG.DISPERSIONS.items():
        target = getattr(model, name, None)
        if not isinstance(target, State) or target.is_derived or not target.is_assigned:
            raise ValueError(f"{name} must be a writable, initialized State in Vehicle.py")
        if id(target) in targets:
            raise ValueError(f"Duplicate dispersion target: {name}")
        targets.add(id(target))
        nominal = target.value
        if np.ndim(nominal) or not np.isfinite(nominal):
            raise ValueError(f"{name} must have a finite scalar nominal value")

        rng = np.random.default_rng([CONFIG.MONTE_CARLO_SEED, crc32(name.encode())])
        values = getattr(rng, distribution)(*parameters, size=n)
        if method == "offset":
            values = nominal + values
        elif method == "factor":
            values = nominal * values
        elif method != "absolute":
            raise ValueError(f"Unknown dispersion method for {name}: {method}")

        if np.shape(values) != (n,) or not np.all(np.isfinite(values)):
            raise ValueError(f"Expected one finite scalar per sample for {name}")
        columns[name] = np.concatenate(([nominal], values))

    for index in range(n + 1):
        yield index, {name: float(values[index]) for name, values in columns.items()}


def selected_outputs():
    """Resolve the selected scalar summaries against Vehicle.track names."""

    tracks = {record["attribute"] for record in Vehicle.tracked_records()}
    options = ("initial", "final", "min", "max", "time_min", "time_max")
    fields = {}
    for name, stats in CONFIG.MONTE_CARLO_OUTPUTS.items():
        if name not in tracks:
            raise ValueError(f"Unknown Vehicle.track name: {name!r}")
        if isinstance(stats, str):
            stats = (stats,)
        for stat in stats:
            if stat not in options:
                raise ValueError(f"{name}: choose from {options} in summary mode")
            column = safe_group_name(f"{name} {stat}")
            if column in fields:
                raise ValueError(f"Duplicate output column: {column}")
            fields[column] = (name, stat)
    return fields


def initialize(fields):
    """Prepare this process's solver and nominal snapshot once."""

    global _initial, _fields
    Solver.initialize(verbose=False, statistics=False)
    for record in Vehicle.tracked_records():
        name = record["attribute"]
        if name in CONFIG.MONTE_CARLO_OUTPUTS and np.ndim(record["value"]):
            raise ValueError(f"{name} is an array. Select a scalar track for the summary.")
    _initial = Vehicle.snapshot()
    _fields = fields


def fly(case):
    """Restore the model, apply absolute inputs and return a compact case record."""

    index, inputs = case
    Vehicle.restore(_initial)
    applied = {}
    try:
        for name, value in inputs.items():
            target = getattr(model, name)
            target.value = value
            applied[name] = target.value

        result = Solver.solve(
            dt=CONFIG.DT,
            t_final=CONFIG.T_FINAL,
            filename=None,
            verbose=False,
            statistics=False,
            history="summary",
        )
        outputs = {
            column: result["tracked"][name][stat]
            for column, (name, stat) in _fields.items()
        }
        diagnostics = {
            "final_time": result["solver"]["final_time"],
            "stop_reason": result["solver"]["stop_reason"] or "",
        }
    except Exception as error:
        return index, applied, {}, {"error": str(error)}

    return index, applied, outputs, diagnostics


def execute(cases, fields, nominal):
    """Yield completed flights with at most two queued cases per worker."""

    workers = CONFIG.MONTE_CARLO_WORKERS
    if workers == 1:
        initialize(fields)
        try:
            yield from map(fly, cases)
        finally:
            Vehicle.restore(_initial)
            for name, value in nominal.items():
                getattr(model, name).value = value
        return

    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=get_context("spawn"),
        initializer=initialize,
        initargs=(fields,),
    ) as pool:
        pending = {pool.submit(fly, case) for case in islice(cases, 2 * workers)}
        while pending:
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                yield future.result()
            pending.update(pool.submit(fly, case) for case in islice(cases, len(done)))


def save_metadata(nominal, fields):
    """Reserve a new campaign file and write shared definitions once."""

    for i in count():
        filename = Path(f"Dispersion_{i:03d}.h5" if i else "Dispersion.h5")
        try:
            filename.touch(exist_ok=False)
            break
        except FileExistsError:
            continue

    dispersions = []
    for name, (method, distribution, *parameters) in CONFIG.DISPERSIONS.items():
        dispersions.append({
            "name": name,
            "nominal": nominal[name],
            "method": method,
            "distribution": distribution,
            "parameters": dumps(parameters),
        })

    write_tables(
        filename,
        {
            "settings": [{"seed": CONFIG.MONTE_CARLO_SEED, "samples": CONFIG.MONTE_CARLO_SAMPLES}],
            "dispersions": dispersions,
            "outputs": [{"track": name, "statistic": stat} for name, stat in fields.values()],
        },
        group_path="metadata",
    )
    return filename


def save_case(filename, index, inputs, outputs, diagnostics):
    """Write one case from the parent process as soon as it finishes."""

    write_tables(
        filename,
        {
            "inputs": [inputs],
            "outputs": [outputs] if outputs else [],
            "diagnostics": [diagnostics],
        },
        group_path=f"run_{index:06d}",
    )


def run():
    """Execute a nominal flight and the configured dispersed flights."""

    if CONFIG.MONTE_CARLO_WORKERS < 1 or CONFIG.MONTE_CARLO_SAMPLES < 0:
        raise ValueError("Specify at least one worker and a nonnegative sample count.")

    fields = selected_outputs()
    cases = sample_cases()
    _, nominal = next(cases)
    filename = save_metadata(nominal, fields)
    print(f"Saving Monte Carlo results to {filename}", flush=True)
    print("Summary outputs:", *fields, sep="\n  ", flush=True)

    total = CONFIG.MONTE_CARLO_SAMPLES + 1
    errors = 0
    start = monotonic()
    print(f"Monte Carlo: 0/{total} (0.0%) | Elapsed: 0:00:00 | ETA: -- | Errors: 0", flush=True)

    flights = execute(chain([(0, nominal)], cases), fields, nominal)
    for completed, (index, inputs, outputs, diagnostics) in enumerate(flights, 1):
        save_case(filename, index, inputs, outputs, diagnostics)
        errors += "error" in diagnostics
        elapsed = monotonic() - start
        eta = elapsed * (total - completed) / completed
        print(
            f"Monte Carlo: {completed}/{total} ({completed / total:.1%})"
            f" | Elapsed: {timedelta(seconds=int(elapsed))}"
            f" | ETA: {timedelta(seconds=int(eta))} | Errors: {errors}",
            flush=True,
        )
    return filename


if __name__ == "__main__":
    run()

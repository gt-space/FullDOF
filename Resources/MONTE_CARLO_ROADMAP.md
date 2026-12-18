# Monte Carlo Roadmap

## Current output behavior

`Dispersion.py` always uses FullFlow's `history="summary"`. Choose scalar tracks in
`CONFIGURATION/MONTE_CARLO.py` with `MONTE_CARLO_OUTPUTS`. Use the exact `Vehicle.track()`
name and a statistic or tuple of statistics (`initial`, `final`, `min`, `max`, `time_min`,
`time_max`). Traces are unavailable in this mode. For example:

```python
MONTE_CARLO_OUTPUTS = {
    "Altitude [km]": ("max", "time_max"),
    "Wet Mass [kg]": "final",
}
```

The parent process writes one HDF5 file per campaign. The first file is `Dispersion.h5`;
subsequent campaigns use a numbered suffix if the file already exists. The `metadata`
group holds settings and output selections. Each `run_000001`-style group contains
applied inputs, selected outputs and diagnostics. Check the exported names with
`fullplot.tree("Dispersion.h5", root="/run_000001/outputs")`.

## Original proposal

The history and file layout proposals below are superseded by the behavior above.
The broader sampling and runner redesign remains a proposal.

Plan for simplifying the Monte Carlo setup on the `monte-carlo` branch: delete `MonteCarlo/`, make
the config plain data, and turn `Dispersion.py` into one self-contained script. The new version also
records each run's dispersed inputs and adds a nominal reference case, which the current setup does
not do.

**Status:** proposal. The new script was prototyped against stand-ins for `Vehicle` and `Solver`;
nothing has run on the real model yet. fullflow file and line references are for fullflow 5.0.1.

## Current setup

About 370 lines across six files:

| File | What it does |
|---|---|
| `MonteCarlo/Distributions.py` | `Normal`, `Uniform`, `Choice` distributions; `Factor`, `Offset`, `Absolute` perturbations with optional bounds |
| `MonteCarlo/Sampler.py` | Draws a seed and samples for each case |
| `MonteCarlo/Runner.py` | `Runner` class, worker globals, spawn process pool, progress printing |
| `MonteCarlo/__init__.py` | Re-exports the three modules |
| `CONFIGURATION/MONTE_CARLO.py` | Campaign settings and `UNCERTAINTIES`, built from States imported from `Vehicle` |
| `Dispersion.py` | Initializes, flies each case, and saves each run to `Dispersion.h5` under a lock |

`Sampler` draws all cases in the main process. `Runner.run_parallel` starts spawn workers. Each
worker builds its own `Runner` through the `create_runner(lock)` factory and initializes once. For
every case it restores the snapshot, applies the samples, flies, and appends its history to the
shared `Dispersion.h5` under a lock.

## Problems

1. **The inputs never reach disk.** `results = Runner.run_parallel(...)` (`Dispersion.py`, line 64)
   is never used, and `ETA_CSTAR`/`ETA_CF` aren't tracked. `Dispersion.h5` has every run's history
   but no record of which values each run used, and error messages from failed runs are lost.
   Outputs can't be related to inputs, and the worst case can't be rerun. This is the most
   important issue.
2. **The config imports the model.** `MONTE_CARLO.py` imports States from `Vehicle`, and each key
   repeats that State's name. Importing `Vehicle` opens four maps, so this file can't join
   `CONFIGURATION/__init__.py` like the other config files without every `import CONFIGURATION`
   (including in the map generators) loading the model.
3. **Most of the machinery exists for one shared output file.** The lock, `partial(fly, lock=lock)`,
   the `create_runner` factory, the `_worker`/`_initial` globals and the separate `Solver.save` call
   are there so workers can take turns writing one HDF5 file. A failed save also marks a good flight
   as failed, and a crash mid-write can damage the whole campaign file.
4. **The classes re-wrap numpy.** `Normal`, `Uniform` and `Choice` each call one numpy method.
   `Factor`, `Offset` and `Absolute` differ by one line each. `Runner` has separate serial and
   parallel paths plus a progress class.
5. **`bounds` rejects instead of resampling.** A value outside the bounds raises an error inside the
   case, so it shows up as a failed flight.
6. **Every run saves full histories** (`HISTORY = "tracked"`), a few MB each. Dispersion statistics
   mostly need one row of results per run.

## What to keep

- **Sampling in the main process.** Workers only apply numbers.
- **Initialize once per worker, restore before every case.** Applying samples after the restore
  works because fullflow's `solve()` re-runs the initial-condition solve from the current values on
  every call after the first `initialize()` (`Transient._advance` in
  `fullflow/Solvers/transient/solver.py`, around line 455).
- **Apply to a stored nominal, not the current value.** fullflow's snapshot
  (`NetworkStateSnapshot.capture` in `fullflow/Solvers/state_copy.py`) doesn't descend into derived
  States, so `restore()` never reaches `ETA_CSTAR`, which only appears inside expressions
  (`Fluids/Engine.py` lines 138, 168, 172). Without the stored nominal, each case would be offset
  from the previous case's value.

## Target layout

```
CONFIGURATION/MONTE_CARLO.py   plain data, imported into CONFIG like the other config files
Dispersion.py                  the whole campaign (about 160 lines)
MonteCarlo/                    deleted

Dispersion/                    output folder
    summary.h5                 one row per case, plus the dispersion table and settings
    run_0001.h5 ...            only if MONTE_CARLO_HISTORY = "tracked"; same layout as SixDOF.h5
```

## Configuration

`CONFIGURATION/MONTE_CARLO.py`:

```python
# ---- Campaign ---- #
MONTE_CARLO_SAMPLES     = 100           # Dispersed cases; case 0 (nominal) is added automatically
MONTE_CARLO_WORKERS     = 4             # Parallel processes; 1 runs in this process (easier to debug)
MONTE_CARLO_SEED        = 42
MONTE_CARLO_HISTORY     = None          # None: summary table only. "tracked": also save each run's histories
MONTE_CARLO_FOLDER      = "Dispersion"  # Output: summary.h5 (+ run_XXXX.h5)


# ---- Dispersions ---- #
# Key: a State in Vehicle.py.  Value: (type, distribution, parameters...)
#   type:          "offset" (nominal + x), "factor" (nominal * x), "absolute" (x)
#   distribution:  any numpy random Generator method, with its parameters:
#                  "uniform" (low, high), "normal" (mean, std), "triangular" (low, mode, high),
#                  "choice" ([value, value, ...])
DISPERSIONS = {
    "ETA_CSTAR":            ("offset", "uniform", -0.01, 0.01),
    "ETA_CF":               ("offset", "uniform", -0.01, 0.01),
}
```

Add to the end of `CONFIGURATION/__init__.py`:

```python
from .MONTE_CARLO import *
```

Notes:

- **No imports.** Keys are looked up in `Vehicle.py` at startup, so a misspelled or computed
  (derived) State fails immediately with a clear message.
- **Every numpy distribution is available.** The distribution is the name of a numpy random
  `Generator` method (`normal`, `uniform`, `triangular`, `lognormal`, `choice`, ...), so none of
  them need code of our own.
- **No name clashes.** The `MONTE_CARLO_` prefix keeps these settings from colliding with
  `FILENAME` and `STATISTICS` in `SIMULATION.py`.
- **Each campaign records its own dispersions.** Because the table is plain data, the script copies
  it into `summary.h5`.
- **What can be dispersed doesn't change:** a State in `Vehicle.py` that the model uses, as
  `ETA_CSTAR` is now.

Old to new settings:

| Old (`MONTE_CARLO.py`) | New |
|---|---|
| `SAMPLES` | `MONTE_CARLO_SAMPLES` (case 0, the nominal flight, is added) |
| `WORKERS` | `MONTE_CARLO_WORKERS` |
| `SEED` | `MONTE_CARLO_SEED` |
| `HISTORY = "tracked"` | `MONTE_CARLO_HISTORY = None` (set `"tracked"` for per-run histories) |
| `FILENAME = "Dispersion"` | `MONTE_CARLO_FOLDER = "Dispersion"` (now a folder) |
| `STATISTICS` | Removed; one progress line is always printed per case |
| `UNCERTAINTIES = {"ETA_CSTAR": Offset(ETA_CSTAR, Uniform(-0.01, 0.01))}` | `DISPERSIONS = {"ETA_CSTAR": ("offset", "uniform", -0.01, 0.01)}` |

## Dispersion.py

One script with no classes. Run from the repository root: `python Dispersion.py`.

1. **Targets.** At module level (so in every process), look up each `DISPERSIONS` key in
   `Vehicle.py` and store its nominal value.
2. **Sampling (`sample_cases`).** Each dispersion gets its own random stream, seeded by the campaign
   seed and the dispersion's name. These two lines do the job of `Distributions.py` and `Sampler.py`:

   ```python
   rng = np.random.default_rng([CONFIG.MONTE_CARLO_SEED, zlib.crc32(name.encode())])
   column = getattr(rng, distribution)(*parameters, size=CONFIG.MONTE_CARLO_SAMPLES)
   ```

   Adding or removing a dispersion leaves the others' samples unchanged, so a with/without
   comparison uses the same engine samples. Raising the sample count keeps the earlier cases. Case 0
   is the nominal flight. An unknown dispersion type, or a sampled value with the wrong shape for its
   State, fails here before anything flies.
3. **One case (`fly`).** Initialize once per process, restore the snapshot, set every dispersed
   State (to nominal for case 0), and solve. It returns one row:
   - the applied input values,
   - success or the error message,
   - final time and stop reason,
   - the min, max and final value of every scalar track.

   Apogee is the `Altitude [km] max` column, max Q is `Dynamic Pressure [psia] max`. fullflow's
   built-in `history="summary"` mode supplies these numbers, so nothing extra needs tracking. With
   `MONTE_CARLO_HISTORY = "tracked"`, the solve also writes `run_XXXX.h5`.
4. **Campaign (`if __name__ == "__main__":`).** Run the cases in a spawn process pool (or in the
   current process when `MONTE_CARLO_WORKERS = 1`), print one progress line per case, and write
   `summary.h5`. The write sits in a `finally`, so stopping the campaign early still saves the
   finished cases.

There's no lock, no factory, and no file shared between workers.

## Output: summary.h5

Written with fullflow's `write_tables`, under the `monte_carlo` group:

| Table | Contents |
|---|---|
| `cases` | One row per case: `case`, each dispersed State's applied value, `success`, `error`, `final_time`, `stop_reason`, and `<track> min`, `<track> max`, `<track> final` for every scalar track |
| `dispersions` | The `DISPERSIONS` table used: name, type, distribution, parameters, nominal value |
| `settings` | Sample count and seed |

fullflow replaces spaces and slashes in dataset names with underscores, so `Altitude [km] max` is
stored as `Altitude_[km]_max`. Failed cases have `NaN` in the result columns.

## Verification so far

Prototype run on stand-ins with the same interface as `Vehicle` and `Solver`:

- 1 worker and 3 workers produced identical tables.
- A case rigged to fail was recorded with its error message, and the campaign kept going.
- Case 0 recorded the nominal values.
- Raising the sample count from 100 to 250 left the first 100 samples unchanged for uniform, normal,
  triangular, choice and lognormal.

Not yet checked: the real fullflow solve, the HDF5 writes, and `history="summary"` on the real model.

## Trade-offs

- **Output location:** results move from one `Dispersion.h5` to a `Dispersion/` folder, and
  rerunning deletes the old `.h5` files in it.
- **Histories off by default:** per-run histories are off unless `MONTE_CARLO_HISTORY = "tracked"`;
  when on, there's one file per run.
- **No `bounds`:** for something like an efficiency that must stay under a limit, use a
  distribution that can't leave the range, such as uniform or triangular.
- **Build-time inputs still need a State first:** rail angles (which set the starting attitude) and
  values passed into components as plain numbers can't be dispersed until they're States in
  `Vehicle.py` that the model reads. That's the same limitation as today.

## Steps

### 1. Configuration - TODO
Rewrite `CONFIGURATION/MONTE_CARLO.py` as above and add `from .MONTE_CARLO import *` to
`CONFIGURATION/__init__.py`. The old `Dispersion.py` stops working after this step; steps 2–4
replace it.

Check: `python -c "import CONFIGURATION as C; print(C.DISPERSIONS)"` prints the table, and the map
generators still run.

### 2. Dispersion.py: targets and sampling - TODO
Check: print `sample_cases()` without flying. Case 0 has no samples, the values fall in their
ranges, and raising `MONTE_CARLO_SAMPLES` keeps the earlier cases.

### 3. Dispersion.py: `fly()` - TODO
Check: with `MONTE_CARLO_WORKERS = 1` and `MONTE_CARLO_SAMPLES = 2`, case 0's apogee
(`Altitude [km] max`) matches a `Flight.py` run.

### 4. Dispersion.py: process pool and summary.h5 - TODO
Check: `MONTE_CARLO_WORKERS = 4` gives the same `cases` table as `MONTE_CARLO_WORKERS = 1`.

### 5. Clean up - TODO
Delete `MonteCarlo/` and the old `Dispersion.h5`.

## Later

- **Truncated normal distributions,** if a bounded quantity needs a normal shape.
- **State hooks for build-time inputs** (for example rail inclination and heading, which set the
  initial quaternion), so they can be dispersed.

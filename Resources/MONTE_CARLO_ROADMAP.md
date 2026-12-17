# Monte Carlo Roadmap

## Goal

Run a nominal flight with `python Flight.py` or a dispersion campaign with `python Dispersion.py`. Both must use the same FullDOF components, FullFlow network, maps and transient equations.

Monte Carlo should be a separate sampling and execution layer, not a second vehicle model. Adding an uncertainty should normally require only an entry in `CONFIGURATION/MONTE_CARLO.py`. Expose an independent input as a writable State only if it is not already adjustable.

Steps 1–8 are implemented and validated for the current uncertainty inputs: distributions, configuration, sampling, sequential and parallel runners, `Dispersion.py`, native FullFlow result exports and real-flight campaign validation. Wind variability is next. Revalidate physically different initial conditions when adding those uncertainties.

Keep unit tests outside the repository; run focused checks locally.

## Design rules

- Keep the physical components independent of Monte Carlo. No stochastic versions of the vehicle, engine, tanks, dynamics or aerodynamic components.
- Keep nominal values in their existing configuration files and nominal maps in HDF5. Do not edit configuration files or source maps during a campaign.
- Use existing writable FullFlow State and StateArray references, including existing component input attributes. Do not introduce a separate parameter registry or a second set of states for uncertain inputs.
- Prefer defining shared perturbable inputs as States in `Vehicle.py`, so the Monte Carlo configuration imports from Vehicle rather than physical subsystem modules. Use the same State in all dependent expressions; do not add Monte Carlo imports to the subsystem.
- Sample independent physical inputs, not their calculated consequences. Preserve mass, geometry, fluid-property, force and moment relationships.
- A perturbation is applied to a nominal value once per case unless it explicitly describes a time-varying process.
- Do not generate random values inside a component's residual evaluation or `evaluate_states()`.
- Restore the same initial snapshot before each independent simulation. Never accumulate perturbations across cases.
- Recompute consistent initial conditions for every perturbed physical system.
- Reuse the network, solver, maps and validated solver preparation within each worker. Each worker owns its own network and solver.
- Preserve reproducibility across different worker counts and completion orders. Use the explicit multiprocessing `spawn` context for Windows, macOS and Linux compatibility.
- Do not add new dependencies for the initial implementation. Use NumPy, SciPy, h5py and Python's standard library.
- Follow FullFlow's simple, class-oriented design: short docstrings, small reusable base classes, and minimal boilerplate. Delegate validation and calculations to existing libraries; add explicit checks only for requirements specific to Monte Carlo.
- Keep FullFlow solver calls visible in `Dispersion.py`. `Runner` is independent of FullFlow, Vehicle, Flight and CONFIGURATION and receives initialization, restoration and simulation callbacks.

## Directory structure

```text
FullDOF/
    Flight.py
    Dispersion.py
    Vehicle.py

    CONFIGURATION/
        ...
        MONTE_CARLO.py

    MonteCarlo/
        __init__.py
        Distributions.py
        Sampler.py
        Runner.py

    Environment/
        ...
        Wind.py                 # Later

    Generators/
        ...
        WindMapGenerator.py     # Later

    Maps/
        ...
        WIND_MAP.h5             # Later
```

Use a single Monte Carlo configuration file initially. Split it by subsystem only if the number of uncertainty definitions eventually warrants a folder.

## Configuration

The configuration file is the user-facing definition of a dispersion campaign. It contains campaign settings, uncertainty targets and distributions. The uncertainty keys are unique names for storing samples, outputs and replaying cases; they are not a separate parameter registry.

Current configuration (illustrative uncertainty magnitudes only, not validated Elytra tolerances):

```python
from MonteCarlo import (
    Offset,
    Uniform,
)


from Vehicle import (
    ETA_CSTAR,
    ETA_CF,
)

# ---- Simulation Settings ---- #

SAMPLES     = 3
WORKERS     = 4
SEED        = 42
HISTORY     = "tracked"
FILENAME    = "Dispersion"
STATISTICS  = True


# ---- Uncertainties ---- #

UNCERTAINTIES = {
    "ETA_CSTAR": Offset(ETA_CSTAR, Uniform(-0.01, 0.01)),
    "ETA_CF": Offset(ETA_CF, Uniform(-0.01, 0.01)),
}
```

The actual uncertainty magnitudes and physical bounds must come from appropriate data, tests or engineering estimates.

`MONTE_CARLO.py` should be imported explicitly after the flight model is constructed. Do not wildcard-import it from `CONFIGURATION/__init__.py`. This avoids circular imports and leaves nominal flight execution independent of Monte Carlo.

## Adjustable model inputs

FullFlow's `Component.setup()` converts numerical constructor inputs into States. These are often already writable. Initial-condition States declared in `Vehicle.py` are also already writable.

| Existing input | Approach |
| --- | --- |
| Writable State or StateArray | Reference it directly in the Monte Carlo configuration. |
| Numerical component input wrapped by setup() | Prefer passing a shared Vehicle State to the component when exposing an input for dispersion. |
| Constant used in an import-time expression | Define a writable State in `Vehicle.py` and use it in the expression. |
| Map-derived input stored as a writable State | Modify the in-memory input, not the HDF5 map. |
| Calculated expression or component output | Do not independently perturb it; vary the independent input instead. |
| Geometry or topology change | Recompute affected geometry and dependent properties consistently; rebuild the model/map if necessary. |

For example, a nominal configurable quantity used several times within one subsystem can be defined in `Vehicle.py` as `PARAMETER = State(CONFIG.PARAMETER)`. All dependent expressions then use that same State. No separate Parameters.py file or blanket uncertainty multiplier is required.

The existing axial and normal coefficient tables are States owned by their MachTable components, so a dispersion can operate on the tables themselves. The unconditional drag multiplier has been removed from the nominal aerodynamic model.

Do not attempt to make ordinary Python floats retroactively change expressions that have already been constructed. Changing CONFIG after importing the model will not reliably change the live system.

## MonteCarlo/Distributions.py

Separate the distribution from the method of applying the sampled value.

### Distribution classes

| Distribution | Use |
| --- | --- |
| Normal(mean, std) | Uncertainty supported by a mean and standard deviation. |
| Uniform(low, high) | Known plausible interval without a preferred value. |
| TruncatedNormal(...) | Normal uncertainty subject to explicit physical bounds. |
| LogNormal(...) | Positive quantities or multiplicative uncertainty. |
| Triangular(...) | Bounded uncertainty with a most likely value. |
| Choice(values, probabilities=None) | Discrete alternatives, including atmospheric profile IDs. |

Normal, Uniform and Choice are implemented as thin wrappers around `numpy.random.Generator`. NumPy validates distribution parameters when a sample is drawn. The other distributions are deferred until needed.

### Perturbation classes

Each perturbation stores a target State reference and a distribution.

| Perturbation | Applied value |
| --- | --- |
| Factor(target, distribution) | nominal × sampled factor |
| Offset(target, distribution) | nominal + sampled offset |
| Absolute(target, distribution) | sampled value |

A categorical sample is an absolute value, for example `Absolute(WIND_PROFILE_ID, Choice(profile_ids))`. Do not treat a profile ID as a continuous interpolation coordinate.

Each implemented perturbation captures an independent copy of the nominal value, exposes `sample(rng)` to draw a raw sample, and uses `apply(sample)` to assign the transformed value to the target. All three support optional `bounds=(lower, upper)` on the applied value.

Delegate target assignment and state bounds to FullFlow. Retain only the Monte Carlo-specific checks for shape preservation, finite real numeric values, and optional perturbation bounds. Invalid distributions or assignments fail when sampled or applied rather than duplicating library validation at construction. Validate duplicate targets at the campaign level unless a deliberate joint transformation is specified.

For array targets, a scalar factor applies to the entire nominal array; vector/array uncertainty must preserve the intended shape and physical relationships. Do not independently sample each cell of a coefficient table by default.

## MonteCarlo/Sampler.py

The implemented `Sampler` reads the uncertainty definitions and generates case dictionaries using `numpy.random.Generator`. Each case receives a sequential ID and a separately recorded random seed. The same campaign seed and uncertainty definitions reproduce the same cases, independently of worker count. The sampler calls only `sample(rng)`; it never assigns State values. Duplicate target references are rejected at construction.

```python
sampler = Sampler(
    uncertainties=CONFIG.UNCERTAINTIES,
    seed=CONFIG.SEED,
)

cases = sampler.sample(CONFIG.SAMPLES)
```

Example backend representation:

```python
cases = [
    {
        "case_id": 1,
        "seed": 12345,
        "samples": {
            "ETA_CSTAR": 0.005,
            "ETA_CF": -0.003,
        },
    },
    # ...
]
```

These are sampled factors/offsets/absolute values, not copies of live States. Generate all cases independently of worker allocation. Use reproducible per-case seeds and record the realized draws. When applying a case, calculate the actual values from the restored nominal values. Store the realized scalar values as well as the raw draws where useful; large array targets can be reproduced from the nominal map and sampled transformation rather than duplicating every modified array.

Future sampling methods:

- Latin hypercube sampling via `scipy.stats.qmc.LatinHypercube`.
- Scrambled Sobol sequences via `scipy.stats.qmc.Sobol`, respecting sample-size requirements.
- Joint sampling for correlated inputs, with validated covariance/correlation assumptions.
- Explicit grid and one-at-a-time sweeps where useful.

Do not silently discard failed, invalid or inconvenient samples. Record them and distinguish input validation failures from numerical solver failures.

## MonteCarlo/Runner.py

The implemented `Runner` owns the generic simulation loop and receives the uncertainty definitions and three callbacks:

| Callback | Responsibility |
| --- | --- |
| `initialize()` | Prepare and return a nominal snapshot. |
| `restore(snapshot)` | Restore the nominal model before a case. |
| `simulate(case)` | Execute the current perturbed model, use its case ID for the output group, and return the result. |

The runner initializes once per process, restores before each case, applies its sampled inputs, and executes the simulation. Both sequential and parallel execution use `run_case(case, initial)`. The returned case dictionaries preserve the original ID, seed and samples, the simulation result and any exception message. An individual application or simulation exception does not terminate the other cases. Sequential execution restores the initial snapshot even if interrupted; parallel execution isolates each worker in its own process. Initialization or restoration failures propagate instead of continuing from an invalid baseline.

The generic runner returns results in memory and does not import FullDOF or FullFlow. The `simulate(case)` callback saves each flight using the solver's documented native export before the network is restored. The returned diagnostics and stop reasons are retained as-is; a returned result is not necessarily a successful flight.

### Initialization and snapshot reuse

FullFlow's `Transient.initialize()` solves for consistent initial conditions without integrating in time. This is not necessarily a steady-state solve; differential states can have nonzero derivatives.

The nominal initialized snapshot provides a known starting point and initial guesses. It does not imply that the nominal initial physical solution is valid after uncertainties are applied.

The current FullFlow behavior is intentional for this implementation:

- Calling `Solver.initialize()` explicitly enables consistent initialization on subsequent calls to the same solver's `solve()`.
- `Solver.solve()` consequently rechecks physical initial consistency from the current perturbed inputs.
- Every physically different case must perform the numerical consistency solve. It cannot generally be eliminated.
- The topology, maps, evaluation order, reusable solver structure and validated sparsity information can be reused.
- A solved nominal starting point may be a useful initial guess for small perturbations, but its speed benefit should be measured.

Keep the existing behavior of FullFlow; do not change its initialization API for the Monte Carlo feature.

For every worker:

1. Construct the network and load maps once.
2. Call the `initialize()` callback defined in Dispersion.py once and retain the initialized nominal snapshot.
3. Restore that snapshot for every case.
4. Apply the case's sampled values.
5. Run the `fly(case)` callback defined in Dispersion.py; FullFlow establishes consistent initial conditions, performs the transient and exports the result.
6. Save results and repeat.

Changing modeled initial conditions (for example liquid volume or temperature) must be checked against the corresponding recomputed dependent quantities. Validate this using real FullDOF flights before relying on snapshot reuse in large campaigns.

### Parallel execution

The implemented `Runner.run_parallel(cases, factory, workers=1, statistics=False)` uses `concurrent.futures.ProcessPoolExecutor` and an explicit `multiprocessing.get_context("spawn")` context. A module-level worker initializer calls the importable `create_runner(lock)` factory inside each process to resolve its local callbacks, solver, network, State references and snapshot. At `workers=1`, it invokes the sequential runner directly without starting a process pool. No callbacks bound to the parent network are transferred between processes.

When statistics are enabled, the main process reports completed cases, percentage, elapsed time, estimated remaining time and per-case exceptions. Parallel results are processed with `as_completed` so a slow earlier case does not delay reporting later cases. Returned results remain in the original input order. The terminal line updates after each completed case; redirected output receives one line per update. An intentional apogee stop is not an exception.

Submit only serializable numerical case dictionaries and stable uncertainty names to workers. Do not pickle or share live FullFlow networks or target States. Workers resolve each name against their local copy of the same uncertainty configuration.

Following the FullFlow Monte Carlo example, the solver runs without a filename but selects its unique case group in `solve()`. A shared lock created from the spawn context protects only `Solver.save(filename)`. Each result is saved before restoring the network, allowing simulation work to run concurrently.

Guard process creation with `if __name__ == "__main__":` for Windows/macOS spawn compatibility. Any requested nominal map generation must occur once before opening maps or starting workers.

## Flight.py

Nominal flight execution is unchanged. `Dispersion.py` imports the same `Solver` instance from Flight.py and uses the same Vehicle network, but defines its own initialization and simulation calls so the user can easily edit solver options without modifying the nominal flight interface.

The same existing simulation configuration controls nominal time step and final time. Use the existing CONFIG.APOGEE setting and apogee redline rather than implementing separate flight termination in Monte Carlo. Do not add a separate DAE system or duplicate flight physics.

## Dispersion.py

The implemented root entry point keeps the FullFlow solver calls accessible and passes the callbacks to the generic runner. Map generation follows the existing Flight.py entry-point convention and runs before loading the model when the script is executed directly.

```python
from functools import partial

import CONFIGURATION as CONFIG
from Generators.Generate import generate

if __name__ == "__main__":
    generate()

from Flight import Solver
from Vehicle import Vehicle

from CONFIGURATION import MONTE_CARLO as MC
from MonteCarlo import Sampler, Runner


def initialize():

    Solver.initialize(
        verbose=False,
        statistics=False,
    )

    return Vehicle.snapshot()


def fly(case, lock=None):

    result = Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=None,
        group=f"run_{case['case_id']:06d}",
        verbose=False,
        statistics=False,
        history=MC.HISTORY,
    )

    if lock is None:
        Solver.save(MC.FILENAME)
    else:
        with lock:
            Solver.save(MC.FILENAME)

    return result


def create_runner(lock=None):

    return Runner(
        uncertainties=MC.UNCERTAINTIES,
        initialize=initialize,
        restore=Vehicle.restore,
        simulate=partial(fly, lock=lock),
    )


if __name__ == "__main__":

    sampler = Sampler(MC.UNCERTAINTIES, MC.SEED)

    results = Runner.run_parallel(
        cases=sampler.sample(MC.SAMPLES),
        factory=create_runner,
        workers=MC.WORKERS,
        statistics=MC.STATISTICS,
    )
```

The implementation uses `MC.WORKERS` to select sequential or parallel execution and saves each completed solve to `MC.FILENAME`. `MC.STATISTICS` controls campaign reporting; individual solver statistics remain disabled to avoid interleaved worker output. Native FullFlow exports are unchanged. Large campaigns and additional uncertainty types require further validation.

## Results and FullFlow exports

Use FullFlow's existing transient export, as shown in its Monte Carlo example. Each case is saved to a separate solver group in one HDF5 file using `group=f"run_{case['case_id']:06d}"` in `Solver.solve()` and `Solver.save(MC.FILENAME)` afterward. There is no separate Results.py exporter, no direct h5py import for Monte Carlo, and no reliance on undocumented FullFlow or FullPlot APIs.

```text
Dispersion.h5
    Elytra/
        run_000001/
            transient/
        run_000002/
            transient/
        ...
```

FullFlow saves tracked values, solver diagnostics, final State values and the selected history format. Prefer `history="summary"` for large campaigns. The tracked or full modes can be selected if time histories are required. Use a fresh filename for a new independent campaign; FullFlow replaces existing groups with matching IDs but does not remove unrelated runs.

Case IDs, seeds, raw samples and exceptions are returned in the in-memory results. Arbitrary campaign input dictionaries and failures before a solve are not automatically written by the FullFlow exporter. Separate campaign metadata persistence and result classification can be added later if needed. Compact campaign exports and reducing in-memory result retention for campaigns of 10,000 or more runs are deferred to future storage improvements; this implementation uses the existing FullFlow export.

## Wind

Wind is a high-priority extension after the core sampler and runner work.

FullDOF already defines WIND_VELOCITY in Vehicle.py, and air-relative velocity subtracts it from the vehicle velocity. A deterministic Wind component in Environment should populate this existing StateArray. Aerodynamic components should require no Monte Carlo-specific modifications.

### Data and map

Use complete atmospheric realizations rather than independently randomizing individual altitude levels. Preserve the correlation of speed, direction and shear across altitude.

- Historical data: NOAA IGRA radiosonde profiles or ECMWF ERA5 reanalysis representative of the launch location and season.
- Forecast data: NOAA GEFS or another available forecast ensemble near the launch date.
- Measured data: local launch-site sounding profiles when available.

Generate a separate WIND_MAP.h5 once, using WindMapGenerator.py. Flight and dispersion runs consume the existing file offline.

Proposed map structure:

```text
WIND_MAP.h5
    wind/
        axes/
            altitude
            profile
        outputs/
            velocity_enu
        metadata/
            latitude
            longitude
            profile_time
            source
```

Velocity has shape (n_profiles, n_altitudes, 3), containing east, north and up components in m/s. The altitude coordinate must be consistent with FullDOF's WGS84 ellipsoidal ALTITUDE. Convert geophysical source coordinates carefully; pressure vertical velocity is not a geometric vertical wind component without conversion. For the initial 1D profile model, interpolate at altitude and transform the local ENU vector into the fixed launch frame.

Select a complete profile using a writable WIND_PROFILE_ID State and an absolute categorical distribution. Keep it fixed for each case. Make the selection discrete, not a mixture created by interpolating between profile indices. Define and validate the supported altitude range; an explicit upper-atmosphere model or documented out-of-range handling is required rather than silently extrapolating.

The initial wind implementation can be 1D altitude profiles. Spatial/temporal weather fields, turbulence and correlated perturbations of entire profiles can be added without changing the campaign runner.

## Uncertainty roadmap

The model should expose the independent inputs needed for each category as the corresponding deterministic components become available.

| Category | Potential independent uncertainties and treatment |
| --- | --- |
| Mass properties | Component masses and locations; derive total dry/wet mass, CG, first moment and inertia consistently. For aggregate dry mass uncertainty, avoid double-counting individual component uncertainties. |
| Propellant | Initial fill volume or mass, initial temperature and pressure; enforce tank capacity and thermodynamic consistency. Do not sample both fill mass and volume independently. |
| Propulsion/fluid system | Existing independent model inputs, with measured or otherwise justified uncertainty; do not also independently perturb calculated thrust or mass flow. |
| Aerodynamics | Coefficient families or physically coherent alternative tables, fin cant when modeled; use smooth and correlated variation rather than independent random cells. |
| Nozzle alignment | Represent orientation uncertainty through a consistent unit direction; avoid independent, unnormalized direction-vector components. |
| Slosh | Jointly sample the parameters of the future deterministic slosh model. |
| Canard controls | Avionics-hop delays, sensed position bias/noise, actuator torque and rate, aerodynamic uncertainty, and unsteady loads, when the corresponding deterministic models exist. |
| Navigation | Correlated estimated-state errors or sensor/EKF uncertainties, rather than modifying the true vehicle states to imitate measurements. |
| Recovery | Parachute aerodynamic parameters, fill times and deployment logic uncertainties once recovery and descent are modeled. |

### Mass properties and geometry

The current body-frame origin is the nominal dry CG and the Inertia component assumes zero dry first moment. Arbitrarily perturbing component masses, locations or dry CG would break this assumption.

For detailed mass dispersion, extend the layout map and mass-property model to represent the dry components relative to a fixed body reference, and recompute dry mass, first moment, CG and inertia about that reference from the realized inputs. Maintain consistency of fluid cells, nozzle ports, aerodynamic stations, moment references and equations. Do not regenerate maps indiscriminately for every case. Geometry changes that invalidate a map require consistent replacement/recomputation.

### Time-varying uncertainties

Persistent uncertainties (manufacturing variation, measurement bias, selected environment) are sampled once per flight. Noise and other time-dependent processes require their own deterministic seeded realizations or accepted-time sampled updates.

Never draw a new random value every time a nonlinear residual is evaluated. Rejected timesteps, event probes and repeated evaluations must see a consistent realization. Record the seed and parameters necessary for replay.

## Validation and implementation sequence

1. **Complete.** Implemented `Distribution`, `Normal`, `Uniform`, `Choice`, `Perturbation`, `Factor`, `Offset` and `Absolute` in `MonteCarlo/Distributions.py`. The 15 local unit tests passed against the installed FullFlow 5.0.1 package.
2. **Complete.** Added `CONFIGURATION/MONTE_CARLO.py` with campaign settings and two illustrative perturbations. The efficiency States are defined in `Vehicle.py`.
3. **Complete.** Implemented seeded case generation, sequential IDs, per-case seeds and duplicate-target rejection in `MonteCarlo/Sampler.py`. Local checks verified reproducibility, per-case replay, array and categorical samples, and unchanged State values.
4. **Complete.** Implemented the sequential callback-based Runner, with restoration and per-case exception isolation. FullFlow solver calls are exposed in Dispersion.py instead of changing Flight.py. Local isolated checks verified initialization, restoration, error handling and unchanged nominal inputs.
5. **Complete.** Dispersion.py imports the existing solver, generates maps if enabled, samples cases and executes the sequential runner. A small actual FullDOF campaign was validated.
6. **Complete.** Use the documented FullFlow `filename` and `group` options for per-case HDF5 export. No separate Results.py or direct h5py imports are needed. Campaign-level metadata and error export are deferred.
7. **Complete for the current uncertainties.** Validated one ordinary nominal Flight.py run and three sequential Monte Carlo cases (nominal, perturbed, nominal) with FullFlow 5.0.1 and FullPlot 2.0.1.
   - Both zero-uncertainty cases matched the ordinary nominal flight within numerical tolerances for selected tracked summaries and final time.
   - The configured sampled inputs were applied before solving; all four flights reached the apogee termination event.
   - Nominal uncertainty States were restored and all six source map hashes remained unchanged.
   - All three Monte Carlo cases were stored in distinct FullFlow summary HDF5 groups with summary and diagnostic data.
   - Further initial-condition and mass-property validation is required when those independent uncertainty targets are introduced.
8. **Complete.** Added the spawn-based process pool with worker-local initialization and locked native HDF5 saving. Local Linux spawn validation confirmed independent worker initialization, repeatable case samples, ordered results, failure isolation and shared-lock writes. Compared the three configured actual flights with `WORKERS=1` and `WORKERS=4` using FullFlow 5.0.1 and FullPlot 2.0.1: all three case groups were saved, apogee termination was confirmed, selected tracked summaries and final times matched within numerical tolerance, and source maps were unchanged. Added optional campaign statistics, reporting cases as they finish, with no extra dependencies. Local tests confirmed completion-order reporting, ordered results, exception counts, silent mode and terminal formatting. The three configured parallel flights reported 0/3 through 3/3 with zero exceptions, saved all three groups, reached apogee and left the source maps unchanged. Native Windows and macOS execution remains to be tested.
9. **Next.** Implement wind profiles and map generation/import.
10. Extend physically consistent mass-property and aerodynamic uncertainties as model inputs become available.
11. Add correlated and quasi-random sampling, sensitivity analysis and additional control, slosh, navigation and recovery uncertainty models.
12. Benchmark initialization, simulation and output costs. Optimize the FullFlow backend only if measured performance justifies it.

## References

- [FullFlow Monte Carlo example](https://github.com/saakethramoju/FullFlow/blob/main/examples/transient/30monte_carlo.py): direct modification of component States, snapshot restoration, per-process networks and summary histories.
- [FullFlow transient solver documentation](https://github.com/saakethramoju/FullFlow/blob/main/src/fullflow/Solvers/TRANSIENT_SOLVER.md): initialization, history modes, snapshots and network reuse.
- [RocketPy stochastic objects](https://docs.rocketpy.org/en/latest/user/stochastic.html): probability distributions and optional input uncertainties; reference for API design, not a dependency.
- [RocketPy Monte Carlo usage](https://docs.rocketpy.org/en/latest/notebooks/monte_carlo_analysis/monte_carlo_class_usage.html): selecting atmospheric ensemble members and recording campaign inputs, outputs and errors.
- [SciPy quasi-Monte Carlo](https://docs.scipy.org/doc/scipy/reference/stats.qmc.html): future sampling methods.
- [NOAA IGRA](https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive): historical soundings.
- [ECMWF ERA5](https://www.ecmwf.int/en/forecasts/datasets/era5-hourly-data-pressure-levels-1940-present): historical reanalysis.
- [NOAA GEFS](https://www.nco.ncep.noaa.gov/pmb/products/gens/): forecast ensemble data.

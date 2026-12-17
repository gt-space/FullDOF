# Monte Carlo Roadmap

## Goal

Run a nominal flight with `python Flight.py` or a dispersion campaign with `python Dispersion.py`. Both must use the same FullDOF components, FullFlow network, maps and transient equations.

Monte Carlo should be a separate sampling and execution layer, not a second vehicle model. Adding an uncertainty should normally require only an entry in `CONFIGURATION/MONTE_CARLO.py`. Expose an independent input as a writable State only if it is not already adjustable.

Step 1 (distributions and perturbations) is implemented. Campaign configuration, case sampling and execution remain planned.

Don't keep a Tests folder on unittests in the repo.

## Design rules

- Keep the physical components independent of Monte Carlo. No stochastic versions of the vehicle, engine, tanks, dynamics or aerodynamic components.
- Keep nominal values in their existing configuration files and nominal maps in HDF5. Do not edit configuration files or source maps during a campaign.
- Use existing writable FullFlow State and StateArray references, including existing component input attributes. Do not introduce a separate parameter registry or a second set of states for uncertain inputs.
- If a configurable input is a Python constant embedded in an evaluated expression, make it a State in the subsystem that owns it. Use the same State wherever that quantity is needed. Do not add Monte Carlo imports to the subsystem.
- Sample independent physical inputs, not their calculated consequences. Preserve mass, geometry, fluid-property, force and moment relationships.
- A perturbation is applied to a nominal value once per case unless it explicitly describes a time-varying process.
- Do not generate random values inside a component's residual evaluation or `evaluate_states()`.
- Restore the same initial snapshot before each independent simulation. Never accumulate perturbations across cases.
- Recompute consistent initial conditions for every perturbed physical system.
- Reuse the network, solver, maps and validated solver preparation within each worker. Each worker owns its own network and solver.
- Preserve reproducibility across different worker counts and completion orders.
- Do not add new dependencies for the initial implementation. Use NumPy, SciPy, h5py and Python's standard library.
- Follow FullFlow's simple, class-oriented design: short docstrings, small reusable base classes, and minimal boilerplate. Delegate validation and calculations to existing libraries; add explicit checks only for requirements specific to Monte Carlo.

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
        Results.py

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

Example intended interface (illustrative uncertainty magnitudes only, not validated Elytra tolerances):

```python
from Vehicle import (
    OX_TANK_LIQUID_VOLUME,
    OX_TANK_LIQUID_TEMPERATURE,
    FUEL_TANK_LIQUID_TEMPERATURE,
)

from Aerodynamics.Aerodynamics import (
    AxialCoefficient,
    NormalSlope,
)

from MonteCarlo.Distributions import (
    Normal,
    Uniform,
    Factor,
    Offset,
    Absolute,
    Choice,
)


# ---- Simulation Settings ---- #

SAMPLES     = 1000
WORKERS     = 4
SEED        = 42
HISTORY     = "summary"
FILENAME    = "Dispersion"
STATISTICS  = True


# ---- Uncertainties ---- #

UNCERTAINTIES = {

    "Ox Fill Volume": Factor(
        OX_TANK_LIQUID_VOLUME,
        Uniform(0.99, 1.01),
    ),

    "Ox Temperature": Offset(
        OX_TANK_LIQUID_TEMPERATURE,
        Normal(0.0, 1.0),
    ),

    "Fuel Temperature": Offset(
        FUEL_TANK_LIQUID_TEMPERATURE,
        Normal(0.0, 2.0),
    ),

    "Axial Coefficient": Factor(
        AxialCoefficient.table,
        Uniform(0.95, 1.05),
    ),

    "Normal Force Slope": Factor(
        NormalSlope.table,
        Uniform(0.95, 1.05),
    ),
}
```

The actual uncertainty magnitudes and physical bounds must come from appropriate data, tests or engineering estimates. The coefficient examples demonstrate referencing an input table directly; perturbations of related coefficients (including base-drag credit) must be physically consistent.

`MONTE_CARLO.py` should be imported explicitly after the flight model is constructed. Do not wildcard-import it from `CONFIGURATION/__init__.py`. This avoids circular imports and leaves nominal flight execution independent of Monte Carlo.

## Adjustable model inputs

FullFlow's `Component.setup()` converts numerical constructor inputs into States. These are often already writable. Initial-condition States declared in `Vehicle.py` are also already writable.

| Existing input | Approach |
| --- | --- |
| Writable State or StateArray | Reference it directly in the Monte Carlo configuration. |
| Numerical component input wrapped by setup() | Reference the existing component attribute. |
| Constant used in an import-time expression | Define a writable State in the owning subsystem and use it in the expression. |
| Map-derived input stored as a writable State | Modify the in-memory input, not the HDF5 map. |
| Calculated expression or component output | Do not independently perturb it; vary the independent input instead. |
| Geometry or topology change | Recompute affected geometry and dependent properties consistently; rebuild the model/map if necessary. |

For example, a nominal configurable quantity used several times within one subsystem can be defined locally as `PARAMETER = State(CONFIG.PARAMETER)`. All dependent expressions then use that same State. No separate Parameters.py file or blanket uncertainty multiplier is required.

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

Read the uncertainty definitions and generate case dictionaries automatically. The first implementation uses `numpy.random.Generator`.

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
            "Ox Fill Volume": 0.997,
            "Ox Temperature": 0.34,
            "Fuel Temperature": -1.17,
            "Axial Coefficient": 1.023,
            "Normal Force Slope": 0.981,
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

The runner owns the simulation loop, restores the baseline, applies sampled inputs, invokes Flight.py and collects results.

Conceptually, a sequential run is:

```python
initial = Flight.initialize()

for case in cases:

    Vehicle.restore(initial)

    for name, sample in case["samples"].items():
        uncertainties[name].apply(sample)

    result = Flight.fly(
        filename=None,
        history="summary",
        verbose=False,
        statistics=False,
    )

    results.collect(case, result)
```

This is pseudocode for the proposed interface. The actual runner must isolate errors per case, validate inputs before solving, and save the result before restoring another case.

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
2. Call Flight.initialize() once and retain the initialized nominal snapshot.
3. Restore that snapshot for every case.
4. Apply the case's sampled values.
5. Run Flight.fly(); FullFlow establishes consistent initial conditions and performs the transient.
6. Save results and repeat.

Changing modeled initial conditions (for example liquid volume or temperature) must be checked against the corresponding recomputed dependent quantities. Validate this using real FullDOF flights before relying on snapshot reuse in large campaigns.

### Parallel execution

Use `concurrent.futures.ProcessPoolExecutor` with a worker initializer. Each process imports Flight.py, then the Monte Carlo configuration, and owns its own solver, network, State references and snapshot.

Submit only serializable numerical case dictionaries and stable uncertainty names to workers. Do not pickle or share live FullFlow networks or target States. Workers resolve each name against their local copy of the same uncertainty configuration.

Use a main-process writer for compact campaign results. If workers save FullFlow flight histories to a shared HDF5 file, serialize those writes with a process lock; alternatively save individual flight files. Always save a solver's result before restoring its network.

Guard process creation with `if __name__ == "__main__":` for Windows/macOS spawn compatibility. Any requested nominal map generation must occur once before opening maps or starting workers.

## Flight.py

Keep nominal flight execution unchanged. Only generalize execution options for the caller (history, group, filename and verbosity).

```python
def initialize(
    verbose=CONFIG.VERBOSE,
    statistics=CONFIG.STATISTICS,
):

    Solver.initialize(
        verbose=verbose,
        statistics=statistics,
    )

    return Vehicle.snapshot()


def fly(
    filename=CONFIG.FILENAME,
    history="tracked",
    group=None,
    verbose=CONFIG.VERBOSE,
    statistics=CONFIG.STATISTICS,
):

    return Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=filename,
        group=group,
        verbose=verbose,
        statistics=statistics,
        history=history,
    )


if __name__ == "__main__":

    initialize()
    fly()
```

The same existing simulation configuration controls nominal time step and final time. Use the existing CONFIG.APOGEE setting and apogee redline rather than implementing separate flight termination in Monte Carlo. Do not add a separate DAE system or duplicate flight physics.

## Dispersion.py

The root entry point should stay short and delegate all campaign work to the MonteCarlo package.

```python
from MonteCarlo import Sampler, Runner


if __name__ == "__main__":

    import Flight
    from CONFIGURATION import MONTE_CARLO as CONFIG

    sampler = Sampler(
        uncertainties=CONFIG.UNCERTAINTIES,
        seed=CONFIG.SEED,
    )

    cases = sampler.sample(CONFIG.SAMPLES)

    runner = Runner(
        config_module=CONFIG.__name__,
        workers=CONFIG.WORKERS,
        filename=CONFIG.FILENAME,
        history=CONFIG.HISTORY,
        statistics=CONFIG.STATISTICS,
    )

    runner.run(cases)
```

Pass an importable configuration module name to the runner so subprocesses can resolve their own State references without transferring live objects. Public interfaces are proposed and can be refined during implementation. The parent should generate nominal maps if requested before importing Flight.

## MonteCarlo/Results.py

Save campaign inputs and outputs, failure information, reproducibility metadata and optional individual histories. Use HDF5 in keeping with the existing FullFlow/FullPlot workflow.

```text
Dispersion.h5
    inputs/
        case_id
        seed
        sampled_values
        nominal_values
    outputs/
        apogee
        apogee_time
        maximum_mach
        maximum_dynamic_pressure
        ...
    status/
        success
        error
    metadata/
        simulation_settings
        map_versions
        configuration
    runs/                   # Optional individual flight histories
        case_000001/
        case_000002/
        ...
```

Prefer `history="summary"` for large campaigns. FullFlow already reports initial/final values and accepted-step extrema and their times for scalar tracks. Use tracked or full histories for selected flights where trajectory reconstruction, additional analysis or diagnostics require them.

Record enough data to replay any case: case ID, seed, sampled transformations and scalar resolved values, nominal configuration/model revision, map identity, solver settings and atmospheric profile identity when applicable. Record solver success separately from the interpretation of flight metrics; failures must not be silently excluded from campaign statistics.

Future analysis can include distributions and percentiles, trajectory ensembles, correlations, sensitivity analysis and uncertainty intervals. FullPlot visualization may be added separately. SALib can be considered later for advanced sensitivity analysis; it is not a prerequisite.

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

1. **Complete.** Implemented `Distribution`, `Normal`, `Uniform`, `Choice`, `Perturbation`, `Factor`, `Offset` and `Absolute` in `MonteCarlo/Distributions.py`. The 15 unit tests in `Tests/test_distributions.py` passed against FullFlow 5.0.1 state-class source; testing with the fully installed package remains part of integration validation.
2. **Next.** Implement the user-facing MONTE_CARLO.py configuration.
3. Implement seeded case generation, unique IDs and validation in Sampler.py.
4. Implement the sequential Runner, restore/apply/run loop and minimal Flight.py options.
5. Implement Dispersion.py and small campaign execution.
6. Add HDF5 result collection, reproducibility metadata, case replay and failure records.
7. Validate with actual FullDOF flights:
   - A zero-uncertainty campaign matches the ordinary nominal Flight.py result.
   - Repeated nominal cases are independent and restore all relevant initial conditions and sequence memory.
   - A perturbed initial-condition case begins with the correct consistent physical state, including updated dependent masses and mass properties.
   - The nominal model and source maps remain unmodified.
   - Saved scalar outputs and histories correspond to the requested cases.
8. Add multiprocessing. Verify that worker count and scheduling do not change case samples or materially change flight results beyond expected numerical tolerances.
9. Implement wind profiles and map generation/import.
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

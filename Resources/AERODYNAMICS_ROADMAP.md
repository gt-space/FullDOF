# Aerodynamics Roadmap

Goal: provide vehicle-independent aerodynamic components using compact, vehicle-specific HDF5 maps and the existing body-frame dynamics interface.

## Decisions

- The layout map is the source of physical geometry. Vehicle-specific geometry belongs in the layout generator, not in runtime aerodynamic components.
- Source aerodynamic decks are generation resources. The large `dragmodel.h5` stays local and is ignored by Git; its Python reader and the smaller canard resources can be tracked.
- Generated `Maps/AERODYNAMICS_MAP.h5` should be compact enough for regular Git. Store only runtime inputs and required outputs, using compressed HDF5 datasets.
- Use SI units internally. Document source deck units and coordinate conventions.
- Aerodynamics, Dynamics, Environment and Controls communicate through `Vehicle.py`, without imports between subsystem folders. Kinetics and Kinematics remain unchanged.
- Use resultant body-frame force and moment for rigid-body dynamics. Defer distributed loads until structural analysis requires them.

## Steps

### 1. Layout map

Update `Generators/LayoutMapGenerator.py` using the Sizer configuration as geometry input. Retain existing layout outputs and add the required external geometry, surface definitions and reference points. Avoid storing the same physical dimensions in both configuration and the map. Verify the source deck's geometry assumptions against the actual layout.

### 2. Aerodynamics map

Create `Generators/AerodynamicsMapGenerator.py`, reading the layout map and the source decks. Generate the fixed-geometry runtime tables instead of copying the full geometry-dependent deck. Use the existing rectangular-grid HDF5 schema and add the generator switch and map path to the configuration. Preserve source model metadata and validity ranges. Keep geometry-generation logic outside the runtime components.

### 3. Passive airframe model

Review the source model's coefficient definitions, validity limits and assumptions. Establish a generic runtime interface that reads the generated map and provides body-frame resultant loads. Keep coefficient diagnostics local to Aerodynamics unless another subsystem needs them.

### 4. Canard model

Review the underlying canard implementation and verify the supplied table's coefficient definitions and geometry assumptions before using it. Keep the canard model separate from passive airframe aerodynamics. Expose a single configurable deflection state in `Vehicle.py`; defer the control Sequence.

### 5. Dynamics interface

Declare shared aerodynamic force and moment states in `Vehicle.py`. Assemble aerodynamic contributions within Aerodynamics and pass the result to Motion through those states. Keep the moment reference consistent with the existing dry-CG momentum formulation.

### 6. Verification

Check map schema, finite values, supported input ranges, units, reference frames and interpolation against source data. Test components independently before integrated simulation. Check generated file size before committing.

## Later

- Wind model, after aerodynamic integration.
- Structural load distributions, when needed.
- Canard control Sequence.
- Rail constraint and landing detection.
- Remaining environment verification (coordinate transformations, gravity and atmospheric interpolation).

# Layout Roadmap

Goal: define a stable, source-independent HDF5 representation of general three-dimensional physical geometry. Analytical geometry and future CAD-derived geometry should use the same data contract.

## Design principles

- Use SI units and a documented right-handed Cartesian reference frame throughout.
- Do not require axial symmetry, uniform spacing, a cylindrical shape or an axial station coordinate.
- Keep geometry, physical properties and runtime state separate.
- Store independent source quantities; derive redundant geometric measurements when needed.
- Keep source-specific assumptions in generators. Consumers use the documented schema rather than the original geometry source.
- Maintain subsystem isolation and avoid new dependencies for reading the layout.

## Proposed schema

The following is a proposed data contract, not a description of an already generated file.

| Path | Shape | Description |
| --- | --- | --- |
| `schema_version` | scalar | Schema identifier |
| `geometry/vertices` | (N, 3) | Cartesian vertex coordinates in metres |
| `geometry/faces` | (M, 3) | Zero-based integer triangle vertex indices |
| `geometry/groups/<name>/face_indices` | (K,) | Zero-based indices identifying a named subset of faces |
| `geometry/features/<name>/...` | variable | Optional named geometric measurements with documented units |

Record the coordinate convention, units, geometry provenance and mesh conventions as metadata. Group names and feature names may vary with the geometry. Optional features are not universal schema requirements.

Existing physical-property and container records should retain their documented spatial conventions. Any future spatial property records should be independent of the geometry source and should not require a particular cell shape, spacing or axis. Do not fabricate missing data or silently replace independently established physical properties with geometric estimates.

## Geometric measurements

Overall extent along a specified unit direction is the difference between the maximum and minimum vertex projections along that direction. Width and height are likewise directional extents. A diameter requires an explicit definition and selection of the relevant geometry group; it is not a universal property of arbitrary meshes.

FullPlot can read stored geometry arrays, and NumPy can calculate derived measurements for inspection. Do not require separate length or diameter datasets in the universal geometry contract.

## Generation and compatibility

- Document required and optional records before changing the schema version.
- Produce geometry and named groups from a common source representation.
- Retain compatibility with existing consumers where possible; explicitly document any migrations.
- Record the approximation and provenance of generated geometry.
- A future CAD generator should tessellate its source geometry into the same mesh and group representation. CAD import is outside the current scope.

## Validation

- Check finite vertex coordinates, array shapes, integer indices and index bounds.
- Check triangle degeneracy, winding conventions and group membership.
- Check consistency of units, reference frames and optional geometric measurements.
- Validate physical-property records against their documented definitions.
- Test representative general-purpose geometries, including asymmetric shapes.
- Confirm HDF5 read compatibility, compression and generated file size.

## Scope

This roadmap describes the geometry data contract and general validation. It does not specify flight dynamics, aerodynamic-control implementation or vehicle-specific geometry generation.

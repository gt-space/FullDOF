# Layout map, schema version 3

`python -m Generators.LayoutMapGenerator` writes `Maps/LAYOUT_MAP.h5`. The same HDF5 contract applies to analytical and future CAD generators. Consumers read SI quantities in a right-handed Cartesian body frame with the origin at the dry center of gravity. Elytra uses +Z toward the nose. All moments use the fixed body origin and body axes.

## Required records

| Dataset | Shape | Meaning |
| --- | --- | --- |
| `schema_version` | scalar integer | Format version, also mirrored in a root attribute |
| `vehicle/dry_mass` | scalar | Total dry mass in kg |
| `vehicle/dry_inertia` | (3, 3) | Dry inertia tensor in kg·m² |
| `geometry/vertices` | (N, 3) | Body-frame surface vertices in metres |
| `geometry/faces` | (M, 3) | Zero-based integer vertex indices, one triangle per row |

Root attributes identify the frame, origin, axis convention, position units and source configuration. Geometry attributes record provenance, approximation, winding and index base. Triangle vertices run counterclockwise as seen from outside. A surface can have several components and open boundaries. Volume calculations require a closed, consistently oriented boundary.

## Named and optional records

| Dataset under the indicated group | Shape | Meaning |
| --- | --- | --- |
| `geometry/groups/<name>/face_indices` | (K,) | Unique zero-based integer face indices within this subset |
| `geometry/features/<name>/<field>` | varies | Optional source measurements with units, or descriptive strings |
| `containers/<name>/total_volume` | scalar | Container capacity in m³, equal to the sum of cell volumes |
| `containers/<name>/cell_volume` | (C,) | Positive cell volumes in m³ |
| `containers/<name>/cell_first_moment` | (C, 3) | Integral of position over each cell volume in m⁴ |
| `containers/<name>/cell_inertia` | (C, 3, 3) | Geometric inertia tensors about the body origin in m⁵ |
| `ports/<name>/position_body` | (3,) | Port location in metres |
| `ports/<name>/direction_body` | (3,) | Optional nominal outward unit vector |
| `ports/<name>/area` | scalar | Optional physical opening area in m² |
| `joints/<name>/geometry_group` | scalar string | Name of an existing mesh group |
| `joints/<name>/position_body`, `axis_body` | (3,) each | Rotation origin in metres and unit rotation axis |
| `structure/cell_mass` | (S,) | Dry mass per cell in kg |
| `structure/cell_first_moment` | (S, 3) | Integral of position over each cell mass in kg·m |
| `structure/cell_inertia` | (S, 3, 3) | Dry cell inertia tensors about the body origin in kg·m² |

Names and memberships depend on the source. A container, joint or structure record includes all its listed fields. Ports require a position. Cell rows can have arbitrary shapes, spacing and locations. If a source supplies structural cells, their mass and inertia must sum to the vehicle records and their first moments must sum to zero about the dry CG. Runtime deflections, fluid states and aerodynamic coefficients live outside the layout.

## Elytra analytical geometry

The generator uses the Sizer section lengths and dry-CG station from the existing mass calculation. The mesh shares rings across the nose, cylindrical body and boattail. It samples the ideal sharp von Kármán profile at 32 intervals and uses 64 vertices per ring. The rounded tip, aft closure and engine interior are omitted. The `body` face group selects the cylindrical section.

Each `fin_<number>` group contains the exposed faces of one fixed fin. The nominal visualization places the first fin at +X and spaces the others equally. It uses the configured root chord, tip chord, span and thickness, and the placement and sweep conventions of the source deck. Fins are represented uncanted with a parallel tip chord, open mounting faces and independent vertices. The mesh is an approximation of the exterior and is open at the aft rim and fin roots.

The optional features preserve the nose profile and length, boattail length and aft diameter, and fixed-fin source dimensions. The nozzle record uses the existing port position, nominal aft-facing opening direction and the physical exit area from the configured throat area and expansion ratio. The direction points out of the opening, opposite the nominal thrust direction.

The current source supplies no complete installed canard surface and hinge geometry. The generated map therefore omits those surfaces and joints. A source with verified joints can supply named `geometry_group`, `position_body` and `axis_body` records. The independently established dry inertia remains authoritative. Spatial dry-mass cells are absent because the current source supplies only axial mass moments.

## Measuring a version 3 map

Version 2 stored `vehicle/length` and `vehicle/body_diameter`. Version 3 readers can measure Elytra's modelled length and cylindrical-body diameter with FullPlot and NumPy.

```python
import fullplot as fplt
import numpy as np

layout = fplt.open("Maps/LAYOUT_MAP.h5")
vertices = layout.read("geometry/vertices")
faces = layout.read("geometry/faces")
indices = layout.read("geometry/groups/body/face_indices")
body = vertices[np.unique(faces[indices])]

length_m = np.ptp(vertices[:, 2])
diameter_m = 2 * np.linalg.norm(body[:, :2], axis=1).max()
```

For a general mesh, the extent along a unit vector `u` is `np.ptp(vertices @ u)`. The diameter calculation above assumes a circular body centered on the Z axis. Each geometry source defines the relevant group and measurement convention. Version 2 and version 3 use the same fluid-container paths and cell conventions, and the fluid reader accepts both.

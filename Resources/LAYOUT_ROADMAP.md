# Layout map

`python -m Generators.LayoutMapGenerator` writes `Maps/LAYOUT_MAP.h5`. The same HDF5 contract applies to analytical and future CAD generators. Consumers read SI quantities in a right-handed Cartesian body frame with the origin at the dry center of gravity. Elytra uses +Z toward the nose. All moments use the fixed body origin and body axes.

## Required records

| Dataset | Shape | Meaning |
| --- | --- | --- |
| `vehicle/dry_mass` | scalar | Total dry mass in kg |
| `vehicle/dry_inertia` | (3, 3) | Dry inertia tensor in kg·m² |
| `geometry/vertices` | (N, 3) | Body-frame surface vertices in metres |
| `geometry/faces` | (M, 3) | Zero-based integer vertex indices, one triangle per row |

Root attributes identify the frame, origin, axis convention, position units and source configuration. Geometry attributes record provenance, approximation, winding and index base. Triangle vertices run counterclockwise as seen from outside. A surface can have several components and open boundaries. Volume calculations require a closed, consistently oriented boundary.

### Features

Features are named measurements under `geometry/features`, for consumers that need more than the mesh. They are measured by the source, because measuring them from the mesh would also pick up details such as rail buttons. A layout holds the ones its vehicle has, and each consumer checks for those it needs. The airframe aerodynamics need all of these except `fins/cant_angle`. Stations are distances aft of the nose tip along `airframe/axis_body`, which can point in any direction in the body frame.

| Feature | Units | Meaning |
| --- | --- | --- |
| `airframe/length` | m | Nose tip to aft plane |
| `airframe/diameter` | m | Cylindrical body diameter; sets the aerodynamic reference area |
| `airframe/nose_tip_position_body` | m | Nose tip in the body frame, shape (3,) |
| `airframe/axis_body` | 1 | Unit vector along the body toward the nose, shape (3,) |
| `nosecone/profile` | text | `von_karman`, `ogive` or `conical` |
| `nosecone/length` | m | Nose tip to shoulder |
| `boattail/length`, `boattail/aft_diameter` | m | Boattail dimensions |
| `fins/count` | 1 | Number of identical fins |
| `fins/root_chord`, `fins/tip_chord`, `fins/span`, `fins/thickness` | m | Fin dimensions; span is one exposed fin |
| `fins/tip_leading_edge_offset` | m | Distance the tip leading edge sits aft of the root leading edge |
| `fins/root_leading_edge_station` | m | Root leading edge |
| `fins/cant_angle` | rad | Fin cant |

The simulation also requires the `copv`, `oxidizer_tank` and `fuel_tank` containers, and the `nozzle_exit` (with its area), `oxidizer_tank_outlet` and `fuel_tank_outlet` ports.

## Named and optional records

| Dataset under the indicated group | Shape | Meaning |
| --- | --- | --- |
| `geometry/groups/<name>/face_indices` | (K,) | Unique zero-based integer face indices within this subset |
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

Other names and memberships depend on the source. A container, joint or structure record includes all its listed fields. Ports require a position. Cell rows can have arbitrary shapes, spacing and locations. If a source supplies structural cells, their mass and inertia must sum to the vehicle records and their first moments must sum to zero about the dry CG. Runtime deflections, fluid states and aerodynamic coefficients live outside the layout.

## Elytra analytical geometry

The generator uses the Sizer section lengths and dry-CG station from the existing mass calculation. The mesh shares rings across the nose, cylindrical body and boattail. It samples the ideal sharp von Kármán profile at 32 intervals and uses 64 vertices per ring. The rounded tip, aft closure and engine interior are omitted. The `body` face group selects the cylindrical section.

Each `fin_<number>` group contains the exposed faces of one fixed fin. The nominal visualization places the first fin at +X and spaces the others equally. It uses the configured root chord, tip chord, span and thickness, and the placement and sweep conventions of the source deck. Fins are represented uncanted with a parallel tip chord, open mounting faces and independent vertices. The mesh is an approximation of the exterior and is open at the aft rim and fin roots.

The tank outlets are at the aft ends of the tanks' internal volumes. The nozzle record uses the existing port position, nominal aft-facing opening direction and the physical exit area from the configured throat area and expansion ratio. The direction points out of the opening, opposite the nominal thrust direction.

The current source supplies no complete installed canard surface and hinge geometry. The generated map therefore omits those surfaces and joints. A source with verified joints can supply named `geometry_group`, `position_body` and `axis_body` records. When canards are added, their features will be `canards/root_chord`, `span`, `station` (where their force acts) and the roll angle of each panel.

Dry mass, dry CG and dry inertia all come from the same axial mass cells. The inertia places each cell's mass in a thin ring at the local outer radius. Spatial dry-mass cells are absent because the current source supplies only axial mass moments.

## Measuring the layout map

Readers can measure Elytra's modelled length and cylindrical-body diameter with FullPlot and NumPy.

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

For a general mesh, the extent along a unit vector `u` is `np.ptp(vertices @ u)`. The diameter calculation above assumes a circular body centered on the Z axis. Each geometry source defines the relevant group and measurement convention. Readers validate the datasets they consume rather than requiring a map version.

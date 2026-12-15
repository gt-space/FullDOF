# Environment Roadmap: Earth, Terrain, Gravity, and Frames

Goal: put the vehicle on a round, rotating WGS84 Earth with real terrain, so the only
launch-site inputs are latitude and longitude.

## Decisions

- **Integration frame:** the Earth-fixed launch frame (East-North-Up axes at the pad,
  origin at the pad). Same `POSITION` convention as today. Rotation is handled with
  Coriolis terms instead of integrating in ECI, so the pad, rail, wind, air-relative
  velocity, and plots stay simple.
- **Gravity:** analytic WGS84 point mass + J2, plus centrifugal (plumb-line gravity),
  as a vector. No gravity map. Higher harmonics (J3-J6, EGM2008) change a 130 km
  apogee impact by ~2-25 m and are not worth it.
- **Heights:** everything in the sim is measured above the WGS84 ellipsoid.
  Sea-level heights are converted with the EGM2008 geoid: $h = H_{MSL} + N_g$.
- **Terrain:** Copernicus GLO-30 DEM (30 m, heights above EGM2008), block-averaged
  to 15 arcsec (~460 x 350 m) over +/-80 km, stored as ground height above the ellipsoid.
- **File placement:** environment code in `Environment/`; user inputs in
  `CONFIGURATION/`; map generators are in `Generators/` and never
  import `Environment` (its `__init__` loads the maps).

## Steps

### 1. WGS84 geometry
`Environment/Earth.py`: WGS84 constants, geodetic <-> ECEF, local ENU -> ECEF matrix.

### 2. Terrain map generator
`Generators/TerrainMapGenerator.py`, writes `Maps/TERRAIN_MAP.h5`, group `terrain`.
- Merge Copernicus tiles onto a 1 arcsec grid with Rasterio.
- Block-average to the 15 arcsec map grid.
- Convert sea-level heights to ellipsoidal heights with EGM2008 (grid auto-downloaded once).
- Map: `height(latitude, longitude)` [m above ellipsoid].
- Config: `TERRAIN_MAP`, `TERRAIN_GROUP` in `CONFIGURATION/MAPS.py`.
- Write compressed arrays with h5py in the FullPlot rectangular-grid map schema.
- Requirements: `requirements.txt`. No account or API key is required; source coverage is required. Local DEM and geoid files permit offline generation.

### 3. `Environment/Earth.py`: launch site
- Bilinearly interpolate the terrain height at the configured launch latitude and longitude using the FullPlot terrain map handle in Vehicle.py. The launch site must lie within the map coverage. No separate pad data is stored.
- Pad ECEF position: $\mathbf r_{pad} = \mathbf r_E(\phi_0, \lambda_0, h_{pad})$.
- Launch-frame rotation: $C_{E\leftarrow L} = [\hat e\ \hat n\ \hat u]$ at the pad.
- Earth rate in launch-frame axes, calculated in `Earth.py` and stored in `Vehicle.py`: $\boldsymbol\Omega_L = \omega_E[0,\ \cos\phi_0,\ \sin\phi_0]$.

### 4. Vehicle position each step (Earth.py)
- ECEF -> geodetic added to `Earth.py` (fixed-point latitude iteration).
- Component: launch-frame `POSITION` -> `POSITION_ECEF`, `LATITUDE`, `LONGITUDE`,
  `ALTITUDE` ($\mathbf r_E = \mathbf r_{pad} + C_{E\leftarrow L}\mathbf r_L$).
- Terrain `Map` in `Earth.py` on (latitude, longitude) -> ground height under the vehicle.
- `ALTITUDE` = WGS84 ellipsoidal height; height above ground $h_{AGL} = h - h_{ground}(\phi, \lambda)$.
- Tracks: launch-frame position, latitude, longitude, altitudes.
- Note: launch-frame Z is not altitude (ground is ~183 m below Z = 0 at 30 mi).

### 5. Gravity
- Compute gravitation (J2) and centrifugal acceleration directly in `Gravity.py` using Earth constants.
- `Environment/Gravity.py`: $\mathbf g_L = C_{E\leftarrow L}^T[\mathbf g_{J_2}(\mathbf r_E) + \omega_E^2(x, y, 0)]$.
- `GRAVITY` becomes a 3-vector in the launch frame; `Motion.py` uses it directly.
- `Atmosphere.py` stops supplying gravity (load only pressure, temperature, density).
- After this step: round Earth with effective gravity; Coriolis is added separately.

### 6. Earth rotation (Coriolis)
- `Dynamics/Coriolis.py` component, body axes, about the dry-CG reference point:
  - $\mathbf F = -2\,\boldsymbol\Omega_B\times\mathbf P$
  - $\mathbf M = 2(I\boldsymbol\Omega_B)\times\boldsymbol\omega - \mathrm{tr}(I)\,\boldsymbol\Omega_B\times\boldsymbol\omega - 2\,\mathbf h\times(\boldsymbol\Omega_B\times\mathbf v)$
- `EARTH_ROTATION` in `CONFIGURATION/DYNAMICS.py` defaults to True. False sets $\boldsymbol\Omega = 0$ (drops Coriolis only;
  gravity stays plumb-line). Earth initializes `Vehicle.EARTH_RATE_LAUNCH` in place before Dynamics is imported by `Flight.py`. Dynamics reads the shared vector from Vehicle rather than importing Environment. Coriolis loads are included in Motion.py alongside the other applied loads.
- `ANGULAR_VELOCITY` is the rate relative to the Earth (gyro rate = that + $\boldsymbol\Omega_B$).
- The force uses total relative linear momentum. The moment uses rigid-body velocity and the current mass moments; a separate internal-flow Coriolis moment is not modeled.

### 7. Verification — pending integrated flight tests
- On the pad: gravity ~ [0, 0, -9.799] m/s^2, position stays at zero during the hold.
- Altitude/terrain: AGL at liftoff ~ 0; tracks consistent with the terrain map.
- Rotation on vs off: a ~130 km apogee shot should land ~3 km apart (mostly westward).

### 8. Stationary support and rail constraint

- Both initial settings in `CONFIGURATION/DYNAMICS.py` are Boolean. Runtime latches are numeric States.
- Stationary support releases when the required axial reaction becomes negative. The rail permits only axial translation after support release and clears at `RAIL_LENGTH` of travel. Both releases latch through mechanical events independent of valve commands.
- Rail defines six algebraic reaction balances. The constrained linear momentum rates equal the internal momentum rate; while held the angular momentum rate is zero, and while on the rail it equals the derivative of the angular momentum required for axial translation. Permitted directions have zero reaction. Internal angular momentum is currently zero, as in Kinetics.
- Kinetics and Kinematics retain the unconstrained governing equations. FullFlow supplies derivatives of the required momenta. Consistent initial momenta are necessary; rate constraints do not correct an initial momentum mismatch.
- Reactions are tracked and vanish after release. The ideal rail is bilateral and frictionless; derivative coupling, initialization and integrated flight validation remain pending.

## Later

- **Rail geometry:** replace the idealized travel distance with physical guide geometry and set the true starting CG height above the ground. Unilateral base contact and individual guide release are not yet modeled.
- **Landing detection:** stop on $h_{AGL} \le 0$ using the terrain map.
- **Atmosphere map:** axes (geodetic altitude, latitude, longitude), evaluated at the
  configured launch time. Horizontal coverage follows the terrain map. Current
  outputs: P, T, rho. Later: R, gamma, speed of sound, viscosity, mean free path,
  wind ENU and optional sounding blend.

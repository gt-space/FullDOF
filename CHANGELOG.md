# Changelog

## 0.0.1

- Added `LayoutGenerator`, which reads the shape of every part in a STEP file and saves it to a map.
- Added `Layout`, which combines the map with a bill of materials into the mass, center of gravity and inertia of the vehicle, and gives each part as a component.
- Added `Inertia`, which adds up anything with a mass, center of gravity and inertia.
- Added `Body`, `Force` and `Stage`, which fly a vehicle with six degrees of freedom and change it into others during a run.
- Added `Commodity`, for liquid and propellant that moves inside of a body, with `SettledLiquid`, `UllageGas` and `BurningGrain` for how it moves.
- Added `Earth`, `Gravity`, `Coriolis` and `Location`, for a flight over a turning Earth with its bulge.
- Added `Freestream`, `StationAirflow`, `MachTable`, `NormalForce` and `AxialForce`, for the force of the air at each station of a body.
- Added `MonteCarlo`, which flies many times with random changes from a table.
- FullFlow 6.0.0 or newer is needed.

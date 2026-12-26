# Changelog

## 0.0.1

- Added `LayoutGenerator`, which reads the shape of every part in a STEP file and saves it to a map.
- Added `Layout`, which combines the map with a bill of materials into the mass, center of gravity and inertia of the vehicle, and gives each part as a component.
- Added `Inertia`, which adds up a layout and whatever is inside the vehicle, and works out the momentum of what moves.
- Added `Commodity`, for the mass of a liquid, a gas, a grain or slosh inside the vehicle.
- Added `Body`, which flies a vehicle or one stage of it with six degrees of freedom.
- Added `Earth`, `Gravity`, `Coriolis` and `Location`, for a flight over a turning Earth with its bulge.
- Added `Freestream`, `StationAirflow`, `MachTable`, `NormalForce` and `AxialForce`, for the force of the air at each station of a body.
- Added `MonteCarlo`, which flies many times with random changes from a table.
- FullFlow 6.0.0 or newer is needed.

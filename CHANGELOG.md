# Changelog

## 0.0.1

- Added `Vehicle`, the network that everything else is added to.
- Added `LayoutGenerator`, which reads the shape of every part in a STEP file and saves it to a map.
- Added `Layout`, which combines the map with a bill of materials into the mass, center of gravity and inertia of the vehicle, and gives each part as a component.
- Added `Inertia`, which adds up anything with a mass, center of gravity and inertia.

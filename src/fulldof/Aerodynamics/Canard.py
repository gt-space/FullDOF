import h5py
import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Canard(Component):
    """The force of the air on one canard, which turns with its part of a Layout.

    freestream              the air that the body flies through
    map_file                the map with the coefficient of one canard at each Mach number and angle
    part                    the canard in the layout. Turn it with its rotation, and the force follows.
                            Each canard needs its own name in the CAD.
    area                    of one side of this canard
    drag_coefficient        of the canard when it is straight, on the same area

    These multiply what comes from the map:

    normal_force_factor     such as what the body next to it adds
    roll_factor             how much of the roll is left once the wake of the canard has pushed back on
                            the fins behind it

    Worked out from those:

    deflection              how far it has turned about its own span, which goes straight out from the
                            body x axis [rad]
    angle_of_attack         of the canard itself, from the deflection and from how the body flies [rad]
    position                where the force acts, which is the center of gravity of the part
    force                   in body axes
    moment                  what the wake takes out of the roll. Give all three to a Force.

    Past the largest angle in the map, the force grows with the sine of the angle."""

    def __init__(
        self,
        name: str,
        network: Network,
        freestream: Component,
        map_file: str,
        part: Component,
        area: State,
        drag_coefficient: State = 0.01,
        normal_force_factor: State = 1.0,
        roll_factor: State = 1.0,
        deflection: State = None,
        angle_of_attack: State = None,
        position: StateArray[3] = None,
        force: StateArray[3] = None,
        moment: StateArray[3] = None,
    ):
        self.setup()
        self._read(map_file)

        if np.hypot(*self.part.center.value[1:]) < 1e-6:
            raise ValueError(f"{name}: the part is on the body x axis, so it has no side. Give each canard its own name in the CAD.")


    def evaluate_states(self):

        freestream = self.freestream
        position = self.part.center_of_gravity.value

        # Its axes when it is straight: forward, out along the span, and across both
        center = self.part.center.value
        span = np.array([0.0, center[1], center[2]]) / np.sqrt(center[1]**2 + center[2]**2)
        across = np.cross(span, FORWARD)

        deflection = span @ self.part.rotation.value
        chord = np.cos(deflection) * FORWARD + np.sin(deflection) * across
        normal = np.cos(deflection) * across - np.sin(deflection) * FORWARD

        # Air that blows along the span does nothing
        velocity = freestream.velocities_at(position)
        along = velocity @ chord
        away = -velocity @ normal
        pressure = 0.5 * freestream.density.value * (along**2 + away**2) * self.area.value
        angle = np.arctan2(away, along)

        coefficient = self.normal_force_factor.value * self._normal_coefficient(freestream.mach_number.value, angle)
        drag = self.drag_coefficient.value * np.cos(angle)

        force = pressure * (coefficient * normal - drag * chord)
        roll = position[1] * force[2] - position[2] * force[1]

        self.deflection.value = deflection
        self.angle_of_attack.value = angle
        self.position.value = position
        self.force.value = force
        self.moment.value = (self.roll_factor.value - 1.0) * roll * FORWARD


    def _normal_coefficient(self, mach, angle):
        """Coefficient of the force straight out of the canard."""

        if mach > self._mach[-1]:
            raise ValueError(f"{self.name}: Mach {mach:.3f} is outside of the map, which ends at {self._mach[-1]:g}")

        size = np.abs(angle)
        largest = self._angles[-1]
        inside = min(size, largest)

        i = min(np.searchsorted(self._mach, mach, side="right"), len(self._mach) - 1)
        fraction = (mach - self._mach[i - 1]) / (self._mach[i] - self._mach[i - 1])
        lift = (
            (1.0 - fraction) * np.interp(inside, self._angles, self._lift[i - 1])
            + fraction * np.interp(inside, self._angles, self._lift[i])
        )

        # The map has the part of the force that is across the air
        coefficient = lift / np.cos(inside)

        if size > largest:
            coefficient = coefficient * np.sin(size) / np.sin(largest)

        return np.sign(angle) * coefficient


    def _read(self, map_file):

        # It has the same numbers for every angle of the body
        with h5py.File(map_file, "r") as file:
            self._mach = file["roll/mach"][()]
            self._angles = file["roll/deflection_rad"][()]
            self._lift = file["roll/coefficient"][:, 0, :]


FORWARD = np.array([1.0, 0.0, 0.0])

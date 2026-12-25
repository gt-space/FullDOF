import h5py
import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Aerodynamics(Component):
    """The force of the air at each station along a body, from a map.

    freestream              the air that the body flies through
    map_file                the map, whose stations are measured from the nose
    nose                    where the nose is, in the body frame. The body goes back from there, along
                            its x axis.
    power_on                1 while the engine fires, which fills in the low pressure behind the base

    These multiply what is in the map:

    drag_factor
    normal_force_factor

    Worked out from those:

    positions               of each station, in the body frame
    force                   at each station, in body axes. Give both to a Force.
    center_of_pressure      along the body x axis, for a small angle of attack
    static_margin           how far that is behind the center of gravity, in body diameters

    The map only has small angles of attack. Past its largest one, the part of the sideways force
    that grows with the angle stays the same, and the drag turns around as the body does."""

    def __init__(
        self,
        name: str,
        network: Network,
        freestream: Component,
        map_file: str,
        nose: StateArray[3] = (0.0, 0.0, 0.0),
        power_on: State = 0.0,
        drag_factor: State = 1.0,
        normal_force_factor: State = 1.0,
        positions: State = None,
        force: State = None,
        center_of_pressure: State = None,
        static_margin: State = None,
    ):
        self.setup()
        self._read(map_file)

    @property
    def ignored_export_attributes(self):
        return {"positions"}


    def evaluate_states(self):

        freestream = self.freestream
        mach = freestream.mach_number.value

        if mach > self._mach[-1]:
            raise ValueError(f"{self.name}: Mach {mach:.3f} is outside of the map, which ends at {self._mach[-1]:g}")

        positions = self.nose.value - np.outer(self._stations, FORWARD)
        slope = at_mach(mach, self._mach, self._normal_slope)
        pressure = freestream.dynamic_pressure.value * self._area

        sideways = self.normal_force_factor.value * pressure * self._normal_force(positions, slope, mach)
        axial = self.drag_factor.value * pressure * self._axial_force(mach)

        self.positions.value = positions
        self.force.value = sideways - np.outer(axial, FORWARD)

        # Where the sideways force acts for a small angle
        self.center_of_pressure.value = slope @ positions[:, 0] / slope.sum()
        self.static_margin.value = (
            (freestream.body.inertia.center_of_gravity.value[0] - self.center_of_pressure.value) / self._diameter
        )


    def _normal_force(self, positions, slope, mach):
        """Sideways coefficient at each station, pointing the way that the air blows across it.

        One part grows with the angle of attack, and the other is the drag of the body across the air."""

        velocities = self.freestream.velocities_at(positions)
        across = velocities - np.outer(velocities[:, 0], FORWARD)
        speed = np.sqrt((across * across).sum(axis=1))
        angle = np.arctan2(speed, velocities[:, 0])
        sine = np.sin(angle)

        # The last one brings the force back to zero when the air comes from directly behind
        linear_angle = np.minimum(np.minimum(angle, self._largest_angle), np.pi - angle)
        crossflow = np.interp(mach * sine, self._crossflow_mach, self._crossflow_coefficient)
        coefficient = slope * linear_angle + self._crossflow_share * crossflow * sine**2

        return -(coefficient / np.where(speed > 0.0, speed, 1.0))[:, None] * across


    def _axial_force(self, mach):
        """Coefficient of the force along the body at each station, positive toward the tail."""

        coefficient = at_mach(mach, self._mach, self._axial)
        credit = np.interp(mach, self._base_mach, self._power_on_credit)

        cosine = np.cos(self.freestream.total_angle_of_attack.value)
        limit = np.cos(self._largest_angle)
        angle_factor = 1.0 / cosine**2 if cosine >= limit else cosine / limit**3

        return angle_factor * (coefficient - self.power_on.value * credit * self._last)


    def _read(self, map_file):

        with h5py.File(map_file, "r") as file:

            self._stations = file["airframe/axes/station"][()]
            self._mach = file["airframe/axes/mach"][()]
            self._axial = file["airframe/outputs/axial"][()]
            self._normal_slope = file["airframe/outputs/normal_slope"][()]

            self._base_mach = file["base/axes/mach"][()]
            self._power_on_credit = file["base/outputs/power_on_credit"][()]

            self._crossflow_mach = file["crossflow/axes/crossflow_mach"][()]
            self._crossflow_coefficient = file["crossflow/outputs/coefficient"][()]
            self._crossflow_share = file["crossflow_shape/outputs/share"][()]

            self._area = float(file["reference/area"][()])
            self._diameter = float(file["reference/diameter"][()])
            self._largest_angle = float(file["reference/maximum_angle_of_attack"][()])

        # The base is at the last station
        self._last = np.zeros(len(self._stations))
        self._last[-1] = 1.0


FORWARD = np.array([1.0, 0.0, 0.0])


# ---- One Value per Station, From a Table of Mach and Station ---- #
def at_mach(mach, machs, table):

    i = min(np.searchsorted(machs, mach, side="right"), len(machs) - 1)
    fraction = (mach - machs[i - 1]) / (machs[i] - machs[i - 1])

    return table[i - 1] + fraction * (table[i] - table[i - 1])

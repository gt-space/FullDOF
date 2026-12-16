import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Airframe(Component):
    """Aerodynamic load on the airframe, without canards, from its distribution along the body.

    Each station sees its own airflow, including the part due to body rotation, so the loads damp
    pitch and yaw. Their sums are the force on the body and the moment about its origin, the dry CG.
    The map has to cover the Mach number; it holds its lowest Mach number's coefficients down to rest.

    Past the map's largest angle of attack, the linear normal force holds its value at that angle
    until the flow nears tail-first, and the axial force fades out and reverses as the flow turns
    around. Those loads are only rough, so out_of_range is set to 1."""

    def __init__(
        self,
        name: str,
        network: Network,
        file,
        nose_tip_position,
        velocity_body: StateArray,
        angular_velocity: StateArray,
        airspeed: State,
        mach_number: State,
        dynamic_pressure: State,
        power_on: State,
        drag_multiplier: State,
        force: StateArray,
        moment: StateArray,
        center_of_pressure: State = None,
        out_of_range: State = None,
    ):
        self.setup()

        self._mach = file.read("airframe/axes/mach")
        self._normal_slope = file.read("airframe/outputs/normal_slope")
        self._axial = file.read("airframe/outputs/axial")
        self._power_on_credit = file.read("base/outputs/power_on_credit")

        self._crossflow_mach = file.read("crossflow/axes/crossflow_mach")
        self._crossflow = file.read("crossflow/outputs/coefficient")
        self._crossflow_share = file.read("crossflow_shape/outputs/share")

        self._area = float(file.read("reference/area"))
        self._maximum_angle = float(file.read("reference/maximum_angle_of_attack"))

        # Stations run aft from the nose tip, and +Z points toward the nose
        self.station_z = float(nose_tip_position[2]) - file.read("airframe/axes/station")

        del self.file, self.nose_tip_position


    def station_loads(self, velocity, angular_velocity, mach_number, dynamic_pressure, power_on=0.0, drag_multiplier=1.0):
        """Body-frame force at each station [N], shape (stations, 3)."""

        normal_slope, axial, power_on_credit = self._at_mach(mach_number)
        pressure_area = dynamic_pressure * self._area
        limit = self._maximum_angle

        # ---- Normal Force ---- #
        # Rotation moves the air across the body by omega x r at each station
        lateral_x = velocity[0] + angular_velocity[1] * self.station_z
        lateral_y = velocity[1] - angular_velocity[0] * self.station_z
        lateral = np.hypot(lateral_x, lateral_y)

        angle = np.arctan2(lateral, velocity[2])
        sine = np.sin(angle)
        crossflow = np.interp(mach_number * sine, self._crossflow_mach, self._crossflow)

        normal = pressure_area * (
            normal_slope * np.minimum(np.minimum(angle, limit), np.pi - angle)
            + crossflow * self._crossflow_share * sine**2
        )
        normal /= np.where(lateral > 0.0, lateral, 1.0)

        # ---- Axial Force ---- #
        angle = np.arctan2(np.hypot(velocity[0], velocity[1]), velocity[2])

        if angle <= limit:
            axial_factor = 1.0 / np.cos(angle)**2
        else:
            axial_factor = np.cos(angle) / np.cos(limit)**3

        axial = drag_multiplier * axial
        axial[-1] -= drag_multiplier * power_on * power_on_credit

        return np.column_stack((
            -normal * lateral_x,
            -normal * lateral_y,
            -pressure_area * axial_factor * axial,
        ))


    def _at_mach(self, mach_number):

        if not 0.0 <= mach_number <= self._mach[-1]:
            raise ValueError(f"{self.name}: Mach {mach_number:.3f} is outside the aerodynamics map (0 to {self._mach[-1]:g})")

        i = min(np.searchsorted(self._mach, mach_number, side="right"), len(self._mach) - 1)
        fraction = (mach_number - self._mach[i - 1]) / (self._mach[i] - self._mach[i - 1])

        return (
            table[i - 1] + fraction * (table[i] - table[i - 1])
            for table in (self._normal_slope, self._axial, self._power_on_credit)
        )


    def evaluate_states(self):

        velocity = np.asarray(self.velocity_body.value, dtype=float)
        mach_number = float(self.mach_number.value)

        loads = self.station_loads(
            velocity,
            np.asarray(self.angular_velocity.value, dtype=float),
            mach_number,
            float(self.dynamic_pressure.value),
            float(self.power_on.value),
            float(self.drag_multiplier.value),
        )

        self.force.value = loads.sum(axis=0)
        self.moment.value = np.array([
            -self.station_z @ loads[:, 1],
            self.station_z @ loads[:, 0],
            0.0,
        ])

        # Small-angle center of pressure
        normal_slope, _, _ = self._at_mach(mach_number)
        self.center_of_pressure.value = normal_slope @ self.station_z / normal_slope.sum()

        moving = float(self.airspeed.value) > 1e-6
        angle = np.arctan2(np.hypot(velocity[0], velocity[1]), velocity[2])
        self.out_of_range.value = float(moving and angle > self._maximum_angle)

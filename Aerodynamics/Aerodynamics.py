import numpy as np
from fullflow import (
    Component,
    Map,
    Network,
    State,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    AERODYNAMICS_MAP,
    ANGULAR_VELOCITY,
    CG_WET_BODY,
    COMBUSTION_STATE,
    AIR_RELATIVE_VELOCITY_BODY,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
    MACH_NUMBER,
    AIRSPEED,
    DYNAMIC_PRESSURE,
    ANGLE_OF_ATTACK,
    SIDESLIP_ANGLE,
    TOTAL_ANGLE_OF_ATTACK,
    AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY,
    AERODYNAMIC_FORCE_BODY,
    AERODYNAMIC_MOMENT_BODY,
    CENTER_OF_PRESSURE_BODY,
    STATIC_MARGIN,
)
from .Freestream import Freestream, StationAirflow
from .NormalForce import NormalForce
from .AxialForce import AxialForce


# ---- Constants ---- #
BODY_AXIS = LAYOUT_MAP.read("geometry/features/airframe/axis_body")     # unit vector toward the nose
REFERENCE_AREA = AERODYNAMICS_MAP.read("reference/area")
REFERENCE_DIAMETER = AERODYNAMICS_MAP.read("reference/diameter")
MAXIMUM_ANGLE = AERODYNAMICS_MAP.read("reference/maximum_angle_of_attack")
MACH_TABLE = AERODYNAMICS_MAP.read("airframe/axes/mach")

# Position of each station relative to dry CG, shape (stations, 3) [m]
STATIONS_BODY = State(
    LAYOUT_MAP.read("geometry/features/airframe/nose_tip_position_body")
    - np.outer(AERODYNAMICS_MAP.read("airframe/axes/station"), BODY_AXIS)
)


# ---- Freestream Conditions ---- #
AIRSPEED <<= AIR_RELATIVE_VELOCITY_BODY.norm()
DYNAMIC_PRESSURE <<= 0.5 * AMBIENT_DENSITY * AIRSPEED**2


# ---- Freestream ---- #
VehicleFreestream = Freestream(
    "Vehicle Freestream",
    Vehicle,
    body_axis=BODY_AXIS,
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    airspeed=AIRSPEED,
    speed_of_sound=AMBIENT_SPEED_OF_SOUND,
    mach_number=MACH_NUMBER,
    angle_of_attack=ANGLE_OF_ATTACK,
    sideslip_angle=SIDESLIP_ANGLE,
    total_angle_of_attack=TOTAL_ANGLE_OF_ATTACK,
)


# ---- Airflow at Each Station ---- #
AirframeAirflow = StationAirflow(
    "Airframe Airflow",
    Vehicle,
    station_position=STATIONS_BODY,
    body_axis=BODY_AXIS,
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
)


# ---- Coefficients at the Current Mach Number ---- #
class MachTable(Component):
    """One value per station, interpolated between the rows of a (Mach, station) table."""

    def __init__(
        self,
        name: str,
        network: Network,
        mach_table: State,
        table: State,
        mach_number: State,
        output: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        mach = self.mach_number.value
        machs = self.mach_table.value
        table = self.table.value

        if not machs[0] <= mach <= machs[-1]:
            raise ValueError(f"{self.name}: Mach {mach:.3f} is outside the map ({machs[0]:g} to {machs[-1]:g})")

        i = min(np.searchsorted(machs, mach, side="right"), len(machs) - 1)
        fraction = (mach - machs[i - 1]) / (machs[i] - machs[i - 1])

        self.output.value = table[i - 1] + fraction * (table[i] - table[i - 1])


NormalSlope = MachTable(
    "Airframe Normal Force Slope",
    Vehicle,
    mach_table=MACH_TABLE,
    table=AERODYNAMICS_MAP.read("airframe/outputs/normal_slope"),
    mach_number=MACH_NUMBER,
)

AxialCoefficient = MachTable(
    "Airframe Axial Coefficient",
    Vehicle,
    mach_table=MACH_TABLE,
    table=AERODYNAMICS_MAP.read("airframe/outputs/axial"),
    mach_number=MACH_NUMBER,
)

BaseDrag = Map.from_hdf5(
    "Base Drag",
    Vehicle,
    CONFIG.AERODYNAMICS_MAP,
    group="base",
    inputs={"mach": MACH_NUMBER},
)


# ---- Load at Each Station ---- #
AirframeNormalForce = NormalForce(
    "Airframe Normal Force",
    Vehicle,
    slope=NormalSlope.output,
    crossflow_share=AERODYNAMICS_MAP.read("crossflow_shape/outputs/share"),
    crossflow_mach_table=AERODYNAMICS_MAP.read("crossflow/axes/crossflow_mach"),
    crossflow_coefficient_table=AERODYNAMICS_MAP.read("crossflow/outputs/coefficient"),
    maximum_angle=MAXIMUM_ANGLE,
    mach_number=MACH_NUMBER,
    dynamic_pressure=DYNAMIC_PRESSURE,
    reference_area=REFERENCE_AREA,
    crossflow_velocity=AirframeAirflow.crossflow_velocity,
    angle_of_attack=AirframeAirflow.angle_of_attack,
)

AirframeAxialForce = AxialForce(
    "Airframe Axial Force",
    Vehicle,
    coefficient=AxialCoefficient.output,
    power_on_credit=BaseDrag.power_on_credit,
    power_on=COMBUSTION_STATE,
    drag_multiplier=CONFIG.DRAG_MULTIPLIER,
    maximum_angle=MAXIMUM_ANGLE,
    dynamic_pressure=DYNAMIC_PRESSURE,
    reference_area=REFERENCE_AREA,
    body_axis=BODY_AXIS,
    angle_of_attack=TOTAL_ANGLE_OF_ATTACK,
)

AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY <<= AirframeNormalForce.force + AirframeAxialForce.force


# ---- Total Force and Moment About Dry CG ---- #
AERODYNAMIC_FORCE_BODY <<= AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY.sum(axis=0)
AERODYNAMIC_MOMENT_BODY <<= STATIONS_BODY.cross(AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY).sum(axis=0)


# ---- Static Stability (small angle of attack) ---- #
CENTER_OF_PRESSURE_BODY <<= STATIONS_BODY.T @ NormalSlope.output / NormalSlope.output.sum()
STATIC_MARGIN <<= (CG_WET_BODY - CENTER_OF_PRESSURE_BODY).dot(BODY_AXIS) / REFERENCE_DIAMETER

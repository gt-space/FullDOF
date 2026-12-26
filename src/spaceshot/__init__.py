"""
spaceshot: 6DOF flight simulation for rockets, solved together with its fluid systems.
"""

__version__ = "0.0.1"

from spaceshot.Aerodynamics import AxialForce, Freestream, MachTable, NormalForce, StationAirflow
from spaceshot.Dynamics import Coriolis, Kinematics, Kinetics, Orientation, Velocity
from spaceshot.Environment import Earth, Gravity, Location
from spaceshot.Layout import Inertia, Layout, LayoutGenerator
from spaceshot.MonteCarlo import MonteCarlo


__all__ = [
    "AxialForce",
    "Coriolis",
    "Earth",
    "Freestream",
    "Gravity",
    "Inertia",
    "Kinematics",
    "Kinetics",
    "Layout",
    "LayoutGenerator",
    "Location",
    "MachTable",
    "MonteCarlo",
    "NormalForce",
    "Orientation",
    "StationAirflow",
    "Velocity",
]

"""
FullDOF: 6DOF flight simulation for any vehicle, solved together with its fluid systems.
"""

__version__ = "0.0.1"

from fulldof.Dynamics import Body, Load, Stage
from fulldof.Environment import Coriolis, Gravity, Planet
from fulldof.Layout import Inertia, Layout, LayoutGenerator


__all__ = [
    "Body",
    "Coriolis",
    "Gravity",
    "Inertia",
    "Layout",
    "LayoutGenerator",
    "Load",
    "Planet",
    "Stage",
]

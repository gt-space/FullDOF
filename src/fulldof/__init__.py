"""
FullDOF: 6DOF flight simulation for any vehicle, solved together with its fluid systems.
"""

__version__ = "0.0.1"

from fulldof.Dynamics import Body, Load, Stage
from fulldof.Layout import Inertia, Layout, LayoutGenerator
from fulldof.Vehicle import Vehicle


__all__ = [
    "Body",
    "Inertia",
    "Layout",
    "LayoutGenerator",
    "Load",
    "Stage",
    "Vehicle",
]

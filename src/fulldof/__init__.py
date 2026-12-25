"""
FullDOF: 6DOF flight simulation for any vehicle, solved together with its fluid systems.
"""

__version__ = "0.0.1"

from fulldof.Commodity import Commodity
from fulldof.Dynamics import Body, Force, Stage
from fulldof.Layout import Inertia, Layout, LayoutGenerator


__all__ = [
    "Body",
    "Commodity",
    "Force",
    "Inertia",
    "Layout",
    "LayoutGenerator",
    "Stage",
]

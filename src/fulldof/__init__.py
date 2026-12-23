"""
FullDOF: 6DOF flight simulation for any vehicle, solved together with its fluid systems.
"""

__version__ = "0.0.1"

from fulldof.Layout import Container, Inertia, Layout, LayoutGenerator, Part, Shape
from fulldof.Vehicle import Vehicle


__all__ = [
    "Container",
    "Inertia",
    "Layout",
    "LayoutGenerator",
    "Part",
    "Shape",
    "Vehicle",
]

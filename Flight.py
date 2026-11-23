"""Run the flight simulation using the shared network defined in Vehicle.py."""

from fullflow import Transient

import CONFIGURATION as CONFIG
from Vehicle import Vehicle

# Importing each system registers its components on the shared network.
from Environment import *
from Aerodynamics import *
from Dynamics import *
from Controls import *
from Fluids import *
from Sequences import *
from Layout import *


def fly():

    print(Vehicle)

    return Transient(Vehicle).solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=CONFIG.FILENAME,
        verbose=CONFIG.VERBOSE,
        statistics=CONFIG.STATISTICS,
        jacobian_method=CONFIG.JACOBIAN_METHOD,
    )


if __name__ == "__main__":
    fly()

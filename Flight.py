from fullflow import (
    Transient,
)

import CONFIGURATION as CONFIG
from Vehicle import Vehicle

from Environment import *
from Aerodynamics import *
from Dynamics import *
from Controls import *
from Fluids import *
from Sequences import *
from Layout import *


Solver = Transient(Vehicle)


def initialize():

    Solver.initialize(
        verbose=CONFIG.VERBOSE,
        statistics=CONFIG.STATISTICS,
        jacobian_method=CONFIG.JACOBIAN_METHOD,
    )

    return Vehicle.snapshot()


def fly(filename=CONFIG.FILENAME):

    return Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=filename,
        verbose=CONFIG.VERBOSE,
        statistics=CONFIG.STATISTICS,
        jacobian_method=CONFIG.JACOBIAN_METHOD,
        history="tracked"
    )


if __name__ == "__main__":

    initialize()
    fly()
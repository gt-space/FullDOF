from fullflow import (
    Transient,
)

import CONFIGURATION as CONFIG
from Vehicle import Vehicle

from Environment import *
from Aerodynamics import *
from Dynamics import *
from Dynamics import set_initial_momentum
from Controls import *
from Fluids import *
from Sequences import *
from Layout import *


Solver = Transient(Vehicle)


def initialize():

    # The first pass resolves the mass properties, which set the momentum of
    # a vehicle turning with the Earth on the pad. The second pass resolves
    # everything around that momentum.
    Solver.initialize(jacobian_method=CONFIG.JACOBIAN_METHOD)

    set_initial_momentum()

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
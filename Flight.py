from fullflow import SteadyState, Transient

import CONFIGURATION as CONFIG
from Vehicle import Vehicle

from Environment import *
from Aerodynamics import *
from Dynamics import *
from Controls import *
from Fluids import *
from Sequences import *
from Layout import *


def initialize():

    SteadyState(Vehicle).solve(
        verbose=CONFIG.VERBOSE,
        statistics=CONFIG.STATISTICS,
        jacobian_method=CONFIG.JACOBIAN_METHOD,
    )

    return Vehicle.snapshot()


def fly(filename=CONFIG.FILENAME):

    return Transient(Vehicle).solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=filename,
        verbose=CONFIG.VERBOSE,
        statistics=CONFIG.STATISTICS,
        jacobian_method=CONFIG.JACOBIAN_METHOD,
        max_step_retries=0,
    )


if __name__ == "__main__":

    initialize()
    fly()
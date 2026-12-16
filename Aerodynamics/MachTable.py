import numpy as np
from fullflow import (
    Component,
    Network,
    State,
)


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

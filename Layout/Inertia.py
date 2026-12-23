import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)



class Inertia(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        fluids: list,
        dry_mass: State,
        dry_inertia,
        wet_mass: State = None,
        first_moment: StateArray = None,
        cg_wet_body: StateArray = None,
        inertia_about_dry_cg: State = None,
        inertia_about_wet_cg: State = None,
    ):
        self.setup()


    @property
    def ignored_export_attributes(self):
        return {"fluids"}


    def evaluate_states(self):

        mass = float(self.dry_mass.value)
        h = np.zeros(3)
        I = np.array(self.dry_inertia.value, copy=True)

        for distribution, gas_mass, gas_density, liquid_mass, liquid_density in self.fluids:

            mg = float(gas_mass.value)
            rho_g = float(gas_density.value)

            ml = float(liquid_mass.value) if isinstance(liquid_mass, State) else float(liquid_mass)
            rho_l = float(liquid_density.value) if isinstance(liquid_density, State) else float(liquid_density)

            vl = float(distribution.liquid_volume.value)

            ql = distribution.liquid_first_moment.value
            tl = distribution.liquid_inertia.value

            if (ml > 0 and vl <= 0) or (mg > 0 and vl >= distribution.total_volume):
                raise ValueError("Nonzero fluid mass has zero occupied volume")

            mass += ml + mg

            h += rho_l * ql + rho_g * (distribution.total_first_moment - ql)
            I += rho_l * tl + rho_g * (distribution.total_inertia - tl)

        cg = h / mass

        self.wet_mass.value = mass
        self.first_moment.value = h
        self.cg_wet_body.value = cg
        self.inertia_about_dry_cg.value = I
        self.inertia_about_wet_cg.value = I - mass * (np.dot(cg, cg) * np.eye(3) - np.outer(cg, cg))

import numpy as np
from fullflow import Component, Network, State, StateArray


class Inertia(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        fluids: list,
        dry_mass: State,
        dry_inertia,
        settling_direction,
        wet_mass: State = None,
        first_moment: State = None,
        cg_wet_body: StateArray = None,
        inertia_about_dry_cg: State = None,
        inertia_about_wet_cg: State = None,
    ):
        self.setup()
        self.fluids = fluids


    @property
    def ignored_export_attributes(self):
        return {"fluids"}


    def evaluate_states(self):

        mass = float(self.dry_mass.value)
        h = np.zeros(3)
        I = np.array(self.dry_inertia.value, copy=True)

        direction = np.asarray(self.settling_direction.value, dtype=float)

        for distribution, gas_mass, liquid_mass, liquid_volume in self.fluids:

            mg = float(gas_mass.value)
            ml = float(liquid_mass.value) if isinstance(liquid_mass, State) else float(liquid_mass)
            vl = float(liquid_volume.value) if isinstance(liquid_volume, State) else float(liquid_volume)

            vl, ql, tl, _ = distribution.at(vl, direction)
            vg = distribution.volume - vl

            if (ml > 0 and vl <= 0) or (mg > 0 and vg <= 0):
                raise ValueError("Nonzero fluid mass has zero occupied volume")

            rho_l = ml / vl if vl > 0 else 0.0  # assumes constant density for liquid volume
            rho_g = mg / vg if vg > 0 else 0.0  # assumes constant density for gas volume

            mass += ml + mg

            h += rho_l * ql + rho_g * (distribution.first_moment - ql)
            I += rho_l * tl + rho_g * (distribution.inertia - tl)

        cg = h / mass

        self.wet_mass.value = mass
        self.first_moment.value = h
        self.cg_wet_body.value = cg
        self.inertia_about_dry_cg.value = I
        self.inertia_about_wet_cg.value = I - mass * (np.dot(cg, cg) * np.eye(3) - np.outer(cg, cg))

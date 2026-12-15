# Pressurant Collapse

How FullDOF models pressurant collapse in the propellant tanks, starting from the definition of the
collapse factor and ending with the code in `Fluids/Tanks.py`.

## Summary

Collapse is modelled as a heat sink on each tank's ullage gas:

$$
\dot Q = -\left(1 - \frac{1}{CF}\right)\dot m\left[(h_{in} - h) + \frac{c_p}{\beta}\right]
$$

- $\dot m$ is the pressurant mass flow delivered to the tank.
- $h_{in}$ is the total enthalpy of the delivered gas.
- $h$, $c_p$ and $\beta$ are properties of the ullage gas at its current pressure and temperature.

The heat sink makes the tank need $CF$ times the pressurant an adiabatic ullage would need. All of
the delivered gas stays in the ullage, so the gas ends up colder and denser, as it does physically.
The COPV is not modified. It supplies more gas because the bang-bang controller keeps the valves open
longer to hold tank pressure.

Setting `OX_COLLAPSE_FACTOR = FUEL_COLLAPSE_FACTOR = 1.0` turns the model off.

## 1. Definition of the collapse factor

The collapse factor compares the pressurant mass actually needed to expel the propellant with the mass
an ideal tank would need:

$$
CF = \frac{m_{pressurant,\ actual}}{m_{pressurant,\ ideal}} \ge 1
$$

Here **ideal** means an adiabatic, well-mixed ullage with no heat transfer and no mass transfer
(condensation or dissolution into the propellant), held at the same pressure while expelling the same
propellant. That is exactly what the ullage `Volume` component models with `heat_rate = 0`. Any
$CF$ entered in config must be defined against this baseline. Some sources compare against pressurant
at the inlet temperature instead, which gives a different number.

Physically, collapse happens mostly because the warm pressurant gives up heat to the cold propellant
and tank walls. The gas cools and densifies, so more mass is needed to fill the same volume at the
same pressure.

## 2. Modelling choice

Two lumped approaches reproduce a given $CF$:

| | Mass split | Heat sink (used) |
|---|---|---|
| How | Only $\dot m/CF$ enters the ullage; the rest is set aside | All of $\dot m$ enters; heat $\dot Q$ is removed |
| Ullage temperature | Follows the ideal path (too warm) | Physically colder |
| Gas mass | Needs separate bookkeeping to stay on board | Conserved in the ullage automatically |
| Relief valve | Vents gas at the wrong temperature | Vents the real, colder gas |

The heat sink is used because it is closer to the physics and needs no extra states. The rest of this
document derives the heat rate that makes it reproduce $CF$ exactly.

## 3. Derivation

### 3.1 Control volume

The control volume is the ullage gas, treated as one uniform, well-mixed region with:

- volume $V(t)$, which grows as propellant drains;
- uniform pressure $p$, temperature $T$, density $\rho$, specific internal energy $u$ and specific enthalpy $h = u + p/\rho$;
- pressurant inflow $\dot m$ with total enthalpy $h_{in}$;
- heat $\dot Q$ into the gas (negative means heat leaving);
- boundary work $p\dot V$ done on the propellant;
- no outflow (relief valve closed).

### 3.2 Conservation equations

Mass:

$$
\frac{d}{dt}(\rho V) = V\dot\rho + \rho\dot V = \dot m
$$

Energy:

$$
\frac{d}{dt}(\rho V u) = \dot m\,h_{in} + \dot Q - p\dot V
$$

Expanding the left side of the energy equation and using the mass equation:

$$
\frac{d}{dt}(\rho V u) = u\,\frac{d}{dt}(\rho V) + \rho V\dot u = \dot m\,u + \rho V\dot u
$$

so

$$
\rho V\dot u = \dot m\,(h_{in} - u) + \dot Q - p\dot V \qquad (1)
$$

### 3.3 Solving for the required inflow

Write the internal energy as a function of pressure and density, $u = u(p, \rho)$, so that

$$
\dot u = u_p\,\dot p + u_\rho\,\dot\rho,\qquad
u_p \equiv \left(\frac{\partial u}{\partial p}\right)_\rho,\qquad
u_\rho \equiv \left(\frac{\partial u}{\partial \rho}\right)_p
$$

From the mass equation, $\dot\rho = (\dot m - \rho\dot V)/V$. Substituting both into (1):

$$
\rho V u_p\,\dot p + \rho\,u_\rho\,(\dot m - \rho\dot V) = \dot m\,(h_{in} - u) + \dot Q - p\dot V
$$

Collecting the $\dot m$ terms gives the inflow needed to produce a pressure rate $\dot p$ and volume rate
$\dot V$ from the current state:

$$
\dot m = \frac{N - \dot Q}{D}
$$

with

$$
N = \rho V u_p\,\dot p + (p - \rho^2 u_\rho)\,\dot V,\qquad
D = h_{in} - u - \rho\,u_\rho
$$

$N$ depends only on the current state and on $\dot p$ and $\dot V$. $D$ depends only on the current state and
the inflow enthalpy.

### 3.4 Applying the collapse condition

An adiabatic ullage ($\dot Q = 0$) at the same state, with the same $\dot p$ and $\dot V$, needs

$$
\dot m_{ad} = \frac{N}{D}
$$

Collapse means the real tank needs $CF$ times that:

$$
\frac{N - \dot Q}{D} = CF\,\frac{N}{D}
\quad\Rightarrow\quad
\dot Q = -(CF - 1)\,N = -(CF - 1)\,D\,\dot m_{ad}
$$

The model is driven by the inflow that actually arrives, $\dot m = CF\,\dot m_{ad}$, so

$$
\dot Q = -\left(1 - \frac{1}{CF}\right)\dot m\,D \qquad (2)
$$

With this heat sink, the ullage responds to a delivered flow $\dot m$ exactly as an adiabatic ullage would
respond to $\dot m/CF$. The pressure controller therefore draws $CF$ times as much pressurant.

### 3.5 Writing D in tabulated properties

$D$ contains $(\partial u/\partial\rho)_p$, which is not a standard tabulated property. Start from
$u = h - p/\rho$. At constant pressure,

$$
\left(\frac{\partial u}{\partial \rho}\right)_p = \left(\frac{\partial h}{\partial \rho}\right)_p + \frac{p}{\rho^2}
$$

so

$$
D = h_{in} - \left(u + \frac{p}{\rho}\right) - \rho\left(\frac{\partial h}{\partial \rho}\right)_p
  = h_{in} - h - \rho\left(\frac{\partial h}{\partial \rho}\right)_p
$$

At constant pressure, $h$ and $\rho$ both change only through temperature:

$$
\left(\frac{\partial h}{\partial \rho}\right)_p
= \frac{(\partial h/\partial T)_p}{(\partial \rho/\partial T)_p}
= \frac{c_p}{-\rho\beta},
\qquad
\beta \equiv -\frac{1}{\rho}\left(\frac{\partial \rho}{\partial T}\right)_p
$$

where $\beta$ is the isobaric thermal expansion coefficient. Therefore

$$
D = (h_{in} - h) + \frac{c_p}{\beta}
$$

Substituting into (2) gives the model:

$$
\boxed{\dot Q = -\left(1 - \frac{1}{CF}\right)\dot m\left[(h_{in} - h) + \frac{c_p}{\beta}\right]}
$$

All quantities in the bracket come straight from the real-fluid (CoolProp) pressurant map. No
ideal-gas assumption is made.

### 3.6 Checks on the result

**Ideal-gas limit.** For an ideal gas, $\beta = 1/T$, and with absolute enthalpy $h = c_pT$:

$$
D = c_pT_{in} - c_pT + c_pT = c_pT_{in}
\quad\Rightarrow\quad
\dot Q = -\left(1 - \frac{1}{CF}\right)\dot m\,c_pT_{in}
$$

This is the classic result. It is easy to confirm independently: for an ideal gas the ullage internal
energy is $U = pV/(\gamma - 1)$, which depends only on $p$ and $V$. Two tanks with the same $p(t)$ and
$V(t)$ must then have the same net energy input, and the extra $(CF - 1)$ portion of the inflow
enthalpy must leave as heat.

**Reference-state independence.** CoolProp's enthalpy has an arbitrary reference state. Only the
difference $h_{in} - h$ appears, and $c_p$ and $\beta$ are derivatives, so the result does not depend on
that reference. This holds as long as $h_{in}$ and $h$ come from the same property map, as they do here:
the COPV and both ullages use the same pressurant group.

**Ullage temperature.** For a nearly ideal gas at the same $p$ and $V$, holding $CF$ times the mass means

$$
T \approx \frac{T_{ideal}}{CF}
$$

## 4. Implementation

### 4.1 Property map

`Generators/FluidsMapGenerator.py` adds two outputs to the pressurant group, both from thermoprop's
CoolProp-backed `Fluid`:

| Map output | thermoprop property | CoolProp key | Units |
|---|---|---|---|
| `specific_heat_cp` | `Fluid.specific_heat_cp` | `cpmass` | J/(kg·K) |
| `thermal_expansion_coefficient` | `Fluid.thermal_expansion_coefficient` | `isobaric_expansion_coefficient` | 1/K |

### 4.2 Heat rate (`Fluids/Tanks.py`)

```python
OX_COLLAPSE_HEAT_RATE = State()
OX_COLLAPSE_HEAT_RATE <<= (
    -(1.0 - 1.0 / CONFIG.OX_COLLAPSE_FACTOR) * OX_PRESSURANT_FLOW
    * (
        OX_PRESSURANT_TOTAL_ENTHALPY - OxUllageGas.enthalpy
        + OxUllageGas.specific_heat_cp / OxUllageGas.thermal_expansion_coefficient
    )
)
```

The fuel tank is identical, with the fuel-side states.

| Symbol | Code |
|---|---|
| $\dot m$ | `OX_PRESSURANT_FLOW` (lo-flow + hi-flow orifices) |
| $h_{in}$ | `OX_PRESSURANT_TOTAL_ENTHALPY` (flow-weighted orifice total enthalpy) |
| $h$, $c_p$, $\beta$ | `OxUllageGas.enthalpy`, `.specific_heat_cp`, `.thermal_expansion_coefficient` |
| $\dot Q$ | `OX_COLLAPSE_HEAT_RATE`, passed as `heat_rate` to the `OxUllage` `Volume` |

`heat_rate` is positive into the volume, so the negative sign removes heat. When no pressurant is
flowing, $\dot Q = 0$.

### 4.3 What is not modified

- **COPV:** its extra blowdown comes from the bang-bang controller holding tank pressure.
- **Orifices and controller logic:** unchanged.
- **Mass properties:** all pressurant stays in the ullage, so `Layout`/`Inertia` need no changes.

## 5. Assumptions and limitations

1. **Baseline.** $CF$ is relative to an adiabatic, well-mixed ullage with no mass transfer.
2. **Local collapse factor.** At every instant the tank needs $CF$ times what an adiabatic ullage *at its
   current state* would need. For an ideal gas this equals the whole-burn definition, because $D = c_pT_{in}$
   does not depend on the ullage state. For a real gas it is the consistent local version, and the total
   pressurant ratio can differ from $CF$ by a few percent. GN2 at typical tank conditions is close to ideal
   (compressibility factor about 0.97–0.99).
3. **Collapse is heat only.** Condensation and dissolution of pressurant into the propellant are not
   modelled; the gas mass stays in the ullage.
4. **Uniform ullage.** No thermal stratification (warm top, cold near the liquid surface) or
   inlet-diffuser effects.
5. **Constant CF.** Real collapse is usually stronger early in the burn. A constant CF gets the total
   right, but not when the gas is used.
6. **Heat sink only.** The removed heat is not added to the propellant or the walls. The propellant
   temperature is fixed, and boil-off or warming of the liquid is not modelled.
7. **Relief venting.** The derivation assumes no outflow. The same heat rate is applied while the relief
   valve is open, so $CF$ is only approximately preserved during venting.
8. **Physical limit on CF.** The ullage cannot get colder than the propellant, and it must stay above
   the pressurant's saturation temperature. The pressurant map also stops at 100 K. A rough upper bound
   for a LOX tank is $CF \lesssim T_{ideal}/T_{LOX} \approx 2.5$. Too large a $CF$ shows up as the ullage
   temperature approaching 100 K.

## 6. Verification

1. **CF = 1 on both tanks:** results match a run without the model exactly.
2. **CF = 1.5 on one tank,** compared with the CF = 1 run:
   - tank pressure history is about the same;
   - pressurant delivered to that tank (integrated `*_PRESSURANT_FLOW`) is about 1.5×;
   - ullage temperature ends at about the CF = 1 value ÷ 1.5;
   - the bang-bang valve is open more of the time;
   - COPV pressure and temperature end lower.
3. **Ideal-gas cross-check:** the heat rate agrees with $-(1 - 1/CF)\,\dot m\,c_pT_{COPV}$ to within a few percent.

## Nomenclature

| Symbol | Meaning | Units |
|---|---|---|
| $CF$ | Collapse factor | – |
| $\dot m$ | Pressurant mass flow into the tank | kg/s |
| $\dot Q$ | Heat into the ullage gas (negative = removed) | W |
| $V$ | Ullage volume | m³ |
| $p$, $T$, $\rho$ | Ullage pressure, temperature, density | Pa, K, kg/m³ |
| $u$, $h$ | Ullage specific internal energy, enthalpy | J/kg |
| $h_{in}$ | Total enthalpy of the delivered pressurant | J/kg |
| $c_p$ | Ullage isobaric specific heat | J/(kg·K) |
| $\beta$ | Ullage isobaric thermal expansion coefficient | 1/K |
| $N$, $D$ | Intermediate terms defined in §3.3 | W, J/kg |
| $T_{ideal}$ | Ullage temperature of the adiabatic (CF = 1) case | K |

# FullDOF and Elytra Implementation Plan

**FullDOF** groups are physics that applies to any vehicle. **Elytra** groups are the things that make it Elytra.

The two are developed side by side. Each stage adds one kind of physics, and is checked on a solid rocket (against [RocketPy](https://github.com/RocketPy-Team/RocketPy)) and on Elytra before the next one starts.


## FullDOF Groups

| Group | What it adds | Comes from (old code) |
|---|---|---|
| **System** | No physics. `Vehicle`, and how things attach to it | `Vehicle.py` |
| **Layout** | Mass, CG and inertia of fixed parts; materials | `Layout`, `Inertia` |
| **Dynamics** | Position, velocity, attitude, acceleration | `Dynamics` |
| **Loads** | Thrust and other forces at a point | Part of `Motion` |
| **Commodities** | Fluids and solids that move, drain or burn; head pressure | `FluidDistribution`, `HeadPressure` |
| **Environment** | Earth, gravity, atmosphere, wind, terrain, launch rail | `Environment` |
| **Aerodynamics** | Airspeed, angle of attack, aero loads | `Aerodynamics` |
| **Sequences** | Apogee, touchdown, stopping a run | `Sequences/Apogee` |
| **MonteCarlo** | Perturbing, running and replaying | `MonteCarlo` |
| **Structures** | Bending, margins, vibration | New, later |

Not in FullDOF:

- **Controls**, because control laws belong to a vehicle.
- **Generators**, because FullDOF only reads finished tables.


## Elytra Groups

### Independent of FullDOF

These use only FullFlow or plain Python.

| Group | Contains |
|---|---|
| **CONFIGURATION** | All of Elytra's numbers |
| **Fluids** | Pressurization, tanks, engine |
| **Controls** | Bang-bang and valve logic |
| **Sequences** | Main valve timing |
| **Generators, Resources, Maps** | Scripts and tables from outside tools |

### Inputs to FullDOF

These describe Elytra using FullDOF's classes.

| Group | Contains |
|---|---|
| **Layout** | The CAD file, masses and materials |
| **Commodities** | Which fluid sits in which container |
| **Aerodynamics** | Elytra's aero table and reference sizes |
| **Environment** | Launch site and rail settings |
| **Flight, Dispersion** | What to run |

`Commodities` is the only place Elytra's fluids and FullDOF meet. With fixed acceleration and ambient pressure, `Fluids` should run without FullDOF, like a test on a stand. That lets fluids be debugged separately from flight.


## Stages

Finish both checks before starting the next stage. If a result then goes wrong, the new physics is the cause.

| Done | Stage | New physics | FullDOF group | Solid rocket check | Elytra check |
|---|---|---|---|---|---|
| [ ] | **0** | None | System | - | Same flight |
| [ ] | **1** | Fixed mass | Layout | Hand calculation | Same dry mass, CG, inertia |
| [ ] | **2** | Motion | Dynamics, Loads | Free fall, free spin, constant thrust | Compare with old motion |
| [ ] | **3** | Changing mass | Commodities | Rocket equation, then RocketPy with no air | Same wet mass, CG, inertia |
| [ ] | **4** | Earth and air | Environment | RocketPy's atmosphere and gravity | Same ambient conditions |
| [ ] | **5** | Aero | Aerodynamics | RocketPy with drag, then stability | Same loads |
| [ ] | **6** | Flight affecting fluids | Commodities (head pressure) | Not needed | Small, explainable change |
| [ ] | **7** | Launch and wind | Environment, Sequences | RocketPy with a rail and wind | Clear change |
| [ ] | **8** | Uncertainty | MonteCarlo | Any run replays exactly | Same nominal flight |
| [ ] | **Later** | Slosh, structures, parachute | Commodities, Structures, Loads | - | - |

---

## Waiting on FullFlow

FullDOF works with the released FullFlow, 5.0.1. These wait for the change described in the last section, [What to Change in FullFlow](#what-to-change-in-fullflow).

- [ ] In `Layout` and `Inertia`, write the inputs with a size: `center_of_gravity: StateArray[3] = None` and `unmodeled_mass_offset: StateArray[3] = (0.0, 0.0, 0.0)`.
- [ ] Remove every `vector(...)` line before `self.setup()`.
- [ ] In `Layout`, make the center of a part and of a container with `StateArray(...)` instead of `vector(...)`.
- [ ] Remove `src/fulldof/Vector.py`.
- [ ] In `pyproject.toml`, raise `fullflow>=5.0.1` to the release that has the change.

---

## What to Change in FullFlow

**Goal:** a constructor input written as a `StateArray` is always a `StateArray`, however it is given, so that the body of a constructor is only `self.setup()`.

### The problem

`Component.setup()` never looks at the annotations. It keeps a `State`, a `StateArray`, a `Component` or a list of Components as it is, and puts anything else into one `State`. So with `x: StateArray = None`, the same three numbers end up in different forms:

| Given | `self.x` is | `self.x.value` is | `self.x[0]` is |
|---|---|---|---|
| Nothing | One empty `State` | An error | An error |
| `(1.0, 2.0, 3.0)` or a list | One `State` | A tuple or a list, so `value * 2.0` is an error | A number |
| A NumPy array | One `State` | An array | A number |
| `[State(1.0), State(2.0), State(3.0)]` | One `State` | A list of States | A `State` |
| `2.0 * another_state_array` | One `State` | An array | A number |
| A `StateArray` | A `StateArray` | An array | A `State` |

Only the last one works everywhere. When `x[0]` is a number it cannot be tracked, connected or set by itself. When nothing is given, FullFlow cannot know that three States are needed.

### The rule

| Input is written as | `self.x` is |
|---|---|
| `StateArray[3]` or `StateArray[3, 3]` | Always a `StateArray` of that size |
| `StateArray` | Always a `StateArray`, with the size of what is given. It cannot be left out. |
| `StateArray \| None` | The same, but it can be left out. It is then one empty `State`, as now. |
| Anything else, such as `State`, `float` or `list[Component]` | The same as now |

And for an input that is a `StateArray`:

| Given | Becomes |
|---|---|
| Numbers, in a tuple, a list or a NumPy array | A new `State` for each number |
| A list with States in it | Those same States, and a new one for each number |
| A `StateArray` | The same object, so it stays connected |
| One `State` holding an array, or an expression | States that follow it |
| Nothing, with a size | Empty States for `evaluate_states` to fill |
| The wrong size, or one empty `State` | An error with the name of the component and the input |

### Change 1: `System/StateArray.py`

- [ ] Let `StateArray[3]` be written as an annotation.
- [ ] Let `StateArray` be made from plain numbers, such as `StateArray([0.0, 0.0, 1.0])`.
- [ ] Add `from_input`, which makes a `StateArray` out of anything in the table above.

At the top of the file:

```python
from types import GenericAlias
```

In the class, before `__init__`:

```python
    # StateArray[3] and StateArray[3, 3] give the size of a constructor input
    __class_getitem__ = classmethod(GenericAlias)
```

In `__init__`, inside `unpack`, just before the check for `(list, tuple, np.ndarray)`:

```python
            if isinstance(value, (int, float, np.number, np.bool_)):
                return (), [State(value)]
```

A new method, next to `full`:

```python
    @classmethod
    def from_input(cls, value, shape=None):
        """Make a StateArray from anything a constructor input can be given."""
        if value is None:
            if shape is None:
                raise TypeError("needs a value, or a size such as StateArray[3].")
            members = np.empty(shape, dtype=object)
            for index in np.ndindex(shape):
                members[index] = State()
            return cls(members)

        if is_state_like(value) and not isinstance(value, StateArray):
            # One State that holds an array, or an expression such as 2 * velocity: follow it
            if shape is None:
                if not value.is_assigned:
                    raise TypeError("needs a size, such as StateArray[3], to follow a State with no value yet.")
                shape = np.shape(value.value)
            elif not value.is_assigned and not getattr(value, "is_derived", True):
                raise TypeError("was given one empty State. Give it a StateArray, or leave it out.")
            return cls.from_input(None, shape).derive_from(value)

        array = value if isinstance(value, StateArray) else cls(value)
        if shape is not None and array.shape != shape:
            raise ValueError(f"has to have the shape {shape}, and was given {array.shape}.")
        return array
```

### Change 2: `System/Component.py`

- [ ] Read the annotations once for each class, and keep the result with the names and defaults that are already kept.
- [ ] In `setup`, send those inputs through `StateArray.from_input`.

At the top of the file:

```python
from types import UnionType
from typing import TYPE_CHECKING, Any, Union, get_args, get_origin

from .StateArray import StateArray
```

A new method, next to `_setup_parameters`. It returns the size and whether the input can be left out, or `None` when the input is not a `StateArray`. Annotations are text in a file that starts with `from __future__ import annotations`, so those are evaluated first.

```python
    @staticmethod
    def _array_annotation(annotation: Any, namespace: dict[str, Any]) -> tuple | None:
        """Size of an input written as a StateArray, and whether it can be left out."""
        if isinstance(annotation, str):
            if "StateArray" not in annotation:
                return None
            annotation = eval(annotation, namespace)

        choices = get_args(annotation) if get_origin(annotation) in (Union, UnionType) else (annotation,)
        for choice in choices:
            if choice is StateArray:
                return None, type(None) in choices
            if get_origin(choice) is StateArray:
                return get_args(choice), False
        return None
```

In `_setup_parameters`, before the loop:

```python
        arrays: dict[str, tuple] = {}
        namespace = getattr(inspect.unwrap(cls.__init__), "__globals__", {})
```

At the end of the loop, and in what is kept:

```python
            array = cls._array_annotation(parameter.annotation, namespace)
            if array is not None:
                arrays[name] = array

        cache = (tuple(names), defaults, arrays)
```

In `setup`, unpack the third value and use it right after `value = local_vars[attr_name]`:

```python
        parameters, defaults, arrays = self._setup_parameters()
```

```python
            if attr_name in arrays:
                shape, optional = arrays[attr_name]
                if value is not None or not optional:
                    try:
                        value = StateArray.from_input(value, shape)
                    except (TypeError, ValueError) as exc:
                        raise type(exc)(f"{self.name}: {attr_name} {exc}") from exc
```

The type hints of `_fullflow_setup_cache` and `_setup_parameters` also need `dict[str, tuple]` as a third part.

### What a component looks like afterwards

```python
class Inertia(Component):
    def __init__(
        self,
        name: str,
        network: Network,
        masses: list[Component],
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
    ):
        self.setup()
```

### Before changing it

- **One thing can stop a model that works now.** `x: StateArray = None`, with no size, becomes an error in a custom component. It has to be `StateArray[3]`, or `StateArray | None` if it is optional. To avoid that, let `from_input` be skipped when the value is `None` and there is no size. The input is then one empty `State`, as it is now.
- **An input that follows a `State` or an expression can only be read.** If the component also writes to it in `evaluate_states`, FullFlow raises an error. Give an output a `StateArray`, or leave it out.
- **Do not use a `State` or a `StateArray` as a default**, such as `offset: StateArray[3] = StateArray.full(3, 0.0)`. Python makes a default once, so every component would share it. Use plain numbers, such as `(0.0, 0.0, 0.0)`.

### What to test

- [ ] Every row of the second table under [The rule](#the-rule), with `StateArray[3]` and with `StateArray`.
- [ ] The same in a file that starts with `from __future__ import annotations`.
- [ ] Two components with the same default do not share States.
- [ ] A `StateArray`, or a list of States, is still connected after it is passed in.
- [ ] `x[0]` can be tracked before it has a value.
- [ ] `list[StateArray]` and `dict[str, StateArray]` are left as they are now.
- [ ] A steady and a transient solve, in Python and compiled.

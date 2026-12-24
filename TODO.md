# FullFlow Changes for FullDOF

These are for FullFlow, on the `performance` branch (5.0.2). FullDOF's `Load`, `Body` and `Stage` wait for the first one.


## 1. Fast Steps for Models With More Than 512 States (needed)

### The problem

When a model has more than 512 States that keep a history, FullFlow stops using its compiled step loop. The answers are still right, but every step then goes through the slower general solver. The table "Evaluated in Python" says:

```text
The step loop   accept_step (drivers.py, line 321): loop too long to unroll
```

A full vehicle passes 512 easily. Six bodies with two stages already did, before any fluids or aerodynamics.

### Where it comes from

- `src/fullflow/Engine/compiler/reader.py`, line 665: `MAX_UNROLL = 512`
- `src/fullflow/Engine/compiler/drivers.py`, `accept_step`, line 321:

```python
    for state in states:
        shift_history(state)
```

The compiler writes this loop out once for every State, and gives up past 512.

### How to see it

This uses only FullFlow:

```python
import sys, time
from fullflow import Component, Network, StateArray, Transient

class Cells(Component):
    def __init__(self, name: str, network: Network, temperature: StateArray[10], rate: StateArray[10] = None):
        self.setup()

    def evaluate_states(self):
        self.rate.value = -0.1 * self.temperature.value

    @property
    def dynamics(self):
        return [(self.temperature[i], self.rate[i]) for i in range(10)]

network = Network("Limit")
for i in range(int(sys.argv[1])):
    Cells(f"Cells {i}", network, temperature=[300.0] * 10)

start = time.time()
Transient(network).solve(dt=0.01, t_final=20.0, verbose=True)
print("TOOK", round(time.time() - start, 2))
```

| Groups | States | Step loop | Time for 2000 steps |
|---|---|---|---|
| 25 | 500 | Compiled | 2 to 3 s |
| 26 | 520 | In Python | 8 to 10 s |

### What to change

- [ ] In `accept_step`, move the histories of all the States with one loop that runs in the compiled code, over arrays of where their values are, instead of writing it out once per State. The size of a model then does not matter, and large models also compile faster.
- [ ] Do the same for the other loops that grow with the model, such as the ones over `nodes` (rates), `tracked` values, and the States of components that depend on each other in a loop. Otherwise one of them becomes the next limit.
- [ ] Leave `MAX_UNROLL` as it is for loops inside a component.

Raising `MAX_UNROLL` is a quick way around it, but compiling then takes longer as the model grows, and a larger model reaches the new limit.

### How to know it is done

- [ ] The example above stays compiled with 26, 100 and 300 groups, with nothing under "Evaluated in Python".
- [ ] It gives the same numbers as the solve in Python.
- [ ] It still works with a `Sequence(event=True)`, with `.derivative`, with tracked values, and with `accuracy=`.


## 2. `.previous` Before a Run Starts (optional)

### The problem

`State.previous` and `StateArray.previous` raise an error until the first step, even when the State already has a value:

```python
from fullflow import Component, Network, State, Transient

class Follow(Component):
    def __init__(self, name: str, network: Network, value: State, last: State = None):
        self.setup()

    def evaluate_states(self):
        self.last.value = self.value.previous

network = Network("Previous")
Follow("Follow", network, value=State(5.0))
Transient(network).solve(dt=0.1, t_final=1.0)
```

```text
ValueError: State Follow:value has no previous. Transient history has not been initialized.
```

A component that uses `.previous` therefore needs a separate path for the start of a run. FullDOF's `Body` does this by assuming that a run starts at time zero.

### What to change

- [ ] In `src/fullflow/System/State.py`, return the State's own value when there is no history yet. Keep the error when it has no value either.
- [ ] `StateArray.previous` then follows, because it asks each of its States.
- [ ] Check that the pass that finds the order of the components, and the compiled code, do the same.

### How to know it is done

- [ ] The example above runs, and `last` is 5.0.

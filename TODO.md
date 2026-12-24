# FullFlow Changes for FullDOF

Done on `performance`: any number of States in the fast step loop, and `.previous` before a run starts.


## Remove the Built-In `Actuator`

`Actuator` reads its own `position` and also sets it, so a larger model that has one leaves the fast step loop. An actuator is a few lines, so each model can define the one it needs instead.

### Remove

- [ ] `src/fullflow/System/Components/Actuators.py`
- [ ] `from .Actuators import *` in `src/fullflow/System/Components/__init__.py`, line 13
- [ ] `Actuators.py` in the file list of `src/fullflow/System/SYSTEM.md`, line 339

### Update the examples

Put this component in both. It gave exactly the same positions as `Actuator` in a test with travel limits, a speed limit and a switching command.

```python
class Actuator(Component):
    """Follows a command at a limited speed, within its travel."""

    def __init__(
        self,
        name: str,
        network: Network,
        command: State,
        position: State,
        minimum: State,
        maximum: State,
        rate_limit: State,
    ):
        self.setup()

    def evaluate_states(self):
        previous = self.position.previous
        step = self.rate_limit.value * (self.network.time.value - self.network.time.previous)
        command = max(self.minimum.value, min(self.maximum.value, self.command.value))
        self.position.value = max(previous - step, min(previous + step, command))
```

- [ ] `examples/transient/29thrust_vectoring_lqr.py`, line 117
- [ ] `examples/transient/27pid_throttle.py`, lines 610 and 620. Here `fuel_cd_position` and `ox_cd_position` start as an empty `State()`, which the built-in filled with the first command. This one needs a starting value, so set each to its first command before the steady-state solve.
- [ ] Check that both give the same results as before.

### Update the README

- [ ] The row for `Actuator` in the component table, line 2616
- [ ] "Sequences, controllers, and actuators", from line 2989: replace the built-in in the valve example, line 3007, with the component above.

### Changelog

- [ ] Say that `Actuator` is removed, and show the component above. It is in 5.0.1, so a model that uses it stops working until it defines its own. That may be a reason to call the release something other than 5.0.2.

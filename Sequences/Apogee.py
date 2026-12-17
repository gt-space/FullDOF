import fullplot as fplt
from fullflow import (
    Sensor,
    Sequence,
    State,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    ALTITUDE_RATE,
)


APOGEE_STATE = State(0.0)


def DetectApogee(t, altitude_rate, state):
    if altitude_rate is None:
        return state

    if state == 0.0 and altitude_rate > 0.1:
        return 1.0

    if state == 1.0 and altitude_rate <= 0.0:
        return 2.0

    return state


if CONFIG.APOGEE:
    ApogeeSequence = Sequence(
        "Apogee Sequence",
        Vehicle,
        target=APOGEE_STATE,
        function=DetectApogee,
        inputs=[ALTITUDE_RATE, APOGEE_STATE],
        event=True,
    )


    ApogeeLine = fplt.Trace(
        x=[0.0, CONFIG.T_FINAL],
        y=[1.5, 1.5],
        name="Apogee",
        role="redline",
    )

    ApogeeSensor = Sensor(
        "Apogee Sensor", Vehicle,
        reading=APOGEE_STATE,
        conditions=ApogeeLine,
    )

    ApogeeSequence.abort(
        condition=(ApogeeSensor, "Apogee"),
        message="Apogee reached",
    )

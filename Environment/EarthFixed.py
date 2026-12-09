import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from . import WGS84


class EarthFixed(Component):
    """Earth-fixed and local-level views of an ECI position and velocity, with gravitation.

    The pad inputs are the geodetic latitude, longitude [rad] and height [m]
    of the launch pad, which fixes the origin and axes of `position_pad_enu`.
    """

    def __init__(
        self,
        name: str,
        network: Network,
        position_inertial: StateArray,
        velocity_inertial: StateArray,
        time: State,
        pad_latitude: State,
        pad_longitude: State,
        pad_height: State,
        rotation_ecef_to_inertial: State = None,
        position_ecef: StateArray = None,
        latitude: State = None,
        longitude: State = None,
        height: State = None,
        rotation_enu_to_inertial: State = None,
        position_pad_enu: StateArray = None,
        velocity_ground_inertial: StateArray = None,
        velocity_ground_enu: StateArray = None,
        gravity_inertial: StateArray = None,
    ):
        self.setup()

        pad = (
            float(self.pad_latitude.value),
            float(self.pad_longitude.value),
            float(self.pad_height.value),
        )
        self._pad_ecef = WGS84.geodetic_to_ecef(*pad)
        self._ecef_to_pad_enu = WGS84.rotation_enu_to_ecef(*pad[:2]).T

    def evaluate_states(self):

        r = np.asarray(self.position_inertial.value, dtype=float)
        v = np.asarray(self.velocity_inertial.value, dtype=float)

        ecef_to_inertial = WGS84.rotation_ecef_to_eci(self.time.value)
        r_ecef = ecef_to_inertial.T @ r

        latitude, longitude, height = WGS84.ecef_to_geodetic(r_ecef)
        enu_to_ecef = WGS84.rotation_enu_to_ecef(latitude, longitude)

        # Velocity relative to the rotating Earth, in ECI components.
        v_ground = v - np.cross(WGS84.ANGULAR_VELOCITY, r)

        self.rotation_ecef_to_inertial.value = ecef_to_inertial
        self.position_ecef.value = r_ecef
        self.latitude.value = latitude
        self.longitude.value = longitude
        self.height.value = height
        self.rotation_enu_to_inertial.value = ecef_to_inertial @ enu_to_ecef
        self.position_pad_enu.value = self._ecef_to_pad_enu @ (r_ecef - self._pad_ecef)
        self.velocity_ground_inertial.value = v_ground
        self.velocity_ground_enu.value = enu_to_ecef.T @ (ecef_to_inertial.T @ v_ground)
        self.gravity_inertial.value = WGS84.gravitation(r)

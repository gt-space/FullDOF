import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Planet(Component):
    """A planet, and where the launch frame is on it.

    The origin of the launch frame:

    latitude                    geodetic [deg]
    longitude                   [deg]
    height                      above the ellipsoid [m]

    The planet. It is a sphere that does not turn, unless you give the last three:

    gravitational_parameter     [m^3/s^2]
    radius                      at the equator [m]
    flattening                  how much shorter it is to the poles, as a fraction
    J2                          how much its bulge changes the gravity
    rotation_rate               [rad/s]

    Worked out from those. The planet axes are fixed to it, with the origin at its center, x through
    zero latitude and longitude, and z through the north pole:

    site                        origin of the launch frame, in planet axes [m]
    launch_to_planet            matrix from launch axes, which are east, north and up, to planet axes
    angular_velocity            of the planet, in launch axes [rad/s]"""

    def __init__(
        self,
        name: str,
        network: Network,
        latitude: State,
        longitude: State,
        height: State,
        gravitational_parameter: State,
        radius: State,
        flattening: State = 0.0,
        J2: State = 0.0,
        rotation_rate: State = 0.0,
        site: StateArray[3] = None,
        launch_to_planet: StateArray[3, 3] = None,
        angular_velocity: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        latitude = np.deg2rad(self.latitude.value)
        longitude = np.deg2rad(self.longitude.value)
        height = self.height.value

        sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
        sin_lon, cos_lon = np.sin(longitude), np.cos(longitude)

        # Distance from the axis of the ellipsoid, along the local vertical
        eccentricity_squared = self.flattening.value * (2.0 - self.flattening.value)
        N = self.radius.value / np.sqrt(1.0 - eccentricity_squared * sin_lat**2)

        self.site.value = np.array([
            (N + height) * cos_lat * cos_lon,
            (N + height) * cos_lat * sin_lon,
            (N * (1.0 - eccentricity_squared) + height) * sin_lat,
        ])

        self.launch_to_planet.value = np.array([
            [-sin_lon, -sin_lat * cos_lon, cos_lat * cos_lon],
            [cos_lon, -sin_lat * sin_lon, cos_lat * sin_lon],
            [0.0, cos_lat, sin_lat],
        ])

        self.angular_velocity.value = self.rotation_rate.value * np.array([0.0, cos_lat, sin_lat])

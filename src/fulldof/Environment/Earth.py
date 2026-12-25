import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Ellipsoid import east_north_up, geodetic_to_earth


class Earth(Component):
    """The Earth, and where the launch frame is on it.

    The origin of the launch frame, which is usually the pad:

    latitude                    geodetic [deg]
    longitude                   [deg]
    height                      above the WGS84 ellipsoid

    The Earth itself. These are in meters and seconds, so give your own for any other units:

    radius                      at the equator
    flattening                  how much shorter it is to the poles, as a fraction
    gravitational_parameter
    J2                          how much its bulge changes the gravity
    rotation_rate               [rad/s]. Use 0 for an Earth that does not turn.

    Worked out from those. The Earth axes turn with it, with the origin at its center, x through
    zero latitude and longitude, and z through the north pole:

    site                        origin of the launch frame, in Earth axes
    launch_to_earth             matrix from launch axes, which are east, north and up, to Earth axes
    angular_velocity            of the Earth, in launch axes [rad/s]"""

    def __init__(
        self,
        name: str,
        network: Network,
        latitude: State,
        longitude: State,
        height: State = 0.0,
        radius: State = 6378137.0,
        flattening: State = 1.0 / 298.257223563,
        gravitational_parameter: State = 3.986004418e14,
        J2: State = 1.082629821313e-3,
        rotation_rate: State = 7.292115e-5,
        site: StateArray[3] = None,
        launch_to_earth: StateArray[3, 3] = None,
        angular_velocity: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        latitude = np.deg2rad(self.latitude.value)
        longitude = np.deg2rad(self.longitude.value)

        launch_to_earth = east_north_up(latitude, longitude)

        self.site.value = geodetic_to_earth(latitude, longitude, self.height.value, self.radius.value, self.flattening.value)
        self.launch_to_earth.value = launch_to_earth
        self.angular_velocity.value = self.rotation_rate.value * launch_to_earth[2]

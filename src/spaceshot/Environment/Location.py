import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Ellipsoid import earth_to_geodetic, east_north_up


class Location(Component):
    """Where a point is on the Earth, such as for reading maps of the air and the ground.

    position            in the launch frame, such as body.center_of_gravity_position

    latitude            geodetic [deg]
    longitude           [deg]
    altitude            above the WGS84 ellipsoid
    local_to_launch     matrix from east, north and up at that point to launch axes. The two are the
                        same at the pad, and about 1 degree apart after 110 km."""

    def __init__(
        self,
        name: str,
        network: Network,
        earth: Component,
        position: StateArray[3],
        latitude: State = None,
        longitude: State = None,
        altitude: State = None,
        local_to_launch: StateArray[3, 3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        earth = self.earth
        launch_to_earth = earth.launch_to_earth.value

        position = earth.site.value + launch_to_earth @ self.position.value
        latitude, longitude, altitude = earth_to_geodetic(position, earth.radius.value, earth.flattening.value)

        self.latitude.value = np.rad2deg(latitude)
        self.longitude.value = np.rad2deg(longitude)
        self.altitude.value = altitude
        self.local_to_launch.value = launch_to_earth.T @ east_north_up(latitude, longitude)

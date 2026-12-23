from fullflow import Network


class Vehicle(Network):
    def __init__(self, name: str):
        super().__init__(name)
import random
from typing import Optional, Tuple

Coord = Tuple[int, int]


class TrafficGenerator:
    def __init__(self, network, injection_rate: float = 0.2) -> None:
        self.network = network
        self.injection_rate = injection_rate

    def should_inject(self) -> bool:
        return random.random() < self.injection_rate

    def _node_ready(self, coord: Coord) -> bool:
        return self.network.get_router(coord).injection_is_empty()

    def generate_for_node(self, coord: Coord) -> Optional[Tuple[Coord, Coord]]:
        raise NotImplementedError


class UniformRandomTraffic(TrafficGenerator):
    def generate_for_node(self, coord: Coord) -> Optional[Tuple[Coord, Coord]]:
        if not self._node_ready(coord):
            return None          
        if not self.should_inject():
            return None

        routers = list(self.network.routers.keys())
        dst = random.choice(routers)
        while dst == coord:
            dst = random.choice(routers)

        return coord, dst

    def generate(self) -> Optional[Tuple[Coord, Coord]]:
        routers = list(self.network.routers.keys())
        random.shuffle(routers)
        for src in routers:
            result = self.generate_for_node(src)
            if result is not None:
                return result
        return None


class HotspotTraffic(TrafficGenerator):
    def __init__(
        self,
        network,
        hotspot: Coord,
        injection_rate: float = 0.2,
        hotspot_prob: float = 0.7,
    ) -> None:
        super().__init__(network, injection_rate)
        self.hotspot = hotspot
        self.hotspot_prob = hotspot_prob

    def generate_for_node(self, coord: Coord) -> Optional[Tuple[Coord, Coord]]:
        if not self._node_ready(coord):
            return None
        if not self.should_inject():
            return None

        if random.random() < self.hotspot_prob:
            dst = self.hotspot
        else:
            routers = list(self.network.routers.keys())
            dst = random.choice(routers)

        if dst == coord:
            return None

        return coord, dst

    def generate(self) -> Optional[Tuple[Coord, Coord]]:
        routers = list(self.network.routers.keys())
        random.shuffle(routers)
        for src in routers:
            result = self.generate_for_node(src)
            if result is not None:
                return result
        return None
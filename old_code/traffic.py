import random
from typing import Tuple

Coord = Tuple[int, int]


class TrafficGenerator:
    def __init__(self, network, injection_rate=0.2):
        self.network = network
        self.injection_rate = injection_rate

    def should_inject(self):
        return random.random() < self.injection_rate
    
class UniformRandomTraffic(TrafficGenerator):
    def generate(self):
        if not self.should_inject():
            return None

        routers = list(self.network.routers.keys())

        src = random.choice(routers)
        dst = random.choice(routers)

        while dst == src:
            dst = random.choice(routers)

        return src, dst

class HotspotTraffic(TrafficGenerator):
    def __init__(self, network, hotspot, injection_rate=0.2, hotspot_prob=0.7):
        super().__init__(network, injection_rate)
        self.hotspot = hotspot
        self.hotspot_prob = hotspot_prob

    def generate(self):
        if not self.should_inject():
            return None

        routers = list(self.network.routers.keys())
        src = random.choice(routers)

        if random.random() < self.hotspot_prob:
            dst = self.hotspot
        else:
            dst = random.choice(routers)

        if src == dst:
            return None

        return src, dst
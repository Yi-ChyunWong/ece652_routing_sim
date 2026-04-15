from typing import List, Tuple
from network import Network
from packet import Flit

Coord = Tuple[int, int]


class Simulator:
    VALID_MODES = {"SAF", "VCT", "WH"}

    def __init__(self, network: Network, mode: str):
        mode = mode.upper()
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode must be one of {self.VALID_MODES}")

        self.network = network
        self.mode = mode
        self.time = 0

        self.next_packet_id = 0

        self.packet_creation_time = {}
        self.packet_size = {}
        self.packet_delivered = set()
        self.delivery_times = []

        self.buffer_occupancy_log = []

        self.link_usage = {}
        
        self.wh_link_reservations = {}

    def create_packet(self, src, dst, size=4):
        router = self.network.get_router(src)

        if not router.has_space_for(size):
            raise RuntimeError("Buffer full")

        flits = []
        for i in range(size):
            flits.append(Flit(
                packet_id=self.next_packet_id,
                flit_id=i,
                src=src,
                dst=dst,
                is_head=(i == 0),
                is_tail=(i == size - 1)
            ))

        self.packet_creation_time[self.next_packet_id] = self.time
        self.packet_size[self.next_packet_id] = size

        self.next_packet_id += 1

        for flit in flits:
            router.input_buffer.append(flit)

    def full_packet_in_router(self, router, packet_id):
        return sum(
            1 for f in router.input_buffer if f.packet_id == packet_id
        ) == self.packet_size[packet_id]

    def is_packet_blocked(self, packet_id):
        return False

    def step(self):
        moves = []
        for router in self.network.routers.values():
            packet_ids = set(f.packet_id for f in router.input_buffer)

            for pid in packet_ids:
                if self.full_packet_in_router(router, pid):
                    router.completed_packets.add(pid)

        for coord, router in self.network.routers.items():
            if not router.input_buffer:
                continue

            flit = router.input_buffer[0]

            current = router.coord
            next_hop = self.network.get_next_hop(current, flit.dst)

            if next_hop is None:
                if router.input_buffer and router.input_buffer[0] == flit:
                    router.input_buffer.popleft()

                if flit.is_tail:
                    pid = flit.packet_id
                    if pid not in self.packet_delivered:
                        self.packet_delivered.add(pid)
                        latency = self.time - self.packet_creation_time[pid]
                        self.delivery_times.append(latency)
                continue

            next_router = self.network.get_router(next_hop)

            if self.mode == "SAF":
                packet_id = flit.packet_id

                if router.coord != flit.src:
                    if packet_id not in router.completed_packets:
                        continue

                if next_router.has_buffer_space():
                    moves.append((router, next_router, flit))

            elif self.mode == "VCT":
                packet_id = flit.packet_id

                remaining_flits = sum(
                    1 for f in router.input_buffer if f.packet_id == packet_id
                )

                if next_router.has_space_for(remaining_flits):
                    moves.append((router, next_router, flit))

            elif self.mode == "WH":
                edge = (current, next_hop)
                owner = self.wh_link_reservations.get(edge)

                if flit.is_head:
                    if owner is None and next_router.has_buffer_space():
                        moves.append((router, next_router, flit))
                else:
                    if owner == flit.packet_id and next_router.has_buffer_space():
                        moves.append((router, next_router, flit))

        for cur_router, next_router, flit in moves:
            if flit in cur_router.input_buffer and next_router.has_buffer_space():
                link = (cur_router.coord, next_router.coord)

                if self.mode == "WH":
                    owner = self.wh_link_reservations.get(link)

                    if flit.is_head:
                        if owner is not None:
                            continue
                    else:
                        if owner != flit.packet_id:
                            continue

                self.link_usage[link] = self.link_usage.get(link, 0) + 1

                cur_router.input_buffer.popleft()
                next_router.input_buffer.append(flit)

                if self.mode == "WH":
                    if flit.is_head:
                        self.wh_link_reservations[link] = flit.packet_id
                    elif flit.is_tail:
                        self.wh_link_reservations.pop(link, None)


        total = 0
        for router in self.network.routers.values():
            total += len(router.input_buffer)

        avg_buffer = total / len(self.network.routers)
        self.buffer_occupancy_log.append(avg_buffer)

        self.time += 1

    def run(self, max_cycles=50):
        for _ in range(max_cycles):
            self.step()

    def average_latency(self):
        if not self.delivery_times:
            return 0
        return sum(self.delivery_times) / len(self.delivery_times)
    
    def throughput(self):
        window = getattr(self, "injection_window", self.time)
        if window == 0:
            return 0
        return len(self.packet_delivered) / window

from typing import Dict, List, Tuple
from collections import defaultdict

from network import Network
from packet import Flit

Coord = Tuple[int, int]
LinkKey = Tuple[Coord, Coord]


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

        self.packet_creation_time: Dict[int, int] = {}
        self.packet_size: Dict[int, int] = {}
        self.packet_delivered = set()
        self.delivery_times: List[int] = []

        self.router_buffer_history: Dict[Coord, List[int]] = {
            coord: [] for coord in self.network.routers
        }
        self.router_max_occupancy: Dict[Coord, int] = {
            coord: 0 for coord in self.network.routers
        }
        self.link_usage: Dict[LinkKey, int] = defaultdict(int)
        self.wh_link_reservations: Dict[LinkKey, int] = {}

    def create_packet(self, src: Coord, dst: Coord, size: int = 4) -> None:
        if src == dst:
            pid = self.next_packet_id
            self.packet_creation_time[pid] = self.time
            self.packet_size[pid] = size
            self.packet_delivered.add(pid)
            self.delivery_times.append(0)
            self.next_packet_id += 1
            return

        router = self.network.get_router(src)

        flits = []
        for i in range(size):
            flits.append(
                Flit(
                    packet_id=self.next_packet_id,
                    flit_id=i,
                    src=src,
                    dst=dst,
                    is_head=(i == 0),
                    is_tail=(i == size - 1),
                )
            )

        self.packet_creation_time[self.next_packet_id] = self.time
        self.packet_size[self.next_packet_id] = size

        needed = len(flits)
        if not router.has_space_for(needed):
            raise RuntimeError(f"Source router {src} buffer full for packet injection")

        for flit in flits:
            router.input_buffer.append(flit)

        self.next_packet_id += 1

    def full_packet_in_router(self, router, packet_id: int) -> bool:
        return (
            sum(1 for f in router.input_buffer if f.packet_id == packet_id)
            == self.packet_size[packet_id]
        )

    def _record_router_stats(self) -> None:
        for coord, router in self.network.routers.items():
            occ = len(router.input_buffer)
            self.router_buffer_history[coord].append(occ)
            if occ > self.router_max_occupancy[coord]:
                self.router_max_occupancy[coord] = occ

    def _wh_link_owner(self, edge: LinkKey):
        return self.wh_link_reservations.get(edge)

    def step(self) -> None:
        moves = []

        self._record_router_stats()

        for router in self.network.routers.values():
            packet_ids_here = set(f.packet_id for f in router.input_buffer)
            for pid in packet_ids_here:
                if self.full_packet_in_router(router, pid):
                    router.completed_packets.add(pid)

        for coord, router in self.network.routers.items():
            if not router.input_buffer:
                continue

            flit = router.input_buffer[0]
            current = router.coord
            next_hop = self.network.get_next_hop(current, flit.dst)

            if next_hop is None:
                moves.append((router, None, flit, "DELIVER"))
                continue

            next_router = self.network.get_router(next_hop)
            edge = (current, next_hop)

            if self.mode == "SAF":
                packet_id = flit.packet_id

                if current != flit.src and packet_id not in router.completed_packets:
                    continue

                if next_router.has_buffer_space():
                    moves.append((router, next_router, flit, "SAF"))

            elif self.mode == "VCT":
                packet_id = flit.packet_id

                remaining_flits = sum(
                    1 for f in router.input_buffer if f.packet_id == packet_id
                )

                if next_router.has_space_for(remaining_flits):
                    moves.append((router, next_router, flit, "VCT"))

            elif self.mode == "WH":
                owner = self._wh_link_owner(edge)

                if flit.is_head:
                    if owner is None and next_router.has_buffer_space():
                        moves.append((router, next_router, flit, "WH_HEAD"))

                else:
                    if owner == flit.packet_id and next_router.has_buffer_space():
                        moves.append((router, next_router, flit, "WH_BODY"))

        for cur_router, next_router, flit, move_type in moves:
            if not cur_router.input_buffer:
                continue
            if cur_router.input_buffer[0] != flit:
                continue

            if move_type == "DELIVER":
                cur_router.input_buffer.popleft()

                if flit.is_tail:
                    pid = flit.packet_id
                    if pid not in self.packet_delivered:
                        self.packet_delivered.add(pid)
                        latency = self.time - self.packet_creation_time[pid]
                        self.delivery_times.append(latency)
                continue

            if next_router is None:
                continue
            if not next_router.has_buffer_space():
                continue

            edge = (cur_router.coord, next_router.coord)

            if move_type == "WH_HEAD":
                if edge in self.wh_link_reservations:
                    continue

            if move_type == "WH_BODY":
                if self.wh_link_reservations.get(edge) != flit.packet_id:
                    continue

            cur_router.input_buffer.popleft()
            next_router.input_buffer.append(flit)
            self.link_usage[edge] += 1

            if move_type == "WH_HEAD":
                self.wh_link_reservations[edge] = flit.packet_id

            elif move_type == "WH_BODY":
                if flit.is_tail:
                    self.wh_link_reservations.pop(edge, None)

        self.time += 1

    def run(self, max_cycles: int = 50, stop_when_done: bool = False) -> None:
        target_packets = len(self.packet_creation_time)

        for _ in range(max_cycles):
            if stop_when_done and self.packets_delivered() >= target_packets:
                break
            self.step()

    def average_latency(self) -> float:
        if not self.delivery_times:
            return 0.0
        return sum(self.delivery_times) / len(self.delivery_times)

    def throughput(self) -> float:
        if self.time == 0:
            return 0.0
        return len(self.packet_delivered) / self.time

    def packets_delivered(self) -> int:
        return len(self.packet_delivered)

    def average_buffer_occupancy(self) -> Dict[Coord, float]:
        result = {}
        for coord, hist in self.router_buffer_history.items():
            result[coord] = sum(hist) / len(hist) if hist else 0.0
        return result

    def hottest_router(self):
        avg_occ = self.average_buffer_occupancy()
        return max(avg_occ, key=avg_occ.get)

    def hottest_link(self):
        if not self.link_usage:
            return None
        return max(self.link_usage, key=self.link_usage.get)

    def print_status(self) -> None:
        print(f"Time: {self.time}")
        for coord in sorted(self.network.routers):
            router = self.network.get_router(coord)
            contents = [(f.packet_id, f.flit_id) for f in router.input_buffer]
            print(f"Router {coord}: {contents}")

    def print_metrics(self) -> None:
        print(f"Mode: {self.mode}")
        print(f"Time: {self.time}")
        print(f"Packets delivered: {self.packets_delivered()}")
        print(f"Average latency: {self.average_latency():.3f}")
        print(f"Throughput: {self.throughput():.3f}")

        hot_router = self.hottest_router()
        hot_link = self.hottest_link()

        print(f"Hottest router: {hot_router}")
        if hot_link is not None:
            print(f"Hottest link: {hot_link} used {self.link_usage[hot_link]} times")
        else:
            print("Hottest link: None")

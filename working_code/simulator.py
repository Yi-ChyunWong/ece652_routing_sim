from collections import deque
from typing import Dict, List, Optional, Set, Tuple
from network import Network
from packet import Flit

Coord = Tuple[int, int]


class Simulator:
    VALID_MODES = {"SAF", "VCT", "WH"}

    def __init__(self, network: Network, mode: str) -> None:
        mode = mode.upper()
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode must be one of {self.VALID_MODES}")

        self.network = network
        self.mode = mode
        self.time = 0
        self.next_packet_id = 0

        self.packet_creation_time: Dict[int, int] = {}
        self.packet_size: Dict[int, int] = {}
        self.packet_delivered: Set[int] = set()
        self.delivery_times: List[int] = []
        self.buffer_occupancy_log: List[float] = []
        self.link_usage: Dict[Tuple[Coord, Coord], int] = {}

        self.wh_link_reservations: Dict[Tuple[Coord, Coord], int] = {}

        self.packet_head_location: Dict[int, Optional[Coord]] = {}

    def create_packet(self, src: Coord, dst: Coord, size: int = 4) -> bool:
        router = self.network.get_router(src)

        if not router.can_inject_packet():
            return False 

        flits = []
        for i in range(size):
            flits.append(Flit(
                packet_id=self.next_packet_id,
                flit_id=i,
                src=src,
                dst=dst,
                is_head=(i == 0),
                is_tail=(i == size - 1),
            ))

        self.packet_creation_time[self.next_packet_id] = self.time
        self.packet_size[self.next_packet_id] = size
        self.packet_head_location[self.next_packet_id] = src

        router.injection_capacity = size
        for flit in flits:
            router.injection_buffer.append(flit)

        self.next_packet_id += 1
        return True

    def _flits_of_packet_in_router(self, router, packet_id: int) -> int:
        count = sum(1 for f in router.injection_buffer if f.packet_id == packet_id)
        count += sum(1 for f in router.transit_buffer  if f.packet_id == packet_id)
        return count

    def _full_packet_in_router(self, router, packet_id: int) -> bool:
        return (
            self._flits_of_packet_in_router(router, packet_id)
            == self.packet_size[packet_id]
        )

    def _apply_move(self, src_router, dst_router, flit, from_injection: bool,
                    applied_sources: set, heads_moved_this_cycle: set) -> bool:
        src_id = id(src_router)
        if src_id in applied_sources:
            return False

        if from_injection:
            if not src_router.injection_buffer or src_router.injection_buffer[0] != flit:
                return False
        else:
            if not src_router.transit_buffer or src_router.transit_buffer[0] != flit:
                return False

        if dst_router is None:
            if from_injection:
                src_router.injection_buffer.popleft()
            else:
                src_router.transit_buffer.popleft()
            applied_sources.add(src_id)
            if flit.is_head:
                self.packet_head_location[flit.packet_id] = None
                heads_moved_this_cycle.add(flit.packet_id)
            if flit.is_tail:
                pid = flit.packet_id
                if pid not in self.packet_delivered:
                    self.packet_delivered.add(pid)
                    latency = self.time - self.packet_creation_time[pid]
                    self.delivery_times.append(latency)
            return True

        if self.mode == "WH" and not from_injection:
            link = (src_router.coord, dst_router.coord)
            owner = self.wh_link_reservations.get(link)
            if flit.is_head:
                if owner is not None:
                    return False
            else:
                if owner != flit.packet_id:
                    return False

        if not dst_router.transit_has_space():
            return False

        if from_injection:
            src_router.injection_buffer.popleft()
        else:
            src_router.transit_buffer.popleft()

        dst_router.transit_buffer.append(flit)
        applied_sources.add(src_id)

        link = (src_router.coord, dst_router.coord)
        self.link_usage[link] = self.link_usage.get(link, 0) + 1

        if flit.is_head:
            self.packet_head_location[flit.packet_id] = dst_router.coord
            if self.mode == "WH":
                self.wh_link_reservations[link] = flit.packet_id
            heads_moved_this_cycle.add(flit.packet_id)
        elif flit.is_tail and self.mode == "WH":
            self.wh_link_reservations.pop(link, None)

        return True

    def step(self) -> None:
        heads_moved_this_cycle: Set[int] = set()
        applied_sources: Set[int] = set()
        used_links_this_cycle: Set[tuple] = set()

        if self.mode == "WH":
            head_moves = []

            for coord, router in self.network.routers.items():
                if router.injection_buffer:
                    flit = router.injection_buffer[0]
                    if flit.is_head:
                        next_hop = self.network.get_next_hop(router.coord, flit.dst)
                        if next_hop is None:
                            head_moves.append((router, None, flit, True))
                        else:
                            next_router = self.network.get_router(next_hop)
                            if next_router.transit_has_space():
                                head_moves.append((router, next_router, flit, True))

                if router.transit_buffer:
                    flit = router.transit_buffer[0]
                    if flit.is_head:
                        next_hop = self.network.get_next_hop(router.coord, flit.dst)
                        if next_hop is None:
                            head_moves.append((router, None, flit, False))
                        else:
                            next_router = self.network.get_router(next_hop)
                            link = (router.coord, next_hop)
                            if (self.wh_link_reservations.get(link) is None
                                    and next_router.transit_has_space()):
                                head_moves.append((router, next_router, flit, False))

            for args in head_moves:
                src_router, dst_router, flit, from_inj = args
                if dst_router is not None:
                    link = (src_router.coord, dst_router.coord)
                    if link in used_links_this_cycle:
                        continue
                if self._apply_move(*args, applied_sources, heads_moved_this_cycle):
                    if dst_router is not None:
                        used_links_this_cycle.add((src_router.coord, dst_router.coord))

            applied_sources = set()
            body_moves = []

            for coord, router in self.network.routers.items():
                if router.injection_buffer:
                    flit = router.injection_buffer[0]
                    if not flit.is_head:
                        packet_id = flit.packet_id
                        head_delivered = self.packet_head_location.get(packet_id) is None
                        head_moving    = packet_id in heads_moved_this_cycle
                        if not head_moving and not head_delivered:
                            pass 
                        else:
                            next_hop = self.network.get_next_hop(router.coord, flit.dst)
                            link = (router.coord, next_hop)
                            if (self.wh_link_reservations.get(link) == packet_id
                                    and link not in used_links_this_cycle):
                                next_router = self.network.get_router(next_hop)
                                if next_router.transit_has_space():
                                    body_moves.append((router, next_router, flit, True))

                if router.transit_buffer:
                    flit = router.transit_buffer[0]
                    if not flit.is_head:
                        packet_id = flit.packet_id
                        next_hop = self.network.get_next_hop(router.coord, flit.dst)
                        if next_hop is None:
                            body_moves.append((router, None, flit, False))
                        else:
                            head_delivered = self.packet_head_location.get(packet_id) is None
                            head_moving    = packet_id in heads_moved_this_cycle
                            if not head_moving and not head_delivered:
                                pass  
                            else:
                                link = (router.coord, next_hop)
                                owner = self.wh_link_reservations.get(link)
                                next_router = self.network.get_router(next_hop)
                                if (owner == packet_id
                                        and link not in used_links_this_cycle
                                        and next_router.transit_has_space()):
                                    body_moves.append((router, next_router, flit, False))

            for args in body_moves:
                src_router, dst_router, flit, from_inj = args
                if dst_router is not None:
                    link = (src_router.coord, dst_router.coord)
                    if link in used_links_this_cycle:
                        continue
                if self._apply_move(*args, applied_sources, heads_moved_this_cycle):
                    if dst_router is not None:
                        used_links_this_cycle.add((src_router.coord, dst_router.coord))

        else:
            moves = []
            for coord, router in self.network.routers.items():
                if not router.injection_buffer:
                    continue
                flit = router.injection_buffer[0]
                next_hop = self.network.get_next_hop(router.coord, flit.dst)
                if next_hop is None:
                    moves.append((router, None, flit, True))
                    continue
                next_router = self.network.get_router(next_hop)
                if next_router.transit_has_space():
                    moves.append((router, next_router, flit, True))

            for coord, router in self.network.routers.items():
                if not router.transit_buffer:
                    continue
                flit = router.transit_buffer[0]
                packet_id = flit.packet_id
                current = router.coord
                next_hop = self.network.get_next_hop(current, flit.dst)

                if next_hop is None:
                    moves.append((router, None, flit, False))
                    continue

                next_router = self.network.get_router(next_hop)

                if self.mode == "SAF":
                    head_loc = self.packet_head_location.get(packet_id)
                    if flit.is_head:
                        flits_here = sum(
                            1 for f in router.transit_buffer if f.packet_id == packet_id
                        )
                        if flits_here < self.packet_size[packet_id]:
                            continue
                    else:
                        if head_loc is not None and head_loc != next_hop:
                            continue
                    if next_router.transit_has_space():
                        moves.append((router, next_router, flit, False))

                elif self.mode == "VCT":
                    if flit.is_head:
                        if next_router.transit_has_space():
                            moves.append((router, next_router, flit, False))
                    else:
                        head_loc = self.packet_head_location.get(packet_id)
                        if next_router.transit_has_space():
                            moves.append((router, next_router, flit, False))

            for args in moves:
                self._apply_move(*args, applied_sources, heads_moved_this_cycle)

        total = 0
        for router in self.network.routers.values():
            total += len(router.injection_buffer) + len(router.transit_buffer)
        self.buffer_occupancy_log.append(total / len(self.network.routers))

        self.time += 1

    def run(self, max_cycles: int = 50) -> None:
        for _ in range(max_cycles):
            self.step()

    def average_latency(self) -> float:
        if not self.delivery_times:
            return 0.0
        return sum(self.delivery_times) / len(self.delivery_times)

    def throughput(self) -> float:
        window = getattr(self, "injection_window", self.time)
        if window == 0:
            return 0.0
        return len(self.packet_delivered) / window
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from collections import deque

from network import Network

Coord = Tuple[int, int]


@dataclass
class Packet:
    packet_id: int
    src: Coord
    dst: Coord
    size: int
    creation_time: int
    current_position: Coord
    delivered: bool = False
    delivery_time: Optional[int] = None
    hold_counter: int = 0


class Simulator:
    VALID_MODES = {"SAF", "VCT"}

    def __init__(self, network: Network, mode: str) -> None:
        mode = mode.upper()
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode must be one of {self.VALID_MODES}")

        self.network = network
        self.mode = mode
        self.time = 0
        self.packets: List[Packet] = []
        self.next_packet_id = 0
        self.delivered_packets: List[Packet] = []

    def create_packet(self, src: Coord, dst: Coord, size: int = 1) -> Packet:
        packet = Packet(
            packet_id=self.next_packet_id,
            src=src,
            dst=dst,
            size=size,
            creation_time=self.time,
            current_position=src,
        )
        self.next_packet_id += 1
        self.packets.append(packet)

        src_router = self.network.get_router(src)
        if not src_router.has_buffer_space():
            raise RuntimeError(f"Source router {src} buffer is full")
        src_router.input_buffer.append(packet)

        return packet

    def step(self) -> None:
        moves = []

        for coord, router in self.network.routers.items():
            if not router.input_buffer:
                continue

            packet = router.input_buffer[0]
            
            if self.mode == "SAF":
                if packet.hold_counter == 0:
                    packet.hold_counter = packet.size

                packet.hold_counter -= 1

                if packet.hold_counter > 0:
                    continue
            
            print(f"Time {self.time}: Packet {packet.packet_id} at {packet.current_position}")

            if packet.delivered:
                continue

            if packet.current_position == packet.dst:
                router.input_buffer.popleft()
                packet.delivered = True
                packet.delivery_time = self.time
                self.delivered_packets.append(packet)
                continue

            next_hop = self.network.get_next_hop(packet.current_position, packet.dst)
            next_router = self.network.get_router(next_hop)

            if self.mode == "SAF":
                if next_router.has_buffer_space():
                    moves.append((router, next_router, packet))

            elif self.mode == "VCT":
                if next_router.has_buffer_space():
                    moves.append((router, next_router, packet))

        for cur_router, next_router, packet in moves:
            if not cur_router.input_buffer:
                continue
            if cur_router.input_buffer[0] != packet:
                continue
            if not next_router.has_buffer_space():
                continue

            cur_router.input_buffer.popleft()
            next_router.input_buffer.append(packet)
            packet.current_position = next_router.coord
            
            packet.hold_counter = 0  
        self.time += 1

    def run(self, max_cycles: int = 50) -> None:
        for _ in range(max_cycles):
            if all(p.delivered for p in self.packets):
                break
            self.step()

    def average_latency(self) -> float:
        if not self.delivered_packets:
            return 0.0
        total = sum(p.delivery_time - p.creation_time for p in self.delivered_packets if p.delivery_time is not None)
        return total / len(self.delivered_packets)

    def print_status(self) -> None:
        print(f"Time: {self.time}")
        for coord in sorted(self.network.routers):
            router = self.network.get_router(coord)
            contents = [p.packet_id for p in router.input_buffer]
            print(f"Router {coord}: {contents}")

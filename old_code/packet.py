from dataclasses import dataclass
from typing import Tuple

Coord = Tuple[int, int]

@dataclass
class Flit:
    packet_id: int
    flit_id: int
    src: Coord
    dst: Coord
    is_head: bool = False
    is_tail: bool = False


def create_packet(self, src, dst, size=4):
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

    self.next_packet_id += 1

    router = self.network.get_router(src)

    for flit in flits:
        if not router.has_buffer_space():
            raise RuntimeError("Buffer full")
        router.input_buffer.append(flit)
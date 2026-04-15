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
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

Coord = Tuple[int, int]


@dataclass
class Link:
    src: Coord
    dst: Coord
    latency: int = 1
    bandwidth: int = 1


@dataclass
class Router:
    coord: Coord
    neighbors: Dict[str, Coord] = field(default_factory=dict)
    outgoing_links: Dict[str, Link] = field(default_factory=dict)

    injection_buffer: deque = field(default_factory=deque)
    injection_capacity: int = 0         

    transit_buffer: deque = field(default_factory=deque)
    transit_capacity: int = 8           

    completed_packets: Set[int] = field(default_factory=set)

    def add_neighbor(self, direction: str, neighbor_coord: Coord) -> None:
        self.neighbors[direction] = neighbor_coord
        self.outgoing_links[direction] = Link(src=self.coord, dst=neighbor_coord)

    def transit_has_space(self) -> bool:
        return len(self.transit_buffer) < self.transit_capacity

    def transit_has_space_for(self, n: int) -> bool:
        return len(self.transit_buffer) + n <= self.transit_capacity

    def injection_is_empty(self) -> bool:
        return len(self.injection_buffer) == 0

    def can_inject_packet(self) -> bool:
        return self.injection_is_empty()

    def peek_next_outgoing(self):
        if self.injection_buffer:
            return self.injection_buffer[0]
        if self.transit_buffer:
            return self.transit_buffer[0]
        return None

    def pop_next_outgoing(self):
        if self.injection_buffer:
            return self.injection_buffer.popleft()
        if self.transit_buffer:
            return self.transit_buffer.popleft()
        return None

    def __str__(self) -> str:
        return f"Router{self.coord}"


class Network:
    VALID_TOPOLOGIES = {"mesh", "torus"}

    def __init__(
        self,
        rows: int,
        cols: int,
        transit_capacity: int = 8,
        topology: str = "mesh",
    ) -> None:
        if rows <= 0 or cols <= 0:
            raise ValueError("rows and cols must both be positive integers")

        topology = topology.lower()
        if topology not in self.VALID_TOPOLOGIES:
            raise ValueError(f"topology must be one of {self.VALID_TOPOLOGIES}")

        self.rows = rows
        self.cols = cols
        self.topology = topology
        self.transit_capacity = transit_capacity

        self.routers: Dict[Coord, Router] = {}
        self.links: List[Link] = []

        self._build_routers()
        self._connect_topology()

    def _build_routers(self) -> None:
        for r in range(self.rows):
            for c in range(self.cols):
                coord = (r, c)
                self.routers[coord] = Router(
                    coord=coord,
                    transit_capacity=self.transit_capacity,
                )

    def _connect_topology(self) -> None:
        if self.topology == "mesh":
            self._connect_mesh()
        elif self.topology == "torus":
            self._connect_torus()

        self.links = []
        for router in self.routers.values():
            self.links.extend(router.outgoing_links.values())

    def _connect_mesh(self) -> None:
        for r in range(self.rows):
            for c in range(self.cols):
                coord = (r, c)
                router = self.routers[coord]
                if r - 1 >= 0:
                    router.add_neighbor("up", (r - 1, c))
                if r + 1 < self.rows:
                    router.add_neighbor("down", (r + 1, c))
                if c - 1 >= 0:
                    router.add_neighbor("left", (r, c - 1))
                if c + 1 < self.cols:
                    router.add_neighbor("right", (r, c + 1))

    def _connect_torus(self) -> None:
        for r in range(self.rows):
            for c in range(self.cols):
                coord = (r, c)
                router = self.routers[coord]
                router.add_neighbor("up",    ((r - 1) % self.rows, c))
                router.add_neighbor("down",  ((r + 1) % self.rows, c))
                router.add_neighbor("left",  (r, (c - 1) % self.cols))
                router.add_neighbor("right", (r, (c + 1) % self.cols))

    def is_valid_coord(self, coord: Coord) -> bool:
        r, c = coord
        return 0 <= r < self.rows and 0 <= c < self.cols

    def get_router(self, coord: Coord) -> Router:
        if not self.is_valid_coord(coord):
            raise ValueError(f"Invalid router coordinate: {coord}")
        return self.routers[coord]

    def get_neighbors(self, coord: Coord) -> Dict[str, Coord]:
        return dict(self.get_router(coord).neighbors)

    def num_routers(self) -> int:
        return len(self.routers)

    def num_links(self) -> int:
        return len(self.links)

    def get_next_hop(self, current: Coord, dst: Coord) -> Optional[Coord]:
        if not self.is_valid_coord(current):
            raise ValueError(f"Invalid current coordinate: {current}")
        if not self.is_valid_coord(dst):
            raise ValueError(f"Invalid destination coordinate: {dst}")
        if current == dst:
            return None
        if self.topology == "mesh":
            return self._mesh_xy_next_hop(current, dst)
        elif self.topology == "torus":
            return self._torus_xy_next_hop(current, dst)
        raise RuntimeError("Unsupported topology encountered")

    def compute_path(self, src: Coord, dst: Coord) -> List[Coord]:
        if not self.is_valid_coord(src):
            raise ValueError(f"Invalid source coordinate: {src}")
        if not self.is_valid_coord(dst):
            raise ValueError(f"Invalid destination coordinate: {dst}")

        path = [src]
        current = src
        while current != dst:
            nxt = self.get_next_hop(current, dst)
            if nxt is None:
                break
            if nxt == current:
                raise RuntimeError("Routing error: next hop equals current node")
            path.append(nxt)
            current = nxt
            if len(path) > (self.rows * self.cols * 4):
                raise RuntimeError("Routing appears to be looping unexpectedly")
        return path

    def _mesh_xy_next_hop(self, current: Coord, dst: Coord) -> Coord:
        cur_r, cur_c = current
        dst_r, dst_c = dst
        if cur_c < dst_c:
            return self.routers[current].neighbors["right"]
        if cur_c > dst_c:
            return self.routers[current].neighbors["left"]
        if cur_r < dst_r:
            return self.routers[current].neighbors["down"]
        if cur_r > dst_r:
            return self.routers[current].neighbors["up"]
        raise RuntimeError("Mesh routing failed unexpectedly")

    def _torus_xy_next_hop(self, current: Coord, dst: Coord) -> Coord:
        cur_r, cur_c = current
        dst_r, dst_c = dst
        if cur_c != dst_c:
            right_dist = (dst_c - cur_c) % self.cols
            left_dist  = (cur_c - dst_c) % self.cols
            if right_dist <= left_dist:
                return self.routers[current].neighbors["right"]
            else:
                return self.routers[current].neighbors["left"]
        if cur_r != dst_r:
            down_dist = (dst_r - cur_r) % self.rows
            up_dist   = (cur_r - dst_r) % self.rows
            if down_dist <= up_dist:
                return self.routers[current].neighbors["down"]
            else:
                return self.routers[current].neighbors["up"]
        raise RuntimeError("Torus routing failed unexpectedly")

    def describe_router(self, coord: Coord) -> str:
        router = self.get_router(coord)
        lines = [f"Router {coord} neighbors:"]
        for direction, neighbor in sorted(router.neighbors.items()):
            lines.append(f"  {direction:>5} -> {neighbor}")
        return "\n".join(lines)

    def describe_topology(self) -> str:
        lines = [
            f"Topology: {self.topology}",
            f"Dimensions: {self.rows} x {self.cols}",
            f"Routers: {self.num_routers()}",
            f"Directed links: {self.num_links()}",
            f"Transit buffer capacity: {self.transit_capacity}",
        ]
        return "\n".join(lines)

    def print_all_neighbors(self) -> None:
        for coord in sorted(self.routers.keys()):
            print(self.describe_router(coord))
            print("-" * 40)


if __name__ == "__main__":
    print("=== MESH DEMO ===")
    mesh = Network(rows=4, cols=4, transit_capacity=8, topology="mesh")
    print(mesh.describe_topology())
    print(mesh.describe_router((0, 0)))
    print("Path (0,0) -> (3,2):", mesh.compute_path((0, 0), (3, 2)))
    print()

    print("=== TORUS DEMO ===")
    torus = Network(rows=4, cols=4, transit_capacity=8, topology="torus")
    print(torus.describe_topology())
    print(torus.describe_router((0, 0)))
    print("Path (0,0) -> (0,3):", torus.compute_path((0, 0), (0, 3)))
    print("Path (0,0) -> (3,0):", torus.compute_path((0, 0), (3, 0)))
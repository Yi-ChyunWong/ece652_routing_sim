from yichyun.network import Network
from simulator import Simulator


def run_demo(mode: str, topology: str = "mesh"):
    print(f"\n=== {mode} DEMO ({topology}) ===")
    net = Network(3, 3, topology)
    sim = Simulator(net, mode)

    sim.create_packet((0, 0), (2, 2), size=3)
    sim.run(max_cycles=30, stop_when_done=True)

    sim.print_status()
    sim.print_metrics()


def test_same_source_destination():
    print("\n=== SAME SRC/DST TEST ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, "WH")

    sim.create_packet((1, 1), (1, 1), size=3)
    sim.run(max_cycles=5, stop_when_done=True)
    sim.print_metrics()


def test_torus_wrap_all_modes():
    print("\n=== TORUS WRAP TEST ALL MODES ===")
    for mode in ["SAF", "VCT", "WH"]:
        print(f"\n--- {mode} ---")
        net = Network(4, 4, "torus")
        sim = Simulator(net, mode)
        sim.create_packet((0, 0), (0, 3), size=3)
        sim.run(max_cycles=20, stop_when_done=True)
        sim.print_metrics()


def test_mode_comparison():
    print("\n=== MODE COMPARISON ===")
    for mode in ["SAF", "VCT", "WH"]:
        print(f"\n--- {mode} ---")
        net = Network(3, 3, "mesh")
        sim = Simulator(net, mode)

        sim.create_packet((0, 0), (2, 2), size=4)
        sim.run(max_cycles=40, stop_when_done=True)
        sim.print_metrics()


def test_multiple_packets():
    print("\n=== MULTIPLE PACKETS TEST ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, "WH")

    sim.create_packet((0, 0), (2, 2), size=3)
    sim.create_packet((2, 0), (0, 2), size=3)
    sim.create_packet((0, 2), (2, 0), size=3)

    sim.run(max_cycles=40, stop_when_done=True)
    sim.print_metrics()


def test_contention_same_destination():
    print("\n=== CONTENTION SAME DESTINATION ===")
    for mode in ["SAF", "VCT", "WH"]:
        print(f"\n--- {mode} ---")
        net = Network(3, 3, "mesh")
        sim = Simulator(net, mode)

        sim.create_packet((0, 0), (2, 2), size=2)
        sim.create_packet((0, 1), (2, 2), size=2)
        sim.create_packet((1, 0), (2, 2), size=2)

        sim.run(max_cycles=50, stop_when_done=True)
        sim.print_metrics()


def test_small_buffer_stress():
    print("\n=== SMALL BUFFER STRESS ===")
    for mode in ["SAF", "VCT", "WH"]:
        print(f"\n--- {mode} ---")
        net = Network(3, 3, "mesh")
        for router in net.routers.values():
            router.buffer_capacity = 3

        sim = Simulator(net, mode)

        sim.create_packet((0, 0), (2, 2), size=2)
        sim.create_packet((0, 1), (2, 2), size=2)
        sim.create_packet((1, 0), (2, 2), size=2)

        sim.run(max_cycles=60, stop_when_done=True)
        sim.print_metrics()

def test_long_packet_contention():
    print("\n=== LONG PACKET CONTENTION ===")
    for mode in ["SAF", "VCT", "WH"]:
        print(f"\n--- {mode} ---")
        net = Network(4, 4, "mesh")
        for router in net.routers.values():
            router.buffer_capacity = 5

        sim = Simulator(net, mode)

        sim.create_packet((0, 0), (3, 3), size=5)
        sim.create_packet((0, 1), (3, 3), size=5)
        sim.create_packet((1, 0), (3, 3), size=5)
        sim.create_packet((0, 2), (3, 3), size=5)

        sim.run(max_cycles=150, stop_when_done=True)
        sim.print_metrics()
        
if __name__ == "__main__":
    run_demo("SAF")
    run_demo("VCT")
    run_demo("WH")

    test_same_source_destination()
    test_torus_wrap_all_modes()
    test_mode_comparison()
    test_multiple_packets()
    test_contention_same_destination()
    test_small_buffer_stress()
    test_long_packet_contention()

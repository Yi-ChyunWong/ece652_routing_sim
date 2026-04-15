from network import Network
from simulator import Simulator

def run_demo(mode: str):
    print(f"\n=== {mode} DEMO ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, mode)

    sim.create_packet((0, 0), (2, 2), size=3)
    sim.run(max_cycles=20)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_same_source_destination():
    print("\n=== SAME SRC/DST TEST ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, "VCT")

    sim.create_packet((1, 1), (1, 1), size=3)
    sim.run(max_cycles=10)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_torus_vct_wrap():
    print("\n=== TORUS VCT WRAP TEST ===")
    net = Network(4, 4, "torus")
    sim = Simulator(net, "VCT")

    sim.create_packet((0, 0), (0, 3), size=2)
    sim.run(max_cycles=10)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_torus_saf_vs_vct():
    print("\n=== TORUS SAF VS VCT ===")

    for mode in ["SAF", "VCT"]:
        print(f"\n--- {mode} ---")
        net = Network(4, 4, "torus")
        sim = Simulator(net, mode)

        sim.create_packet((0, 0), (3, 0), size=3)
        sim.run(max_cycles=20)

        sim.print_status()
        print("Average latency:", sim.average_latency())
        
def test_multiple_packets():
    print("\n=== MULTIPLE PACKETS TEST ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, "VCT")

    sim.create_packet((0, 0), (2, 2), size=2)
    sim.create_packet((2, 0), (0, 2), size=2)
    sim.create_packet((0, 2), (2, 0), size=2)

    sim.run(max_cycles=20)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_contention_same_destination():
    print("\n=== CONTENTION TEST ===")
    net = Network(3, 3, "mesh")
    sim = Simulator(net, "VCT")

    sim.create_packet((0, 0), (2, 2), size=1)
    sim.create_packet((0, 1), (2, 2), size=1)
    sim.create_packet((1, 0), (2, 2), size=1)

    sim.run(max_cycles=20)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_small_buffer_stress():
    print("\n=== SMALL BUFFER STRESS TEST ===")
    net = Network(3, 3, "mesh")

    for router in net.routers.values():
        router.buffer_capacity = 1

    sim = Simulator(net, "VCT")

    sim.create_packet((0, 0), (2, 2), size=1)
    sim.create_packet((0, 1), (2, 2), size=1)
    sim.create_packet((1, 0), (2, 2), size=1)

    sim.run(max_cycles=30)

    sim.print_status()
    print("Average latency:", sim.average_latency())
    
def test_saf_packet_size_effect():
    print("\n=== SAF PACKET SIZE EFFECT ===")

    for pkt_size in [1, 2, 4]:
        print(f"\nPacket size = {pkt_size}")
        net = Network(3, 3, "mesh")
        sim = Simulator(net, "SAF")

        sim.create_packet((0, 0), (2, 2), size=pkt_size)
        sim.run(max_cycles=50)

        sim.print_status()
        print("Average latency:", sim.average_latency())
        
def test_vct_packet_size_effect():
    print("\n=== VCT PACKET SIZE EFFECT ===")

    for pkt_size in [1, 2, 4]:
        print(f"\nPacket size = {pkt_size}")
        net = Network(3, 3, "mesh")
        sim = Simulator(net, "VCT")

        sim.create_packet((0, 0), (2, 2), size=pkt_size)
        sim.run(max_cycles=20)

        sim.print_status()
        print("Average latency:", sim.average_latency())

if __name__ == "__main__":
    run_demo("SAF")
    run_demo("VCT")
    test_same_source_destination()
    test_torus_vct_wrap()
    test_torus_saf_vs_vct()
    test_multiple_packets()
    test_contention_same_destination()
    test_small_buffer_stress()
    test_saf_packet_size_effect()
    test_vct_packet_size_effect()

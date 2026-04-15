from statistics import mean
import random
from network import Network
from simulator import Simulator
from traffic import UniformRandomTraffic, HotspotTraffic


def run_single_experiment(
    topology="mesh",
    mode="WH",
    traffic_type="uniform",
    injection_rate=0.2,
    rows=4,
    cols=4,
    packet_size=3,
    max_cycles=200,
):
    net = Network(rows, cols, topology)
    sim = Simulator(net, mode)

    if traffic_type == "uniform":
        traffic = UniformRandomTraffic(net, injection_rate=injection_rate)
    elif traffic_type == "hotspot":
        hotspot = (rows // 2, cols // 2)
        traffic = HotspotTraffic(
            net,
            hotspot=hotspot,
            injection_rate=injection_rate,
            hotspot_prob=0.7,
        )
    else:
        raise ValueError("traffic_type must be 'uniform' or 'hotspot'")

    injection_attempts = 0
    injection_successes = 0

    for _ in range(max_cycles):
        req = traffic.generate()
        if req is not None:
            src, dst = req
            injection_attempts += 1
            try:
                sim.create_packet(src, dst, size=packet_size)
                injection_successes += 1
            except RuntimeError:
                pass

        sim.step()

    avg_occ = sim.average_buffer_occupancy()
    hottest_router = sim.hottest_router()
    hottest_link = sim.hottest_link()

    return {
        "topology": topology,
        "mode": mode,
        "traffic": traffic_type,
        "injection_rate": injection_rate,
        "cycles": sim.time,
        "packet_size": packet_size,
        "attempted_injections": injection_attempts,
        "successful_injections": injection_successes,
        "delivered_packets": sim.packets_delivered(),
        "average_latency": sim.average_latency(),
        "throughput": sim.throughput(),
        "hottest_router": hottest_router,
        "hottest_router_avg_occupancy": avg_occ[hottest_router] if hottest_router else 0.0,
        "hottest_link": hottest_link,
        "hottest_link_usage": sim.link_usage[hottest_link] if hottest_link else 0,
    }


def run_experiment(
    topology="mesh",
    mode="WH",
    traffic_type="uniform",
    injection_rate=0.2,
    rows=4,
    cols=4,
    packet_size=3,
    max_cycles=200,
    trials=10,
):
    trial_results = []

    for trial in range(trials):
        random.seed(42 + trial)

        result = run_single_experiment(
            topology=topology,
            mode=mode,
            traffic_type=traffic_type,
            injection_rate=injection_rate,
            rows=rows,
            cols=cols,
            packet_size=packet_size,
            max_cycles=max_cycles,
        )
        trial_results.append(result)

    return {
        "topology": topology,
        "mode": mode,
        "traffic": traffic_type,
        "injection_rate": injection_rate,
        "cycles": max_cycles,
        "packet_size": packet_size,
        "attempted_injections": mean(r["attempted_injections"] for r in trial_results),
        "successful_injections": mean(r["successful_injections"] for r in trial_results),
        "delivered_packets": mean(r["delivered_packets"] for r in trial_results),
        "average_latency": mean(r["average_latency"] for r in trial_results),
        "throughput": mean(r["throughput"] for r in trial_results),
        "hottest_router_avg_occupancy": mean(
            r["hottest_router_avg_occupancy"] for r in trial_results
        ),
        "hottest_link_usage": mean(r["hottest_link_usage"] for r in trial_results),
    }


def sweep_injection_rates():
    topologies = ["mesh", "torus"]
    modes = ["SAF", "VCT", "WH"]
    traffic_types = ["uniform", "hotspot"]
    injection_rates = [0.05, 0.10, 0.20, 0.30, 0.40]

    results = []

    for topology in topologies:
        for mode in modes:
            for traffic_type in traffic_types:
                for rate in injection_rates:
                    result = run_experiment(
                        topology=topology,
                        mode=mode,
                        traffic_type=traffic_type,
                        injection_rate=rate,
                        rows=4,
                        cols=4,
                        packet_size=3,
                        max_cycles=300,
                        trials=5,
                    )
                    results.append(result)
                    print(result)

    return results


if __name__ == "__main__":
    sweep_injection_rates()

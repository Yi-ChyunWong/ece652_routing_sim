import random
import csv
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from network import Network
from old_code.simulator_2 import Simulator
from traffic import UniformRandomTraffic

def generate_trace(traffic_gen, cycles):
    trace = []
    for t in range(cycles):
        result = traffic_gen.generate()
        if result:
            src, dst = result
            trace.append((t, src, dst))
    return trace

def run_with_trace(topology, mode, trace, rows, cols, buffer_capacity):
    net = Network(rows, cols, buffer_capacity, topology)
    sim = Simulator(net, mode)

    trace_index = 0
    pending_injections = []
    max_total_cycles = 5000

    sim.offered_packets = len(trace)
    sim.accepted_packets = 0
    sim.hit_max_cycles = True

    if trace:
        sim.injection_window = max(t for t, _, _ in trace) + 1
    else:
        sim.injection_window = 0

    for t in range(max_total_cycles):
        while trace_index < len(trace) and trace[trace_index][0] == t:
            _, src, dst = trace[trace_index]
            pending_injections.append((src, dst))
            trace_index += 1

        still_pending = []
        for src, dst in pending_injections:
            try:
                sim.create_packet(src, dst, size=4)
                sim.accepted_packets += 1
            except RuntimeError:
                still_pending.append((src, dst))

        pending_injections = still_pending

        sim.step()

        if trace_index >= len(trace) and not pending_injections:
            total_flits = sum(len(r.input_buffer) for r in sim.network.routers.values())
            if total_flits == 0:
                sim.hit_max_cycles = False
                break

    return sim

def get_stats(sim):
    avg_buffer = (
        sum(sim.buffer_occupancy_log) / len(sim.buffer_occupancy_log)
        if sim.buffer_occupancy_log else 0
    )

    total_link_usage = sum(sim.link_usage.values())

    offered = getattr(sim, "offered_packets", 0)
    accepted = getattr(sim, "accepted_packets", 0)
    delivered = len(sim.packet_delivered)
    window = getattr(sim, "injection_window", 0)

    acceptance_ratio = (accepted / offered) if offered > 0 else 0
    delivery_ratio = (delivered / accepted) if accepted > 0 else 0
    accepted_throughput = (accepted / window) if window > 0 else 0
    delivered_throughput = (delivered / window) if window > 0 else 0

    return {
        "latency": sim.average_latency(),
        "throughput": sim.throughput(),
        "accepted_throughput": accepted_throughput,
        "delivered_throughput": delivered_throughput,
        "avg_buffer": avg_buffer,
        "link_usage": total_link_usage,
        "delivered": delivered,
        "offered_packets": offered,
        "accepted_packets": accepted,
        "acceptance_ratio": acceptance_ratio,
        "delivery_ratio": delivery_ratio,
        "hit_max_cycles": int(getattr(sim, "hit_max_cycles", False)),
    }

def run_until_n_delivered(topology, mode, rows, cols, buffer_capacity,
                          traffic_gen, target_packets=100, max_cycles=20000):
    net = Network(rows, cols, buffer_capacity, topology)
    sim = Simulator(net, mode)

    local_traffic = traffic_gen.__class__(net, injection_rate=traffic_gen.injection_rate)

    for t in range(max_cycles):
        result = local_traffic.generate()
        if result:
            src, dst = result
            try:
                sim.create_packet(src, dst, size=4)
            except RuntimeError:
                pass  

        sim.step()

        if len(sim.packet_delivered) >= target_packets:
            return t + 1, sim

    return max_cycles, sim


def run_completion_experiments(network, traffic, target_packets=100,
                               trials=5, max_cycles=20000):
    results = []

    for rate in [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        print(f"\n=== Injection rate {rate} ===")
        per_config = {}

        for trial in range(trials):
            random.seed(42 + trial)
            traffic.injection_rate = rate

            for topology in ["mesh", "torus"]:
                for mode in ["SAF", "VCT", "WH"]:
                    print(f"  trial={trial} {topology} {mode}")

                    cycles_taken, sim = run_until_n_delivered(
                        topology, mode,
                        network.rows, network.cols, network.buffer_capacity,
                        traffic,
                        target_packets=target_packets,
                        max_cycles=max_cycles,
                    )

                    key = (topology, mode)
                    if key not in per_config:
                        per_config[key] = []
                    per_config[key].append({
                        "cycles_to_complete": cycles_taken,
                        "delivered": len(sim.packet_delivered),
                        "avg_latency": sim.average_latency(),
                    })

        for (topology, mode), stats_list in per_config.items():
            avg = {k: sum(s[k] for s in stats_list) / len(stats_list)
                   for k in stats_list[0]}
            results.append({
                "topology": topology,
                "mode": mode,
                "rate": rate,
                "target_packets": target_packets,
                **avg,
            })

    return results

def run_completion_buffer_sweep(rows=4, cols=4, injection_rate=0.4,
                                buffer_sizes=None, target_packets=100,
                                trials=5, max_cycles=20000):
    if buffer_sizes is None:
        buffer_sizes = [2, 4, 8, 16]

    results = []

    for buffer_size in buffer_sizes:
        print(f"\n=== Buffer size {buffer_size} ===")
        per_config = {}

        for trial in range(trials):
            random.seed(42 + trial)

            temp_net = Network(rows, cols, buffer_size, "mesh")
            traffic = UniformRandomTraffic(temp_net, injection_rate=injection_rate)

            for topology in ["mesh", "torus"]:
                for mode in ["SAF", "VCT", "WH"]:
                    print(f"  trial={trial} {topology} {mode}")

                    cycles_taken, sim = run_until_n_delivered(
                        topology, mode, rows, cols, buffer_size,
                        traffic,
                        target_packets=target_packets,
                        max_cycles=max_cycles,
                    )

                    key = (topology, mode)
                    if key not in per_config:
                        per_config[key] = []
                    per_config[key].append({
                        "cycles_to_complete": cycles_taken,
                        "delivered": len(sim.packet_delivered),
                        "avg_latency": sim.average_latency(),
                    })

        for (topology, mode), stats_list in per_config.items():
            avg = {k: sum(s[k] for s in stats_list) / len(stats_list)
                   for k in stats_list[0]}
            results.append({
                "topology": topology,
                "mode": mode,
                "buffer_size": buffer_size,
                "injection_rate": injection_rate,
                "target_packets": target_packets,
                **avg,
            })

    return results


def run_experiments(network, traffic, trials=5, cycles=500):
    results = []

    for rate in [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
        print(f"\n=== Injection rate {rate} ===")

        per_config = {}

        for trial in range(trials):
            random.seed(42 + trial)

            traffic.injection_rate = rate
            trace = generate_trace(traffic, cycles=cycles)

            for topology in ["mesh", "torus"]:
                for mode in ["SAF", "VCT", "WH"]:
                    print(f"trial={trial} {topology} {mode}")

                    sim = run_with_trace(
                        topology, mode, trace,
                        network.rows, network.cols, network.buffer_capacity
                    )
                    stats = get_stats(sim)

                    key = (topology, mode)
                    if key not in per_config:
                        per_config[key] = []

                    per_config[key].append(stats)

        for (topology, mode), stats_list in per_config.items():
            avg_stats = {}
            for k in stats_list[0].keys():
                avg_stats[k] = sum(s[k] for s in stats_list) / len(stats_list)

            results.append({
                "topology": topology,
                "mode": mode,
                "rate": rate,
                **avg_stats
            })

    return results

def save_results(results):
    with open("results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

def plot_latency_throughput(results):
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.DataFrame(results)

    configs = df.groupby(["topology", "mode"])

    plt.figure()

    for (topology, mode), group in configs:
        group = group.sort_values("rate")
        label = f"{topology}-{mode}"
        plt.plot(group["rate"], group["latency"], marker='o', label=label)

    plt.xlabel("Injection Rate (Load)")
    plt.ylabel("Average Latency")
    plt.title("Latency vs Load")
    plt.legend()
    plt.grid()
    plt.show()
    plt.figure()

    for (topology, mode), group in configs:
        group = group.sort_values("rate")
        label = f"{topology}-{mode}"
        plt.plot(group["rate"], group["throughput"], marker='o', label=label)

    plt.xlabel("Injection Rate (Load)")
    plt.ylabel("Throughput")
    plt.title("Throughput vs Load")
    plt.legend()
    plt.grid()
    plt.show()

def plot_congestion_heatmap(sim, rows, cols, title="Congestion heatmap"):
    grid = np.zeros((rows, cols))
    for (src, dst), count in sim.link_usage.items():
        r, c = src
        grid[r, c] += count

    df = pd.DataFrame(grid,
                      index=[f"row {r}" for r in range(rows)],
                      columns=[f"col {c}" for c in range(cols)])

    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(df, annot=True, fmt=".0f", cmap="mako",
                linewidths=0.5, linecolor="white",
                cbar_kws={"label": "Total link usage"}, ax=ax)
    ax.set_title(title)
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    network = Network(rows=4, cols=4, buffer_capacity=8, topology="mesh")
    traffic = UniformRandomTraffic(network, injection_rate=0.2)
    results = run_experiments(network, traffic)

    save_results(results)

    for r in results:
        print(r)
    
    plot_latency_throughput(results)

    random.seed(42)
    traffic.injection_rate = 0.2
    trace = generate_trace(traffic, cycles=200)
    sim = run_with_trace("mesh", "WH", trace, 4, 4, 8)
    plot_congestion_heatmap(sim, rows=4, cols=4, title="mesh WH rate=0.2")
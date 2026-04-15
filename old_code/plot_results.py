import os
import random
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

from network import Network
from traffic import UniformRandomTraffic, HotspotTraffic
from experiment import generate_trace, run_with_trace, run_experiments, run_completion_experiments, run_completion_buffer_sweep


OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def save_plot(filename):
    path = os.path.join(OUTPUT_DIR, filename)
    plt.savefig(path, bbox_inches="tight")
    print(f"Saved plot to: {path}")

def save_results_csv(results, filename="results.csv"):
    import os
    import csv

    path = os.path.join(OUTPUT_DIR, filename)

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"Saved CSV to: {path}")

def plot_latency_vs_injection_combined(results):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("rate")

            label = f"{topology}-{mode}"
            plt.plot(group["rate"], group["latency"], marker="o", label=label)

    plt.xlabel("Injection Rate")
    plt.ylabel("Average Latency")
    plt.title("Latency vs Injection Rate (Mesh and Torus, Uniform Traffic)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("latency_vs_injection_combined.png")
    plt.close()


def plot_throughput_vs_injection_combined(results):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("rate")

            label = f"{topology}-{mode}"
            plt.plot(group["rate"], group["throughput"], marker="o", label=label)

    plt.xlabel("Injection Rate")
    plt.ylabel("Throughput")
    plt.title("Throughput vs Injection Rate (Mesh and Torus, Uniform Traffic)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("throughput_vs_injection_combined.png")
    plt.close()


def plot_congestion_heatmap(sim, rows, cols, title, filename):
    grid = np.zeros((rows, cols))

    for (src, dst), count in sim.link_usage.items():
        r, c = src
        grid[r, c] += count

    df = pd.DataFrame(
        grid,
        index=[f"row {r}" for r in range(rows)],
        columns=[f"col {c}" for c in range(cols)]
    )

    plt.figure(figsize=(6, 5))
    sns.heatmap(
        df,
        annot=True,
        fmt=".0f",
        cmap="mako",
        linewidths=0.5,
        linecolor="white",
        cbar_kws={"label": "Total Link Usage"}
    )
    plt.title(title)
    plt.tight_layout()
    save_plot(filename)
    plt.close()


def make_heatmap_case(topology, mode, traffic_type, rows=4, cols=4, buffer_size=8, injection_rate=0.3, cycles=200):
    net = Network(rows, cols, buffer_size, topology)

    if traffic_type == "uniform":
        traffic = UniformRandomTraffic(net, injection_rate=injection_rate)
    elif traffic_type == "hotspot":
        hotspot = (rows // 2, cols // 2)
        traffic = HotspotTraffic(net, hotspot=hotspot, injection_rate=injection_rate)
    else:
        raise ValueError(f"Unknown traffic type: {traffic_type}")

    random.seed(42)
    trace = generate_trace(traffic, cycles)
    sim = run_with_trace(topology, mode, trace, rows, cols, buffer_size)

    filename = f"heatmap_{traffic_type}_{topology}_{mode}.png"
    title = f"Congestion Heatmap: {topology}, {mode}, {traffic_type}"
    plot_congestion_heatmap(sim, rows, cols, title, filename)

def collect_buffer_sweep_results(rows=4, cols=4, injection_rate=0.3, buffer_sizes=None, cycles=500, trials=5):
    if buffer_sizes is None:
        buffer_sizes = [2, 4, 8, 16]

    results = []

    for buffer_size in buffer_sizes:
        print(f"\n=== Buffer size {buffer_size} ===")
        per_config = {}

        for trial in range(trials):
            temp_net = Network(rows, cols, buffer_size, "mesh")
            traffic = UniformRandomTraffic(temp_net, injection_rate=injection_rate)

            random.seed(42 + trial)
            trace = generate_trace(traffic, cycles)

            for topology in ["mesh", "torus"]:
                for mode in ["SAF", "VCT", "WH"]:
                    print(f"trial={trial} {topology} {mode}")

                    sim = run_with_trace(topology, mode, trace, rows, cols, buffer_size)

                    stats = {
                        "latency": sim.average_latency(),
                        "throughput": sim.throughput(),
                    }

                    key = (topology, mode)
                    if key not in per_config:
                        per_config[key] = []
                    per_config[key].append(stats)

        for (topology, mode), stats_list in per_config.items():
            avg_latency = sum(s["latency"] for s in stats_list) / len(stats_list)
            avg_throughput = sum(s["throughput"] for s in stats_list) / len(stats_list)

            results.append({
                "topology": topology,
                "mode": mode,
                "buffer_size": buffer_size,
                "latency": avg_latency,
                "throughput": avg_throughput,
            })

    return results


def plot_latency_vs_buffer_combined(results):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("buffer_size")

            label = f"{topology}-{mode}"
            plt.plot(group["buffer_size"], group["latency"], marker="o", label=label)

    plt.xlabel("Buffer Size")
    plt.ylabel("Average Latency")
    plt.title("Latency vs Buffer Size (Mesh and Torus, Uniform Traffic)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("latency_vs_buffer_combined.png")
    plt.close()


def plot_throughput_vs_buffer_combined(results):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("buffer_size")

            label = f"{topology}-{mode}"
            plt.plot(group["buffer_size"], group["throughput"], marker="o", label=label)

    plt.xlabel("Buffer Size")
    plt.ylabel("Throughput")
    plt.title("Throughput vs Buffer Size (Mesh and Torus, Uniform Traffic)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("throughput_vs_buffer_combined.png")
    plt.close()

def plot_cycles_to_complete(results, target_packets):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("rate")

            label = f"{topology}-{mode}"
            plt.plot(group["rate"], group["cycles_to_complete"], marker="o", label=label)

    plt.xlabel("Injection Rate")
    plt.ylabel(f"Cycles to Deliver {target_packets} Packets")
    plt.title(f"Time-to-Completion vs Injection Rate\n(target = {target_packets} packets)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("cycles_to_complete_vs_injection.png")
    plt.close()


def plot_cycles_to_complete_vs_buffer(results, target_packets, injection_rate):
    df = pd.DataFrame(results)

    plt.figure(figsize=(10, 6))

    for topology in ["mesh", "torus"]:
        for mode in ["SAF", "VCT", "WH"]:
            group = df[
                (df["topology"] == topology) &
                (df["mode"] == mode)
            ].sort_values("buffer_size")

            label = f"{topology}-{mode}"
            plt.plot(group["buffer_size"], group["cycles_to_complete"], marker="o", label=label)

    plt.xlabel("Buffer Size (flits per router)")
    plt.ylabel(f"Cycles to Deliver {target_packets} Packets")
    plt.title(f"Time-to-Completion vs Buffer Size\n(target = {target_packets} packets, injection rate = {injection_rate})")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    save_plot("cycles_to_complete_vs_buffer.png")
    plt.close()


if __name__ == "__main__":
    network = Network(rows=4, cols=4, buffer_capacity=8, topology="mesh")
    traffic = UniformRandomTraffic(network, injection_rate=0.2)
    results = run_experiments(network, traffic)
    save_results_csv(results)

    plot_latency_vs_injection_combined(results)
    plot_throughput_vs_injection_combined(results)
    
    buffer_results = collect_buffer_sweep_results(
        rows=4,
        cols=4,
        injection_rate=0.3,
        buffer_sizes=[4, 8, 12, 16, 20],
        cycles=500,
        trials=5
    )

    plot_latency_vs_buffer_combined(buffer_results)
    plot_throughput_vs_buffer_combined(buffer_results)

    for mode in ["SAF", "VCT", "WH"]:
        make_heatmap_case("mesh", mode, "uniform")
        make_heatmap_case("mesh", mode, "hotspot")

    TARGET = 20  

    print("\n\n=== Running time-to-completion experiments ===")
    completion_network = Network(rows=4, cols=4, buffer_capacity=8, topology="mesh")
    completion_traffic = UniformRandomTraffic(completion_network, injection_rate=0.2)

    completion_results = run_completion_experiments(
        completion_network,
        completion_traffic,
        target_packets=TARGET,
        trials=2,
        max_cycles=20000,
    )

    save_results_csv(completion_results, "results_completion.csv")
    plot_cycles_to_complete(completion_results, target_packets=TARGET)

    print("\n\n=== Running completion-time buffer sweep ===")
    buffer_completion_results = run_completion_buffer_sweep(
        rows=4, cols=4,
        injection_rate=0.4,
        buffer_sizes=[4, 8, 12, 16, 20],
        target_packets=TARGET,
        trials=2,
        max_cycles=20000,
    )

    save_results_csv(buffer_completion_results, "results_completion_buffer.csv")
    plot_cycles_to_complete_vs_buffer(buffer_completion_results, target_packets=TARGET, injection_rate=0.4)
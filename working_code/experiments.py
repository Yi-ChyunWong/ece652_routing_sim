import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import pandas as pd
import random

from network import Network
from working_code.simulator import Simulator
from traffic import UniformRandomTraffic, HotspotTraffic

GLOBAL_SEED = 10
CYCLES = 50000      
MIN_DELIVERED = 20   
TARGET_PACKETS = 20 

RATE_RANGE = [0.001, 0.0015, 0.002, 0.0025, 0.003]

tec_list = ["SAF", "VCT", "WH"]
topologies = ["mesh", "torus"]

colors = {
    "SAF": "tab:blue",
    "VCT": "tab:orange",
    "WH":  "tab:green"
}

linestyles = {
    "mesh": "--",
    "torus": "-"
}

markers = {
    "mesh": "o",
    "torus": "o"
}

def generate_traffic_sequence(injection_rate, cycles, traffic_type, seed=GLOBAL_SEED):
    random.seed(seed)

    dummy_net = Network(4, 4, transit_capacity=8, topology="mesh")
    coords = list(dummy_net.routers.keys())

    sequence = []
    for _ in range(cycles):
        cycle_events = []
        for coord in coords:
            if random.random() < injection_rate:
                if traffic_type == "uniform":
                    dst = random.choice(coords)
                    while dst == coord:
                        dst = random.choice(coords)
                else: 
                    hotspot = (2, 2)
                    if random.random() < 0.7:
                        dst = hotspot
                    else:
                        dst = random.choice(coords)
                    if dst == coord:
                        continue
                cycle_events.append((coord, dst))
        sequence.append(cycle_events)

    return sequence

def run_simulation_from_sequence(topology, mode, buffer_size, sequence):
    net = Network(4, 4, transit_capacity=buffer_size, topology=topology)
    sim = Simulator(net, mode)

    for cycle_events in sequence:
        for src, dst in cycle_events:
            sim.create_packet(src, dst, size=4) 
        sim.step()

    return sim

def run_until_target(topology, mode, buffer_size, sequence, target=TARGET_PACKETS):
    net = Network(4, 4, transit_capacity=buffer_size, topology=topology)
    sim = Simulator(net, mode)

    for cycle_events in sequence:
        for src, dst in cycle_events:
            sim.create_packet(src, dst, size=4)
        sim.step()
        if len(sim.packet_delivered) >= target:
            return sim.time, sim

    return None, sim 

def safe_latency(sim):
    if len(sim.packet_delivered) < MIN_DELIVERED:
        print(f"Only {len(sim.packet_delivered)} packets delivered; marking latency NaN")
        return float("nan")
    return sim.average_latency()

def safe_time_to_deliver(cycles_taken, sim):
    if cycles_taken is None:
        print(f"Only {len(sim.packet_delivered)} packets delivered; marking NaN")
        return float("nan")
    return cycles_taken

def safe_throughput(sim):
    if len(sim.packet_delivered) < MIN_DELIVERED:
        print(f"Only {len(sim.packet_delivered)} packets delivered; marking throughput NaN")
        return float("nan")
    return sim.throughput()

def compute_congestion(sim):
    if not sim.link_usage:
        return {}
    max_usage = max(sim.link_usage.values())
    return {k: v / max_usage for k, v in sim.link_usage.items()}

def plot_heatmaps(sims, title):
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
 
    for ax, (mode, sim) in zip(axes, sims.items()):
        grid = np.zeros((4, 4))
 
        for (src, dst), count in sim.link_usage.items():
            r, c = src
            grid[r, c] += count
 
        df = pd.DataFrame(
            grid,
            index=[f"row {r}" for r in range(4)],
            columns=[f"col {c}" for c in range(4)]
        )
 
        sns.heatmap(
            df,
            ax=ax,
            annot=True,
            fmt=".0f",
            cmap="mako",
            linewidths=0.5,
            linecolor="white",
            cbar=True,
            cbar_kws={"label": "Total link usage", "shrink": 0.8},
            square=True,
        )
 
        ax.set_title(mode)
        ax.set_xlabel("")
        ax.set_ylabel("")
 
    fig.suptitle(title)
    plt.tight_layout()
    plt.show()

def congestion_experiments():
    uniform_seq = generate_traffic_sequence(0.002, CYCLES, "uniform")
    hotspot_seq = generate_traffic_sequence(0.002, CYCLES, "hotspot")

    sims = {}
    for mode in tec_list:
        sims[mode] = run_simulation_from_sequence("mesh", mode, 4, uniform_seq)
    plot_heatmaps(sims, "Congestion (Uniform Traffic)")

    sims = {}
    for mode in tec_list:
        sims[mode] = run_simulation_from_sequence("mesh", mode, 4, hotspot_seq)
    plot_heatmaps(sims, "Congestion (Hotspot Traffic)")

def latency_vs_buffer():
    buffers = [4, 8, 12, 16, 20]
    all_latencies = {(tec, topo): [] for tec in tec_list for topo in topologies}

    for b in buffers:
        seq = generate_traffic_sequence(0.002, CYCLES, "uniform")
        for tec in tec_list:
            for topo in topologies:
                cycles_taken, sim = run_until_target(topo, tec, b, seq)
                all_latencies[(tec, topo)].append(safe_time_to_deliver(cycles_taken, sim))

    plt.figure(figsize=(10, 6))
    for tec in tec_list:
        for topo in topologies:
            plt.plot(
                buffers,
                all_latencies[(tec, topo)],
                color=colors[tec],
                linestyle=linestyles[topo],
                marker=markers[topo],
                label=f"{tec} - {topo}"
            )

    plt.title(f"Cycles to deliver {TARGET_PACKETS} packets vs Buffer Size")
    plt.xlabel("Buffer Size")
    plt.ylabel(f"Cycles to deliver {TARGET_PACKETS} packets")
    plt.legend()
    plt.grid(True)
    plt.show()

def latency_vs_injection():
    rates = RATE_RANGE
    all_latencies = {(tec, topo): [] for tec in tec_list for topo in topologies}

    for r in rates:
        seq = generate_traffic_sequence(r, CYCLES, "uniform")
        for tec in tec_list:
            for topo in topologies:
                cycles_taken, sim = run_until_target(topo, tec, 4, seq)
                if len(sim.packet_delivered) < TARGET_PACKETS:
                    print(f"{tec} - {topo} at rate {r}: cycles_taken={cycles_taken}, delivered={len(sim.packet_delivered)}")
                all_latencies[(tec, topo)].append(safe_time_to_deliver(cycles_taken, sim))

    plt.figure(figsize=(10, 6))
    for tec in tec_list:
        for topo in topologies:
            plt.plot(
                rates,
                all_latencies[(tec, topo)],
                color=colors[tec],
                linestyle=linestyles[topo],
                marker=markers[topo],
                label=f"{tec} - {topo}"
            )

    plt.title(f"Cycles to deliver {TARGET_PACKETS} packets vs Injection Rate")
    plt.xlabel("Injection Rate")
    plt.ylabel(f"Cycles to deliver {TARGET_PACKETS} packets")
    plt.legend()
    plt.grid(True)
    plt.show()

def throughput_vs_buffer():
    buffers = [4, 8, 12, 16, 20]
    all_throughputs = {(tec, topo): [] for tec in tec_list for topo in topologies}

    for b in buffers:
        seq = generate_traffic_sequence(0.002, CYCLES, "uniform")
        for tec in tec_list:
            for topo in topologies:
                sim = run_simulation_from_sequence(topo, tec, b, seq)
                all_throughputs[(tec, topo)].append(safe_throughput(sim))

    plt.figure(figsize=(10, 6))
    for tec in tec_list:
        for topo in topologies:
            plt.plot(
                buffers,
                all_throughputs[(tec, topo)],
                color=colors[tec],
                linestyle=linestyles[topo],
                marker=markers[topo],
                label=f"{tec} - {topo}"
            )

    plt.title("Throughput vs Buffer Size")
    plt.xlabel("Buffer Size")
    plt.ylabel("Throughput (packets/cycle)")
    plt.legend()
    plt.grid(True)
    plt.show()

def throughput_vs_injection():
    rates = RATE_RANGE
    all_throughputs = {(tec, topo): [] for tec in tec_list for topo in topologies}

    for r in rates:
        seq = generate_traffic_sequence(r, CYCLES, "uniform")
        for tec in tec_list:
            for topo in topologies:
                sim = run_simulation_from_sequence(topo, tec, 4, seq)
                if len(sim.packet_delivered) < TARGET_PACKETS:
                    print(f"{tec} - {topo} at rate {r}: delivered={len(sim.packet_delivered)}, throughput={sim.throughput():.4f}")
                all_throughputs[(tec, topo)].append(safe_throughput(sim))

    plt.figure(figsize=(10, 6))
    for tec in tec_list:
        for topo in topologies:
            plt.plot(
                rates,
                all_throughputs[(tec, topo)],
                color=colors[tec],
                linestyle=linestyles[topo],
                marker=markers[topo],
                label=f"{tec} - {topo}"
            )

    plt.title("Throughput vs Injection Rate")
    plt.xlabel("Injection Rate")
    plt.ylabel("Throughput (packets/cycle)")
    plt.legend()
    plt.grid(True)
    plt.show()
import pandas as pd

df = pd.read_csv("results.csv")

print(df[df["mode"].isin(["VCT","WH"])][["topology","mode","rate","latency","throughput"]])

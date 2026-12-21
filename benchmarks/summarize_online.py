import pandas as pd

d = pd.read_csv(r"C:\Users\Jorjm\Documents\hue_project\results\online_latency.csv")
print("runs:", sorted(d["run"].unique()))
for stat in ["p50_ms", "p95_ms", "p99_ms"]:
    print("\n", stat, "(median over runs)")
    print(d.pivot_table(index=["n_entities", "n_features"], columns="method",
                        values=stat, aggfunc="median")
            [["feast", "parquet", "postgres", "memory"]].round(2).to_string())
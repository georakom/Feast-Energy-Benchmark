import csv, os, sys, threading, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import psutil
from feast import FeatureStore

LIMIT_MB = 6000
n = int(sys.argv[1])            # 0 = the full table

proc = psutil.Process()
peak = [0.0]


def mem_mb():
    total = proc.memory_info().rss
    for c in proc.children(recursive=True):
        try:
            total += c.memory_info().rss
        except psutil.Error:
            pass
    return total / 1e6


def watch():
    while True:
        m = mem_mb()
        peak[0] = max(peak[0], m)
        if m > LIMIT_MB:
            print(f"ABORT: memory {m:.0f} MB passed the {LIMIT_MB} MB limit", flush=True)
            os._exit(2)
        time.sleep(0.2)


threading.Thread(target=watch, daemon=True).start()

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
D = ROOT + r"\data"
W = ["weather:temperature", "weather:humidity", "weather:pressure"]
C = ["calendar:is_holiday", "calendar:weekday", "calendar:is_weekend"]
H = ["house_meta:cover", "house_meta:house_type", "house_meta:facing",
     "house_meta:hvac", "house_meta:rental_units", "house_meta:ev_kwh",
     "house_meta:has_ac", "house_meta:gas_heat", "house_meta:elec_heat"]
NUM = ["temperature", "humidity", "pressure", "is_holiday", "weekday",
       "is_weekend", "cover", "rental_units", "ev_kwh", "has_ac",
       "gas_heat", "elec_heat"]
STR = ["house_type", "facing", "hvac"]

store = FeatureStore(repo_path=ROOT + r"\feature_repo")
ent = pd.read_parquet(D + r"\feast\entity_df.parquet")
sample = ent if n == 0 else ent.sample(n, random_state=0)
sample = sample.sort_values("event_timestamp")
print(f"sending {len(sample)} rows (house_meta first)", flush=True)

t0 = time.perf_counter()
out = store.get_historical_features(entity_df=sample, features=H + W + C).to_df()
sec = time.perf_counter() - t0
peak_retrieval = peak[0]
print(f"retrieval: {len(out)} rows in {sec:.1f}s, peak memory {peak_retrieval:.0f} MB",
      flush=True)

ref = pd.read_parquet(D + r"\sql_result.parquet")
o = out.copy()
o["timestamp"] = pd.to_datetime(o["event_timestamp"], utc=True).dt.tz_localize(None)
m = o.merge(ref, on=["house", "timestamp"], how="left", suffixes=("", "_ref"))
bad = 0
for c in NUM:
    bad += int((~np.isclose(m[c].astype(float), m[c + "_ref"].astype(float),
                            equal_nan=True)).sum())
for c in STR:
    bad += int((m[c].fillna("NA").astype(str)
                != m[c + "_ref"].fillna("NA").astype(str)).sum())
print(f"rows returned {len(out)} of {len(sample)} | value mismatches: {bad}")

path = ROOT + r"\results\feast_single_call.csv"
os.makedirs(os.path.dirname(path), exist_ok=True)
new = not os.path.exists(path)
with open(path, "a", newline="") as f:
    wr = csv.writer(f)
    if new:
        wr.writerow(["rows_sent", "rows_returned", "mismatches", "seconds", "peak_mb"])
    wr.writerow([len(sample), len(out), bad, round(sec, 1), round(peak_retrieval)])
    
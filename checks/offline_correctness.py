import time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from feast import FeatureStore

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
D = ROOT + r"\data"
store = FeatureStore(repo_path=ROOT + r"\feature_repo")
ent = pd.read_parquet(D + r"\feast\entity_df.parquet")
ref = pd.read_parquet(D + r"\sql_result.parquet")   # reference table (SQL)

W = ["weather:temperature", "weather:humidity", "weather:pressure"]
C = ["calendar:is_holiday", "calendar:weekday", "calendar:is_weekend"]
H = ["house_meta:cover", "house_meta:house_type", "house_meta:facing",
     "house_meta:hvac", "house_meta:rental_units", "house_meta:ev_kwh",
     "house_meta:has_ac", "house_meta:gas_heat", "house_meta:elec_heat"]
NUM = ["temperature", "humidity", "pressure", "is_holiday", "weekday",
       "is_weekend", "cover", "rental_units", "ev_kwh", "has_ac",
       "gas_heat", "elec_heat"]
STR = ["house_type", "facing", "hvac"]


def value_mismatches(out):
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
    return bad


# ---------------- Check 1: row loss, and does feature order matter? ----------------
print("=== Check 1: 20,000-row sample, one call, different feature orders ===")
sample = ent.sample(20000, random_state=0).sort_values("event_timestamp")
print("rows sent:", len(sample))
print("distinct (region_day, timestamp):",
      sample.drop_duplicates(["region_day", "event_timestamp"]).shape[0])
print("distinct (day, timestamp):",
      sample.drop_duplicates(["day", "event_timestamp"]).shape[0])
orders = {
    "weather,calendar,house": W + C + H,
    "house,weather,calendar": H + W + C,
    "house,calendar,weather": H + C + W,
    "calendar,weather,house": C + W + H,
}
for name, feats in orders.items():
    t0 = time.perf_counter()
    out = store.get_historical_features(entity_df=sample, features=feats).to_df()
    print(f"{name:24s} rows returned: {len(out):6d} | value mismatches: "
          f"{value_mismatches(out):6d} | {time.perf_counter() - t0:.1f}s")

# ---------------- Check 2: per-house calls on the same sample ----------------
print("\n=== Check 2: same sample, one call per house ===")
t0 = time.perf_counter()
parts = [store.get_historical_features(entity_df=g, features=W + C + H).to_df()
         for _, g in sample.groupby("house")]
out = pd.concat(parts, ignore_index=True)
print(f"rows returned: {len(out)} of {len(sample)} | value mismatches: "
      f"{value_mismatches(out)} | {time.perf_counter() - t0:.1f}s")

# ---------------- Check 3: point-in-time probes ----------------
print("\n=== Check 3: point-in-time probes (YVR weather) ===")
w = pd.read_parquet(D + r"\feast\weather.parquet",
                    columns=["region", "event_timestamp", "temperature"])
y = w[w["region"] == "YVR"].sort_values("event_timestamp").reset_index(drop=True)
y["prev_ts"] = y["event_timestamp"].shift(1)
y["prev_temp"] = y["temperature"].shift(1)
good = y[(y["event_timestamp"] - y["prev_ts"] == pd.Timedelta(hours=1))
         & (y["event_timestamp"].dt.normalize() == y["prev_ts"].dt.normalize())
         & y["temperature"].notna() & y["prev_temp"].notna()
         & (y["temperature"] != y["prev_temp"])]
rows = good.sample(300, random_state=1)

specs = [
    ("exact", rows["event_timestamp"], rows["temperature"]),
    ("+30min", rows["event_timestamp"] + pd.Timedelta(minutes=30), rows["temperature"]),
    ("-1s", rows["event_timestamp"] - pd.Timedelta(seconds=1), rows["prev_temp"]),
]
frames = [pd.DataFrame({"event_timestamp": ts.values, "exp_temp": ex.values,
                        "cur_temp": rows["temperature"].values, "kind": k})
          for k, ts, ex in specs]
first = pd.DataFrame({"event_timestamp": [y["event_timestamp"].iloc[0] - pd.Timedelta(seconds=1)],
                      "exp_temp": [np.nan], "cur_temp": [np.nan], "kind": ["before-first"]})
probes = pd.concat(frames + [first], ignore_index=True)
probes["house"] = 1
probes["region"] = "YVR"
d = probes["event_timestamp"].dt.strftime("%Y-%m-%d")
probes["day"] = d
probes["region_day"] = "YVR_" + d

res = store.get_historical_features(
    entity_df=probes[["house", "region", "region_day", "day", "event_timestamp"]],
    features=W).to_df()
res["event_timestamp"] = pd.to_datetime(res["event_timestamp"], utc=True).dt.tz_localize(None)
print("probes sent:", len(probes), "| rows returned:", len(res))
m = probes.merge(res[["event_timestamp", "temperature"]], on="event_timestamp", how="left")
m["ok"] = np.isclose(m["temperature"].astype(float), m["exp_temp"].astype(float),
                     equal_nan=True)
print(m.groupby("kind")["ok"].agg(passed="sum", total="count"))
lookahead = ((m["kind"] == "-1s")
             & np.isclose(m["temperature"].astype(float), m["cur_temp"].astype(float))).sum()
print("lookahead (returned the value from 1 s in the future):", int(lookahead))

# ---------------- Check 4: stored full Feast result vs SQL ----------------
print("\n=== Check 4: stored full Feast result vs SQL result ===")
fr = pd.read_parquet(D + r"\feast_result.parquet")
print(f"Feast rows: {len(fr)} | SQL rows: {len(ref)} | value mismatches: {value_mismatches(fr)}")
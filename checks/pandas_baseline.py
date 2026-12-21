import time
import numpy as np
import pandas as pd

P = r"C:\Users\Jorjm\Documents\hue_project\data"

t0 = time.perf_counter()
e = pd.read_parquet(P + r"\processed\energy.parquet")
w = pd.read_parquet(P + r"\processed\weather.parquet").drop(columns=["weather"])
h = pd.read_parquet(P + r"\processed\holidays_ext.parquet")
m = pd.read_parquet(P + r"\processed\house_metadata.parquet").drop(columns=["region"])

e = e.sort_values("timestamp")
w = w.sort_values("timestamp")
w["wx_ts"] = w["timestamp"]          # remember which weather row was matched

# weather: latest row at or before each timestamp, within 2h
df = pd.merge_asof(e, w, on="timestamp", by="region",
                   tolerance=pd.Timedelta(hours=2), direction="backward")

# same-day rule (mirrors the region_day key in Feast): blank weather
# if the matched row is from an earlier calendar day
same_day = df["wx_ts"].dt.normalize() == df["timestamp"].dt.normalize()
df.loc[~same_day, ["temperature", "humidity", "pressure"]] = np.nan
df = df.drop(columns=["wx_ts"])

# calendar: same-day row
df["date"] = df["timestamp"].dt.normalize()
df = df.merge(h, on="date", how="left").drop(columns=["date"])

# static house metadata
df = df.merge(m, on="house", how="left")
elapsed = time.perf_counter() - t0
print(f"pandas: {len(df)} rows in {elapsed:.1f}s")

# --- correctness check against Feast ---
f = pd.read_parquet(P + r"\feast_result.parquet")
f["timestamp"] = pd.to_datetime(f["event_timestamp"], utc=True).dt.tz_localize(None)
key = ["house", "timestamp"]
a = df.sort_values(key).reset_index(drop=True)
b = f.sort_values(key).reset_index(drop=True)
print("same keys:", a[key].equals(b[key]))

cols = ["energy_kwh", "temperature", "humidity", "pressure", "is_holiday",
        "weekday", "is_weekend", "cover", "rental_units", "ev_kwh",
        "has_ac", "gas_heat", "elec_heat"]
for c in cols:
    x = a[c].astype(float).to_numpy()
    y = b[c].astype(float).to_numpy()
    print(f"{c:14s} mismatches: {(~np.isclose(x, y, equal_nan=True)).sum()}")
for c in ["house_type", "facing", "hvac"]:
    print(f"{c:14s} mismatches: {(a[c].fillna('NA') != b[c].fillna('NA')).sum()}")
print("NaN temperature | pandas:", a["temperature"].isna().sum(),
      "| feast:", b["temperature"].isna().sum())
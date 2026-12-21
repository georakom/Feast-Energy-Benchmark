import time
import pandas as pd
from feast import FeatureStore

store = FeatureStore(repo_path="feature_repo")
ent = pd.read_parquet(r"C:\Users\Jorjm\Documents\hue_project\data\feast\entity_df.parquet")

# Start small: Feast's file-based offline store runs in memory
sample = ent.sample(20000, random_state=0).sort_values("event_timestamp")

feats = [
    "weather:temperature", "weather:humidity", "weather:pressure", "weather:weather",
    "calendar:is_holiday", "calendar:weekday", "calendar:is_weekend",
    "house_meta:cover", "house_meta:house_type", "house_meta:facing",
    "house_meta:hvac", "house_meta:rental_units", "house_meta:ev_kwh",
    "house_meta:has_ac", "house_meta:gas_heat", "house_meta:elec_heat",
]

t0 = time.perf_counter()
out = store.get_historical_features(entity_df=sample, features=feats).to_df()
print(f"{len(out)} rows in {time.perf_counter() - t0:.1f}s")
print(out.head())
print(out.isna().mean().round(3))


P = r"C:\Users\Jorjm\Documents\hue_project\data"
sample = sample.copy()
sample["ts"] = pd.to_datetime(sample["event_timestamp"], utc=True)
out["ts"] = pd.to_datetime(out["event_timestamp"], utc=True)
kept = set(zip(out["house"], out["ts"]))
sample["kept"] = [(h, t) in kept for h, t in zip(sample["house"], sample["ts"])]
sample["n_same_ts"] = sample.groupby("ts")["house"].transform("size").clip(upper=4)
print("kept share:", sample["kept"].mean())
print(sample.groupby("n_same_ts")["kept"].mean())
print("duplicate (house, ts) in output:", out.duplicated(["house", "ts"]).sum())
print(out.groupby(out["ts"].dt.year)["is_holiday"].apply(lambda s: s.isna().mean()).round(3))

w = pd.read_parquet(P + r"\feast\weather.parquet")
print("weather text NaN share in source:", w["weather"].isna().mean().round(3))
h = pd.read_parquet(P + r"\feast\calendar.parquet")
print("holiday dates:", h["event_timestamp"].min(), "->", h["event_timestamp"].max(), len(h))
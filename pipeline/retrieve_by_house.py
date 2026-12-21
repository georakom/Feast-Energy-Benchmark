import time
import pandas as pd
from feast import FeatureStore
import warnings; warnings.filterwarnings("ignore")

store = FeatureStore(repo_path="feature_repo")
ent = pd.read_parquet(r"C:\Users\Jorjm\Documents\hue_project\data\feast\entity_df.parquet")

feats = [
    "weather:temperature", "weather:humidity", "weather:pressure",
    "calendar:is_holiday", "calendar:weekday", "calendar:is_weekend",
    "house_meta:cover", "house_meta:house_type", "house_meta:facing",
    "house_meta:hvac", "house_meta:rental_units", "house_meta:ev_kwh",
    "house_meta:has_ac", "house_meta:gas_heat", "house_meta:elec_heat",
]

HOUSES = sorted(ent["house"].unique())

t0 = time.perf_counter()
parts = []
for h in HOUSES:
    sub = ent[ent["house"] == h].sort_values("event_timestamp")
    out = store.get_historical_features(entity_df=sub, features=feats).to_df()
    print(f"house {h}: in {len(sub)}, out {len(out)}, {time.perf_counter() - t0:.0f}s elapsed")
    parts.append(out)

res = pd.concat(parts, ignore_index=True)
print(len(res), "rows total")
print(res.isna().mean().round(3))

res.to_parquet(r"C:\Users\Jorjm\Documents\hue_project\data\feast_result.parquet", index=False)
import pandas as pd
from pathlib import Path

P = Path(r"C:\Users\Jorjm\Documents\hue_project\data\processed")
F = P.parent / "feast"
F.mkdir(exist_ok=True)

energy = pd.read_parquet(P / "energy.parquet")
weather = pd.read_parquet(P / "weather.parquet")
hol = pd.read_parquet(P / "holidays_ext.parquet")
meta = pd.read_parquet(P / "house_metadata.parquet")

# house 7 has no metadata row; keep it in via the region default
meta = meta.drop(columns=["region"])
meta["event_timestamp"] = pd.Timestamp("2012-01-01")  # static features

hol = hol.rename(columns={"date": "event_timestamp"})

weather = weather.rename(columns={"timestamp": "event_timestamp"})

# entity dataframe = the training/benchmark request table
ent = energy.rename(columns={"timestamp": "event_timestamp"})

weather["region_day"] = weather["region"] + "_" + weather["event_timestamp"].dt.strftime("%Y-%m-%d")
hol["day"] = hol["event_timestamp"].dt.strftime("%Y-%m-%d")
ent["region_day"] = ent["region"] + "_" + ent["event_timestamp"].dt.strftime("%Y-%m-%d")
ent["day"] = ent["event_timestamp"].dt.strftime("%Y-%m-%d")

meta.to_parquet(F / "house_meta.parquet", index=False)
hol.to_parquet(F / "calendar.parquet", index=False)
weather.to_parquet(F / "weather.parquet", index=False)
ent.to_parquet(F / "entity_df.parquet", index=False)
print(len(ent), "entity rows;", len(meta), "houses in metadata")
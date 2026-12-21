import pandas as pd
from pathlib import Path

RAW = Path(r"C:\Users\Jorjm\Downloads\dataverse_files")
OUT = Path(r"C:\Users\Jorjm\Documents\hue_project\data\processed")
OUT.mkdir(parents=True, exist_ok=True)

# Weather station per house. Only house 15 is confirmed as WYJ so far;
# houses 22-28 are unverified until I see the rest of All_Residential.txt.
HOUSE_REGION = {h: "YVR" for h in range(1, 29)}
HOUSE_REGION[15] = "WYJ"


def add_timestamp(df, name):
    """Turn (date, hour) into one hourly timestamp."""
    lo, hi = df["hour"].min(), df["hour"].max()
    print(f"{name}: hour range {lo}-{hi}")
    offset = 1 if lo == 1 else 0  # assume hour 1..24 means 00:00..23:00
    df["timestamp"] = pd.to_datetime(df["date"]) + pd.to_timedelta(
        df["hour"] - offset, unit="h"
    )
    return df.drop(columns=["date", "hour"])


# --- Energy: all houses ---
frames = []
for h in range(1, 29):
    df = pd.read_csv(RAW / f"Residential_{h}.csv")
    df = add_timestamp(df, f"Residential_{h}")
    df["house"] = h
    frames.append(df)
energy = pd.concat(frames, ignore_index=True)
energy = energy.rename(columns={"energy_kWh": "energy_kwh"})
print("\nenergy rows:", len(energy))
print("NaN energy:", energy["energy_kwh"].isna().sum())
print("duplicate (house, timestamp):",
      energy.duplicated(["house", "timestamp"]).sum())
energy = energy.dropna(subset=["energy_kwh"])
energy = energy.drop_duplicates(["house", "timestamp"], keep="first")
energy["region"] = energy["house"].map(HOUSE_REGION)
print("energy rows after cleaning:", len(energy))

# --- Weather: both stations ---
wx = []
for region in ["YVR", "WYJ"]:
    df = pd.read_csv(RAW / f"Weather_{region}.csv")
    df = add_timestamp(df, f"Weather_{region}")
    df["region"] = region
    wx.append(df)
weather = pd.concat(wx, ignore_index=True)
print("duplicate weather (region, timestamp):",
      weather.duplicated(["region", "timestamp"]).sum())

# --- Holidays ---
hol = pd.read_csv(RAW / "Holidays.csv")
hol["date"] = pd.to_datetime(hol["date"])
hol["is_holiday"] = hol["holiday"].notna().astype(int)
hol["weekday"] = hol["date"].dt.dayofweek
hol = hol[["date", "is_holiday", "weekday", "weekend"]]
hol = hol.rename(columns={"weekend": "is_weekend"})

# --- Sanity check: how well do the tables line up? ---
check = energy.merge(weather, on=["region", "timestamp"], how="left")
print("\nenergy rows with no weather match:",
      check["temperature"].isna().sum(),
      f"({check['temperature'].isna().mean():.1%})")
print("\ntimestamp range:", energy["timestamp"].min(), "->",
      energy["timestamp"].max())

# --- Save ---
energy.to_parquet(OUT / "energy.parquet", index=False)
weather.to_parquet(OUT / "weather.parquet", index=False)
hol.to_parquet(OUT / "holidays.parquet", index=False)
print("\nsaved to", OUT)
import time
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

P = r"C:\Users\Jorjm\Documents\hue_project\data"
engine = create_engine("postgresql+psycopg2://postgres@localhost:5432/hue")

QUERY = """
SELECT e.house, e."timestamp", e.energy_kwh, e.region,
       w.temperature, w.humidity, w.pressure,
       h.is_holiday, h.weekday, h.is_weekend,
       m.cover, m.house_type, m.facing, m.hvac, m.rental_units,
       m.ev_kwh, m.has_ac, m.gas_heat, m.elec_heat
FROM energy e
LEFT JOIN LATERAL (
    SELECT temperature, humidity, pressure
    FROM weather w
    WHERE w.region = e.region
      AND w."timestamp" <= e."timestamp"
      AND w."timestamp" >= e."timestamp" - interval '2 hours'
      AND w."timestamp" >= date_trunc('day', e."timestamp")
    ORDER BY w."timestamp" DESC
    LIMIT 1
) w ON TRUE
LEFT JOIN holidays h ON h."date" = date_trunc('day', e."timestamp")
LEFT JOIN house_metadata m ON m.house = e.house
"""

t0 = time.perf_counter()
with engine.connect() as con:
    df = pd.read_sql(text(QUERY), con)
elapsed = time.perf_counter() - t0
print(f"sql: {len(df)} rows in {elapsed:.1f}s")
df.to_parquet(P + r"\sql_result.parquet", index=False)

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
print("NaN temperature | sql:", a["temperature"].isna().sum(),
      "| feast:", b["temperature"].isna().sum())
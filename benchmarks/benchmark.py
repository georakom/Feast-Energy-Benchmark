import csv, gc, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

method = sys.argv[1]                                   # pandas | sql | feast
runs = int(sys.argv[2])
label = sys.argv[3] if len(sys.argv) > 3 else "default"

if method == "sql":
    from sqlalchemy import create_engine, text
if method == "feast":
    from feast import FeatureStore

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
D = ROOT + r"\data"
OUT = ROOT + r"\results"
os.makedirs(OUT, exist_ok=True)
EXPECTED_ROWS = 610949

FEATS = [
    "weather:temperature", "weather:humidity", "weather:pressure",
    "calendar:is_holiday", "calendar:weekday", "calendar:is_weekend",
    "house_meta:cover", "house_meta:house_type", "house_meta:facing",
    "house_meta:hvac", "house_meta:rental_units", "house_meta:ev_kwh",
    "house_meta:has_ac", "house_meta:gas_heat", "house_meta:elec_heat",
]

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


def run_pandas():
    e = pd.read_parquet(D + r"\processed\energy.parquet")
    w = pd.read_parquet(D + r"\processed\weather.parquet").drop(columns=["weather"])
    h = pd.read_parquet(D + r"\processed\holidays_ext.parquet")
    m = pd.read_parquet(D + r"\processed\house_metadata.parquet").drop(columns=["region"])
    e = e.sort_values("timestamp")
    w = w.sort_values("timestamp")
    w["wx_ts"] = w["timestamp"]
    df = pd.merge_asof(e, w, on="timestamp", by="region",
                       tolerance=pd.Timedelta(hours=2), direction="backward")
    same_day = df["wx_ts"].dt.normalize() == df["timestamp"].dt.normalize()
    df.loc[~same_day, ["temperature", "humidity", "pressure"]] = np.nan
    df = df.drop(columns=["wx_ts"])
    df["date"] = df["timestamp"].dt.normalize()
    df = df.merge(h, on="date", how="left").drop(columns=["date"])
    df = df.merge(m, on="house", how="left")
    return df


def run_sql():
    engine = create_engine("postgresql+psycopg2://postgres@localhost:5432/hue")
    with engine.connect() as con:
        df = pd.read_sql(text(QUERY), con)
    engine.dispose()
    return df


def run_feast():
    store = FeatureStore(repo_path=ROOT + r"\feature_repo")
    ent = pd.read_parquet(D + r"\feast\entity_df.parquet")
    parts = []
    for h in sorted(ent["house"].unique()):
        sub = ent[ent["house"] == h].sort_values("event_timestamp")
        parts.append(store.get_historical_features(entity_df=sub, features=FEATS).to_df())
    return pd.concat(parts, ignore_index=True)


fn = {"pandas": run_pandas, "sql": run_sql, "feast": run_feast}[method]
path = OUT + r"\timings.csv"
need_header = not os.path.exists(path)

for i in range(1, runs + 1):
    gc.collect()
    t0 = time.perf_counter()
    df = fn()
    sec = time.perf_counter() - t0
    n = len(df)
    del df
    print(f"{method} [{label}] run {i}/{runs}: {sec:.1f}s, {n} rows", flush=True)
    if n != EXPECTED_ROWS:
        print(f"WARNING: expected {EXPECTED_ROWS} rows, got {n}. Not saving this run.")
        continue
    with open(path, "a", newline="") as f:
        wr = csv.writer(f)
        if need_header:
            wr.writerow(["method", "label", "run", "seconds", "rows"])
            need_header = False
        wr.writerow([method, label, i, round(sec, 2), n])
import time
import pandas as pd
from sqlalchemy import create_engine, text

P = r"C:\Users\Jorjm\Documents\hue_project\data\processed"
engine = create_engine("postgresql+psycopg2://postgres@localhost:5432/hue")

tables = {
    "energy": pd.read_parquet(P + r"\energy.parquet"),
    "weather": pd.read_parquet(P + r"\weather.parquet").drop(columns=["weather"]),
    "holidays": pd.read_parquet(P + r"\holidays_ext.parquet"),
    "house_metadata": pd.read_parquet(P + r"\house_metadata.parquet").drop(columns=["region"]),
}

for name, df in tables.items():
    t0 = time.perf_counter()
    df.to_sql(name, engine, if_exists="replace", index=False,
              chunksize=10000, method="multi")
    print(f"{name}: {len(df)} rows loaded in {time.perf_counter() - t0:.1f}s")

with engine.begin() as con:
    con.execute(text("CREATE INDEX idx_energy_house_ts ON energy (house, timestamp)"))
    con.execute(text("CREATE INDEX idx_weather_region_ts ON weather (region, timestamp)"))
    con.execute(text("CREATE INDEX idx_holidays_date ON holidays (date)"))
    con.execute(text("CREATE INDEX idx_meta_house ON house_metadata (house)"))
    con.execute(text("ANALYZE"))
print("indexes created")

with engine.connect() as con:
    for name in tables:
        n = con.execute(text(f"SELECT count(*) FROM {name}")).scalar()
        print(f"{name}: {n} rows in database")
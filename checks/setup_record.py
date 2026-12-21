import os, platform, sqlite3
from importlib.metadata import version, PackageNotFoundError
import pyarrow.parquet as pq
import psycopg2

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
D = ROOT + r"\data"


def v(pkg):
    try:
        return version(pkg)
    except PackageNotFoundError:
        return "not installed"


print("== Software ==")
print("OS:", platform.platform())
print("Python:", platform.python_version())
for p in ["pandas", "numpy", "pyarrow", "feast", "dask", "sqlalchemy",
          "psycopg2-binary", "xgboost", "scikit-learn"]:
    print(f"{p}: {v(p)}")
print("SQLite library:", sqlite3.sqlite_version)

conn = psycopg2.connect(host="localhost", dbname="hue", user="postgres")
cur = conn.cursor()
cur.execute("select version()")
print("PostgreSQL:", cur.fetchone()[0])
for s in ["shared_buffers", "work_mem", "effective_cache_size"]:
    cur.execute(f"show {s}")
    print(f"{s}:", cur.fetchone()[0])
cur.execute("select pg_size_pretty(pg_database_size('hue'))")
print("database size:", cur.fetchone()[0])
for t in ["energy", "weather", "holidays", "house_metadata"]:
    cur.execute(f"select count(*) from {t}")
    print(f"table {t}: {cur.fetchone()[0]} rows")

print("\n== Data files ==")
for f in [r"processed\energy.parquet", r"processed\weather.parquet",
          r"processed\holidays_ext.parquet", r"processed\house_metadata.parquet",
          r"feast\entity_df.parquet"]:
    p = os.path.join(D, f)
    print(f"{f}: {pq.ParquetFile(p).metadata.num_rows} rows, "
          f"{os.path.getsize(p) / 1e6:.1f} MB")
online = ROOT + r"\feature_repo_online\data\online.db"
print(f"online store (SQLite): {os.path.getsize(online) / 1e6:.2f} MB")
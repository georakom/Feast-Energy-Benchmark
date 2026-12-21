import csv, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import psycopg2
from feast import FeatureStore

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
FD = ROOT + r"\data\feast"
run_id = int(sys.argv[1])
quick = len(sys.argv) > 2 and sys.argv[2] == "quick"

NS = [1, 10, 100, 1000]
REQS = {1: 1000, 10: 1000, 100: 500, 1000: 200}
WARM = 20
if quick:
    REQS = {n: max(20, r // 10) for n, r in REQS.items()}
    WARM = 5

FSETS = {
    3: {"weather": ["temperature"], "calendar": ["is_holiday"],
        "house": ["house_type"]},
    9: {"weather": ["temperature", "humidity", "pressure"],
        "calendar": ["is_holiday", "weekday", "is_weekend"],
        "house": ["house_type", "facing", "cover"]},
    15: {"weather": ["temperature", "humidity", "pressure"],
         "calendar": ["is_holiday", "weekday", "is_weekend"],
         "house": ["cover", "house_type", "facing", "hvac", "rental_units",
                   "ev_kwh", "has_ac", "gas_heat", "elec_heat"]},
}
VIEW = {"weather": "weather_online", "calendar": "calendar_online",
        "house": "house_online"}
STR_COLS = {"house_type", "facing", "hvac"}


def cols_of(fs):
    return fs["weather"] + fs["calendar"] + fs["house"]


# ---------- request generation ----------
energy = pd.read_parquet(ROOT + r"\data\processed\energy.parquet",
                         columns=["house", "region"])
HOUSE_REGION = {int(h): r for h, r in energy.groupby("house")["region"].first().items()}
HOUSES = sorted(HOUSE_REGION)
cal = pd.read_parquet(FD + r"\calendar.parquet", columns=["day"])
DAYS = sorted(d for d in cal["day"] if "2012-06-01" <= d <= "2020-05-20")


def make_request(rng, n):
    hs = rng.choice(HOUSES, size=n)
    ds = rng.choice(DAYS, size=n)
    return [{"house": int(h), "region": HOUSE_REGION[int(h)], "day": str(d)}
            for h, d in zip(hs, ds)]


# ---------- the four methods ----------
store = FeatureStore(repo_path=ROOT + r"\feature_repo_online")
conn = psycopg2.connect(host="localhost", dbname="hue", user="postgres")
conn.autocommit = True
cur = conn.cursor()

REFS = {k: [f"{VIEW[t]}:{c}" for t, cs in fs.items() for c in cs]
        for k, fs in FSETS.items()}


def build_sql(fs):
    wsel = ", ".join(f"ww.{c}" for c in fs["weather"])
    sel = ([f"w.{c}" for c in fs["weather"]]
           + [f"h.{c}" for c in fs["calendar"]]
           + [f"m.{c}" for c in fs["house"]])
    sel_sql = ", ".join(sel)
    return f"""
        SELECT {sel_sql}
        FROM unnest(%(regions)s::text[], %(houses)s::int[], %(days)s::date[])
             WITH ORDINALITY AS r(region, house, day, i)
        LEFT JOIN LATERAL (
            SELECT {wsel} FROM weather ww
            WHERE ww.region = r.region ORDER BY ww."timestamp" DESC LIMIT 1
        ) w ON TRUE
        LEFT JOIN holidays h ON h."date" = r.day
        LEFT JOIN house_metadata m ON m.house = r.house
        ORDER BY r.i"""


SQLS = {k: build_sql(fs) for k, fs in FSETS.items()}

_w = pd.read_parquet(FD + r"\weather.parquet",
                     columns=["region", "event_timestamp", "temperature",
                              "humidity", "pressure"])
W = (_w.sort_values("event_timestamp").groupby("region").tail(1)
       .set_index("region").to_dict("index"))
C = (pd.read_parquet(FD + r"\calendar.parquet",
                     columns=["day", "is_holiday", "weekday", "is_weekend"])
       .set_index("day").to_dict("index"))
H = (pd.read_parquet(FD + r"\house_meta.parquet",
                     columns=["house", "cover", "house_type", "facing", "hvac",
                              "rental_units", "ev_kwh", "has_ac", "gas_heat",
                              "elec_heat"])
       .set_index("house").to_dict("index"))


def prep_rows(rows):
    return rows


def prep_pg(rows):
    return {"regions": [r["region"] for r in rows],
            "houses": [r["house"] for r in rows],
            "days": [r["day"] for r in rows]}


def run_feast(p, k, fs):
    return store.get_online_features(features=REFS[k], entity_rows=p).to_dict()


def run_parquet(p, k, fs):
    w = pd.read_parquet(FD + r"\weather.parquet",
                        columns=["region", "event_timestamp"] + fs["weather"])
    w = (w.sort_values("event_timestamp").groupby("region").tail(1)
          .drop(columns="event_timestamp"))
    c = pd.read_parquet(FD + r"\calendar.parquet", columns=["day"] + fs["calendar"])
    h = pd.read_parquet(FD + r"\house_meta.parquet", columns=["house"] + fs["house"])
    req = pd.DataFrame(p)
    return (req.merge(w, on="region", how="left")
               .merge(c, on="day", how="left")
               .merge(h, on="house", how="left"))


def run_pg(p, k, fs):
    cur.execute(SQLS[k], p)
    return cur.fetchall()


def run_mem(p, k, fs):
    out = []
    for r in p:
        w = W[r["region"]]
        c = C.get(r["day"], {})
        h = H.get(r["house"], {})
        d = {}
        for col in fs["weather"]:
            d[col] = w[col]
        for col in fs["calendar"]:
            d[col] = c.get(col)
        for col in fs["house"]:
            d[col] = h.get(col)
        out.append(d)
    return out


METHODS = {"feast": (prep_rows, run_feast), "parquet": (prep_rows, run_parquet),
           "postgres": (prep_pg, run_pg), "memory": (prep_rows, run_mem)}


def to_df(name, out, k):
    cols = cols_of(FSETS[k])
    if name == "feast":
        return pd.DataFrame(out)[cols]
    if name == "parquet":
        return out[cols].reset_index(drop=True)
    if name == "postgres":
        return pd.DataFrame(out, columns=cols)
    return pd.DataFrame(out)[cols]


def same(a, b, cols):
    for c in cols:
        if c in STR_COLS:
            x = a[c].fillna("NA").astype(str).to_numpy()
            y = b[c].fillna("NA").astype(str).to_numpy()
            if not (x == y).all():
                return False
        else:
            x = pd.to_numeric(a[c], errors="coerce").to_numpy(float)
            y = pd.to_numeric(b[c], errors="coerce").to_numpy(float)
            if not np.allclose(x, y, equal_nan=True):
                return False
    return True


# ---------- correctness check before timing ----------
rng = np.random.default_rng(7)
bad = total = 0
for n in (1, 100):
    for _ in range(10):
        rows = make_request(rng, n)
        for k, fs in FSETS.items():
            ref = to_df("parquet", run_parquet(rows, k, fs), k)
            for name, (prep, run) in METHODS.items():
                if name == "parquet":
                    continue
                got = to_df(name, run(prep(rows), k, fs), k)
                total += 1
                if len(got) != len(ref) or not same(got, ref, cols_of(fs)):
                    bad += 1
                    print("MISMATCH:", name, "n", n, "features", k)
print(f"correctness check: {bad} mismatches in {total} comparisons")
if bad:
    sys.exit("Fix the mismatches before timing.")

# ---------- timing ----------
path = ROOT + r"\results\online_latency" + ("_quick" if quick else "") + ".csv"
os.makedirs(os.path.dirname(path), exist_ok=True)
need_header = not os.path.exists(path)
f_out = open(path, "a", newline="")
wr = csv.writer(f_out)
if need_header:
    wr.writerow(["run", "method", "n_entities", "n_features", "requests",
                 "p50_ms", "p95_ms", "p99_ms", "mean_ms"])

t_start = time.perf_counter()
for n in NS:
    for k, fs in FSETS.items():
        rng = np.random.default_rng(1000 * n + k)
        reqs = [make_request(rng, n) for _ in range(REQS[n] + WARM)]
        for name, (prep, run) in METHODS.items():
            prepped = [prep(r) for r in reqs]
            lat = []
            for i, p in enumerate(prepped):
                t0 = time.perf_counter()
                run(p, k, fs)
                dt = (time.perf_counter() - t0) * 1000
                if i >= WARM:
                    lat.append(dt)
            q = np.percentile(lat, [50, 95, 99])
            wr.writerow([run_id, name, n, k, len(lat), round(q[0], 3),
                         round(q[1], 3), round(q[2], 3), round(float(np.mean(lat)), 3)])
            f_out.flush()
            print(f"N={n:<5} F={k:<3} {name:<9} p50={q[0]:8.2f}  p95={q[1]:8.2f}  "
                  f"p99={q[2]:8.2f} ms", flush=True)
print(f"done in {(time.perf_counter() - t_start) / 60:.1f} min")
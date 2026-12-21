import csv, os, sys, time, warnings
from datetime import datetime, timezone
warnings.filterwarnings("ignore")
import pandas as pd
from feast import FeatureStore

ROOT = r"C:\Users\Jorjm\Documents\hue_project"
run = int(sys.argv[1])          # 0 = dry run, not saved

store = FeatureStore(repo_path=ROOT + r"\feature_repo_online")
start = datetime(2011, 1, 1, tzinfo=timezone.utc)
end = datetime(2021, 1, 1, tzinfo=timezone.utc)

t0 = time.perf_counter()
store.materialize(start_date=start, end_date=end)
sec = time.perf_counter() - t0
print(f"\nmaterialize run {run}: {sec:.1f}s")

if run > 0:
    path = ROOT + r"\results\materialize.csv"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        wr = csv.writer(f)
        if new:
            wr.writerow(["run", "seconds"])
        wr.writerow([run, round(sec, 2)])

# sanity check: one online lookup against what we expect
w = pd.read_parquet(ROOT + r"\data\feast\weather.parquet")
last = w[w["region"] == "YVR"].sort_values("event_timestamp").iloc[-1]
out = store.get_online_features(
    features=["weather_online:temperature", "house_online:house_type",
              "calendar_online:is_holiday"],
    entity_rows=[{"region": "YVR", "house": 1, "day": "2018-12-25"}],
).to_dict()
print(out)
print("expected: temperature", last["temperature"],
      "| house_type bungalow | is_holiday 1")
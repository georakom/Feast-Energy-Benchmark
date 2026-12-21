import pandas as pd
P = r"C:\Users\Jorjm\Documents\hue_project\data\processed"
w = pd.read_parquet(P + r"\weather.parquet")
y = w[w["region"] == "YVR"]
for lo, hi in [("2015-09-08 21:00", "2015-09-09 03:00"),
               ("2020-05-13 21:00", "2020-05-14 04:00")]:
    print(y[y["timestamp"].between(lo, hi)][["timestamp", "temperature"]].to_string())
    print()
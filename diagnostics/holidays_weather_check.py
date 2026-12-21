import pandas as pd, holidays
from datetime import timedelta
from dateutil.easter import easter

P = r"C:\Users\Jorjm\Documents\hue_project\data\processed"
h = pd.read_parquet(P + r"\holidays.parquet")
bc = holidays.Canada(subdiv="BC", years=range(2012, 2021))

def rule(ts):
    d = ts.date()
    if d.weekday() >= 5:
        return 0
    return int(d in bc or d == easter(d.year) + timedelta(days=1)
               or (d.month == 12 and d.day == 26))

h["rule"] = h["date"].map(rule)
bad = h[h["is_holiday"] != h["rule"]]
print(len(bad), "mismatches of", len(h))
print(bad[["date", "is_holiday", "rule"]].to_string())
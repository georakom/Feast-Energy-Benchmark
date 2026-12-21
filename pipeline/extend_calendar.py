import pandas as pd, holidays
from datetime import timedelta
from dateutil.easter import easter

P = r"C:\Users\Jorjm\Documents\hue_project\data\processed"
h = pd.read_parquet(P + r"\holidays.parquet")
print("file range:", h["date"].min().date(), "->", h["date"].max().date(), len(h))

# Does the file's weekday/weekend match plain date arithmetic?
print("weekday mismatches:", (h["weekday"] != h["date"].dt.dayofweek).sum())
print("weekend mismatches:",
      (h["is_weekend"] != (h["date"].dt.dayofweek >= 5).astype(int)).sum())

bc = holidays.Canada(subdiv="BC", years=[2019, 2020])

def is_hol(d):
    return int(d in bc or d == easter(d.year) + timedelta(days=1)
               or (d.month == 12 and d.day == 26))

new_dates = pd.date_range(h["date"].max() + pd.Timedelta(days=1), "2020-05-20")
ext = pd.DataFrame({"date": new_dates})
ext["is_holiday"] = ext["date"].dt.date.map(is_hol)
ext["weekday"] = ext["date"].dt.dayofweek.astype("int32")
ext["is_weekend"] = (ext["weekday"] >= 5).astype("int64")
print("flagged in extension:", [str(d.date()) for d in ext.loc[ext["is_holiday"] == 1, "date"]])

out = pd.concat([h, ext], ignore_index=True)
out.to_parquet(P + r"\holidays_ext.parquet", index=False)
print(len(h), "+", len(ext), "=", len(out))
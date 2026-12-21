import pandas as pd
from pathlib import Path

d = Path(r"C:\Users\Jorjm\Downloads\dataverse_files")

for name in ["Residential_1.csv", "Weather_YVR.csv", "Weather_WYJ.csv",
             "Solar.csv", "Holidays.csv"]:
    df = pd.read_csv(d / name)
    print("=" * 60)
    print(name, df.shape)
    print(df.dtypes)
    print(df.head(3))

print("=" * 60)
print(open(d / "All_Residential.txt", encoding="utf-8", errors="ignore").read()[:2000])
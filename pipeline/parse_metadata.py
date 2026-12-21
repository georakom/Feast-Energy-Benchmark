import pandas as pd
from pathlib import Path

RAW = Path(r"C:\Users\Jorjm\Downloads\dataverse_files")
OUT = Path(r"C:\Users\Jorjm\Documents\hue_project\data\processed")

lines = open(RAW / "All_Residential.txt", encoding="utf-8",
             errors="ignore").read().splitlines()
header = lines[0]
cols = ["House", "FirstReading", "LastReading", "Cover", "HouseType",
        "Facing", "Region", "RUs", "EVs", "SN", "HVAC"]
starts = [header.index(c) for c in cols]
ends = starts[1:] + [None]

rows = []
for line in lines[2:]:
    cell = line[starts[0]:ends[0]].strip()
    if not cell.isdigit():          # stop at the *** legend section
        break
    rows.append([line[s:e].strip() or None for s, e in zip(starts, ends)])

m = pd.DataFrame(rows, columns=cols)
m = m.rename(columns={"House": "house", "HouseType": "house_type",
                      "Facing": "facing", "Region": "region",
                      "HVAC": "hvac", "Cover": "cover"})
m["house"] = m["house"].astype(int)
m["cover"] = m["cover"].astype(float)
m["rental_units"] = pd.to_numeric(m["RUs"])
m["ev_kwh"] = pd.to_numeric(m["EVs"])
m = m.drop(columns=["RUs", "EVs", "SN", "FirstReading", "LastReading"])

# Blank EV means "no EV" for houses that have metadata; house 7 stays NaN
has_meta = m["house_type"].notna()
m.loc[has_meta, "ev_kwh"] = m.loc[has_meta, "ev_kwh"].fillna(0)

# Simple HVAC flags from the legend codes
h = m["hvac"].fillna("")
m["has_ac"] = (h.str.contains("FAC|PAC|HP")).astype(int).where(has_meta)
m["gas_heat"] = (h.str.contains("FAGF|IFRHG|FPG")).astype(int).where(has_meta)
m["elec_heat"] = (h.str.contains("BHE|IFRHE|FPE|HP")).astype(int).where(has_meta)

print(m.to_string())
m.to_parquet(OUT / "house_metadata.parquet", index=False)
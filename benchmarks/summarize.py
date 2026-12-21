import platform
from importlib.metadata import version
import pandas as pd

t = pd.read_csv(r"C:\Users\Jorjm\Documents\hue_project\results\timings.csv")
print(t.groupby(["method", "label"])["seconds"]
        .agg(runs="count", median="median", min="min", max="max").round(2))
print()
for (m, l), g in t.groupby(["method", "label"]):
    print(m, l, g.sort_values("run")["seconds"].tolist())
print()
print("python", platform.python_version(), "| pandas", version("pandas"),
      "| feast", version("feast"), "|", platform.platform())
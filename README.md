# feast-energy-benchmark

A small course project that tests the performance claims of [Cerar et al., *Data Model Design and Feature Management for Emerging Energy ML Pipelines*](https://arxiv.org/abs/2205.04267). The paper says the Feast feature store can take up to 99 percentage points less time than Pandas or Spark to prepare features. I rebuilt the same kind of pipeline three ways (Feast, Pandas, PostgreSQL) on the same household energy data, checked that all three produce the identical table, and then measured them.

*Everything ran on one modest laptop, so read the numbers as "what I measured here", not as a verdict on Feast in general.*

## The short version

- **Offline join of 610,949 rows:** Pandas 0.9 s, PostgreSQL 8.9 s, Feast about 180 s. In this setup Feast was the slowest by a wide margin.
- **Feast silently dropped rows** with its default settings (details below). I only caught it because I compared against Pandas and SQL.
- **Single online lookups are fine:** about 1 ms, close to PostgreSQL and roughly 45x faster than re-reading Parquet files. At 1,000 entities per request Feast falls behind.
- **Materializing the online store is cheap:** 1.6 s here.
- **About the paper's headline number:** it compares Feast's ~1 s preparation plus ~21 s subset retrieval against Pandas' 1,707 s full join. Feast doesn't join anything up front, so those are different jobs. My Pandas join of a similar size took under a second. (The paper's Pandas step also generates extra features, which mine doesn't, so I can't say how much of the gap that explains.)

## Data

HUE, the Hourly Usage of Energy dataset: 28 households in British Columbia, 2012 to 2020.

> Makonin, S. (2018). *HUE: The Hourly Usage of Energy Dataset for Buildings in British Columbia.* Harvard Dataverse. https://doi.org/10.7910/DVN/N3HGRN

The data is not in this repo. Download it from the link above.

Choices I made along the way:
- 616,055 raw hourly readings became 610,949 after dropping missing values and the duplicated daylight-saving hours.
- Weather files use hours 1-24, energy files 0-23. I mapped weather hour *h* to *h*-1 o'clock. The dataset doesn't say whether that's right, and my check couldn't tell.
- `Holidays.csv` ends in 2018 but the energy data runs to May 2020. I extended it with BC statutory holidays, Easter Monday and Dec 26. The rule matches the file's own flags on all but 8 of its 2,557 days, but the 2019-2020 flags are still my addition.
- The weather-description column is 66% empty, so I dropped it. House 7 has no building metadata.
- All three methods use the same weather rule: the latest reading from the same day, at most 2 hours old. That comes from how I had to key Feast. It leaves 577 rows without weather.

## Results

Raw numbers for everything below are in `results/`.

### Offline join

Timed from nothing in memory to the finished table as a DataFrame. Pandas includes reading the Parquet files. PostgreSQL excludes the one-time load (about 78 s). Feast excludes `feast apply`.

| Method | Median of 5 runs | Range |
|---|---|---|
| Pandas | 0.88 s | 0.83 - 1.79 s |
| PostgreSQL | 8.94 s | 8.81 - 10.12 s |
| Feast, one call per house (28 calls) | 179.5 s | 174.5 - 184.1 s |

### Feast silently returns fewer rows

I asked Feast for 20,000 rows and 15 features in one call:

| Feature view listed first | Rows returned |
|---|---|
| weather (key: region + day) | 16,371 |
| calendar (key: day) | 16,055 |
| house metadata (key: house) | 20,000 |
| one call per house | 20,000 |

In each case the number of rows equals the number of distinct (first view's key, timestamp) pairs in the request, so entity rows that share both collapse into one. There is no error or warning (Feast 0.69.0, file-based offline store). Listing the house view first, or calling per house, returns everything with 0 mismatches against SQL. The paper's own example keys on a household ID, which would probably avoid this. The paper doesn't mention it.

Point-in-time correctness otherwise held up: 901 probe lookups (exact time, 30 minutes later, 1 second earlier, before the first reading) were all right, with no lookahead. The full Feast table matches Pandas and SQL on all 610,949 rows.

### One call instead of 28

The house-first single call works on the full table, but it's slower and memory-hungry:

| Run | Time | Peak memory |
|---|---|---|
| 1 | 499.7 s | 3.9 GB |
| 2 | 403.7 s | 4.6 GB |
| 3 | 437.4 s | 5.6 GB |
| 4 | 448.5 s | 4.7 GB |

The median is about 443 s, 2.5x the loop. Peak memory varies a lot between runs on a laptop with 6.9 GB, so the loop is the version I report as the main Feast number.

### Online serving latency

Feast with the SQLite online store vs. PostgreSQL (one query per request), re-reading the Parquet files on every request, and an in-memory dict as the floor. Everything runs in one process with no network. Each cell is 200-1,000 requests after 20 warm-ups, repeated in 3 full runs, and the table shows the median across runs. 9 features, p50 / p99 in ms:

| Entities per request | Feast | PostgreSQL | Parquet re-read | In-memory |
|---|---|---|---|---|
| 1 | 1.2 / 1.8 | 1.0 / 1.6 | 56 / 70 | 0.00 / 0.01 |
| 10 | 2.7 / 4.3 | 1.3 / 1.8 | 56 / 74 | 0.03 / 0.05 |
| 100 | 12.8 / 23.3 | 3.7 / 4.7 | 56 / 72 | 0.16 / 0.22 |
| 1000 | 98 / 182 | 22 / 25 | 58 / 74 | 1.7 / 2.3 |

Feast also slows down with more features (1,000 entities: p50 of 75, 98 and 122 ms for 3, 9 and 15 features), while PostgreSQL barely moves (21 to 24 ms). Feast's time includes converting the response to a Python dict, and PostgreSQL returns raw tuples, which probably flatters PostgreSQL a bit.

### Materialization

`feast materialize` over the whole date range into SQLite, each run from an empty store: median 1.56 s over 5 runs (1.55 - 1.74 s). Materialization keeps only the latest row per key, so it writes 2 weather rows, 28 house rows and 3,063 calendar rows. Most of the time is scanning. That says something about my key design, not about loading 611k rows into an online store.

## Setup

- Laptop: AMD Ryzen 5 3500U (4 cores / 8 threads), 6.9 GB RAM, Windows 11, High performance power plan. Background processes used a large share of the RAM during all measurements.
- Python 3.13.2, pandas 2.3.3, Feast 0.69.0 (its file offline store runs on Dask 2026.11.0), PostgreSQL 17.5 with default settings, SQLite 3.45.3.
- Data: the Parquet files are 1-3 MB each, and the PostgreSQL database is 73 MB.
- The paper used a Ryzen 5 3600 with 32 GB, so absolute times aren't comparable.

## What this doesn't cover

- The online store is SQLite. The paper expects a hot store like Redis to do better, and I didn't test that.
- The data is tiny, so the "re-read Parquet" baseline looks better than it would at scale.
- I didn't reproduce the paper's XGBoost accuracy experiment (its Table 3) or the Spark pipeline.
- The loop's peak memory wasn't measured, and the 50k/150k/300k scaling check was one run each.

## Layout and running it

```
pipeline/      data cleaning, Feast and PostgreSQL loading
benchmarks/    timing scripts
checks/        correctness checks and the setup record
diagnostics/   one-off investigations (weather gaps, holiday rule)
feature_repo/ feature_repo_online/   Feast definitions (offline / online)
results/       raw timings and outputs behind every number above
```

Written on Windows (PowerShell). The scripts use absolute paths, so before running anything, replace `C:\Users\Jorjm\Documents\hue_project` (project folder) and `C:\Users\Jorjm\Downloads\dataverse_files` (raw data) in all files (VS Code: Ctrl+Shift+H). Run everything from the project root.

```powershell
pip install -r requirements.txt

python pipeline\build_parquet.py
python pipeline\parse_metadata.py
python pipeline\extend_calendar.py
python pipeline\prep_feast_data.py

mkdir feature_repo\data
cd feature_repo; feast apply; cd ..
python pipeline\retrieve_by_house.py       # full Feast result, one call per house

# create an empty PostgreSQL database called hue, then:
$env:PGPASSWORD = '<your password>'
python pipeline\load_postgres.py
python checks\sql_join.py
python checks\pandas_baseline.py

python benchmarks\benchmark.py pandas 5    # also: sql 5, feast 5
python benchmarks\summarize.py
```

Online part:

```powershell
mkdir feature_repo_online\data
cd feature_repo_online
for ($i = 1; $i -le 5; $i++) {
    Remove-Item data\registry.db, data\online.db -ErrorAction SilentlyContinue
    feast apply
    python ..\benchmarks\time_materialize.py $i
}
cd ..
python benchmarks\bench_online.py 1        # then 2 and 3
python benchmarks\summarize_online.py
```

Extra checks:

```powershell
python checks\offline_correctness.py
python benchmarks\feast_single_call.py 0   # raise LIMIT_MB in the script if it aborts
python checks\setup_record.py
```
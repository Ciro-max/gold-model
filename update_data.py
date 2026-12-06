"""Download the latest data for the Gold Value and Trend Model and write data.json.

Uses only the Python standard library. Sources:
  - Gold monthly averages: github.com/datasets/gold-prices
  - CPI, M2, 10-year yield, T-bills, dollar index: FRED (St. Louis Fed), public CSV, no key needed

If anything looks wrong, the script stops with an error and leaves the old data.json in place,
so the website keeps working with the last good data.

Test without internet:  python update_data.py --offline <folder with ID.csv files and gold.csv>
"""
import csv, io, json, sys, os, datetime, urllib.request

GOLD_URL = "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
MONTHLY = ["CPIAUCSL", "GS10", "TB3MS", "M2SL", "TWEXBMTH", "TWEXBGSMTH"]
DAILY = ["DGS10", "DTWEXBGS"]
START = "1972-01"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
OFFLINE = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--offline" else None


def get(url, name):
    if OFFLINE:
        with open(os.path.join(OFFLINE, name), encoding="utf-8") as f:
            return f.read()
    last = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "gold-model-updater/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # retry network hiccups
            last = e
    raise RuntimeError(f"Could not download {url}: {last}")


def parse(text, monthly=True):
    """Return {date: float}. Handles FRED's blank or '.' missing values."""
    rows = list(csv.reader(io.StringIO(text)))
    out = {}
    for r in rows[1:]:
        if len(r) < 2 or r[1].strip() in ("", "."):
            continue
        key = r[0][:7] if monthly else r[0][:10]
        out[key] = float(r[1])
    if not out:
        raise RuntimeError("A data file came back empty")
    return out


def months(a, b):
    y, m = int(a[:4]), int(a[5:])
    while f"{y:04d}-{m:02d}" <= b:
        yield f"{y:04d}-{m:02d}"
        m += 1
        if m == 13:
            y, m = y + 1, 1


def fill(series, dates, interpolate=False):
    """Align to dates: fill gaps inside by interpolation (or carry forward) and carry the last value forward."""
    vals = [series.get(d) for d in dates]
    known = [i for i, v in enumerate(vals) if v is not None]
    if not known:
        return vals
    for i in range(known[0], len(vals)):
        if vals[i] is None:
            nxt = next((k for k in known if k > i), None)
            prv = max(k for k in known if k < i)
            if interpolate and nxt is not None:
                vals[i] = vals[prv] + (vals[nxt] - vals[prv]) * (i - prv) / (nxt - prv)
            else:
                vals[i] = vals[prv]
    return vals


def main():
    gold = parse(get(GOLD_URL, "gold.csv"))
    fred = {s: parse(get(FRED_URL.format(s), s + ".csv")) for s in MONTHLY}
    daily = {s: parse(get(FRED_URL.format(s), s + ".csv"), monthly=False) for s in DAILY}

    end = max(gold)
    dates = list(months(START, end))
    g = [gold.get(d) for d in dates]
    if any(v is None for v in g):
        raise RuntimeError("Gold data has missing months")

    cpi = fill(fred["CPIAUCSL"], dates, interpolate=True)
    gs10 = fill(fred["GS10"], dates)
    tb = fill(fred["TB3MS"], dates)
    m2 = fill(fred["M2SL"], dates, interpolate=True)
    # Dollar: old broad index (1973-2005) rescaled to join the new broad index (2006 onward)
    old, new = fred["TWEXBMTH"], fred["TWEXBGSMTH"]
    k = new["2006-01"] / old["2006-01"]
    usd_raw = {d: v * k for d, v in old.items() if d < "2006-01"}
    usd_raw.update({d: v for d, v in new.items() if d >= "2006-01"})
    usd = fill(usd_raw, dates)

    def last(d):
        key = max(d)
        return d[key], key

    cpi_v, cpi_d = last(fred["CPIAUCSL"])
    m2_v, m2_d = last(fred["M2SL"])
    y_v, y_d = last(daily["DGS10"])
    u_v, u_d = last(daily["DTWEXBGS"])
    i_cpi = dates.index(cpi_d) if cpi_d in dates else None
    cpi_prev = cpi[i_cpi - 12] if i_cpi is not None and i_cpi >= 12 else None  # gap-filled series
    infl = (cpi_v / cpi_prev - 1) * 100 if cpi_prev else None

    data = {
        "dates": dates,
        "gold": [round(v, 2) for v in g],
        "cpi": [None if v is None else round(v, 3) for v in cpi],
        "gs10": [None if v is None else round(v, 2) for v in gs10],
        "usd": [None if v is None else round(v, 3) for v in usd],
        "tb": [None if v is None else round(v, 2) for v in tb],
        "m2": [None if v is None else round(v, 1) for v in m2],
        "latest": {
            "gold": g[-1], "goldDate": end,
            "cpi": cpi_v, "cpiDate": cpi_d, "inflation": None if infl is None else round(infl, 2),
            "m2": m2_v, "m2Date": m2_d,
            "gs10": y_v, "gs10Date": y_d,
            "usd": round(u_v, 2), "usdDate": u_d,
            "updated": datetime.date.today().isoformat(),
        },
    }

    # ---- safety checks: never publish broken data ----
    n = len(dates)
    for key in ["cpi", "gs10", "usd", "tb", "m2"]:
        if any(v is None for v in data[key][12:]):
            raise RuntimeError(f"{key} has gaps after 1973")
    if any(v <= 0 for v in g) or any(v <= 0 for v in data["cpi"][12:]):
        raise RuntimeError("Non-positive prices found")
    if n < 600:
        raise RuntimeError("Too few months of data")
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            prev = json.load(f)
        if n < len(prev["dates"]):
            raise RuntimeError("New data is shorter than the old data")
    for i in range(1, n):
        if abs(g[i] / g[i - 1] - 1) > 0.5:
            raise RuntimeError(f"Implausible gold jump at {dates[i]}")

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"OK: {n} months, {dates[0]} to {end}; latest CPI {cpi_d}, M2 {m2_d}, 10y {y_d}, USD {u_d}")


if __name__ == "__main__":
    main()

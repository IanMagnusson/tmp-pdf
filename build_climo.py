import csv, statistics
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from astral import Observer
from astral.sun import sun

LAT, LON = 47.6062, -122.3321
TZ = ZoneInfo("America/Los_Angeles")
Y0, Y1 = 2005, 2024  # 20 complete years (NOAA SeaTac ends 2025-02-06)
YEARS = list(range(Y0, Y1 + 1))

# --- read raw NOAA GHCN-Daily, QC-filtered ---
raw = {}  # "YYYYMMDD" -> {TMAX,TMIN,PRCP} (raw tenths)
with open("seatac.csv") as f:
    r = csv.reader(f); next(r)
    for row in r:
        _id, d, el, val, mflag, qflag, sflag, _obs = row
        if el not in ("TMAX", "TMIN", "PRCP"):
            continue
        if qflag.strip():           # failed a quality check -> drop
            continue
        y = int(d[:4])
        if y < Y0 or y > Y1:
            continue
        raw.setdefault(d, {})[el] = int(val)

def day_hi(ds):     # daily high degC = TMAX in tenths /10
    v = raw.get(ds, {})
    return round(v["TMAX"] / 10.0, 1) if "TMAX" in v else None
def day_lo(ds):     # daily low degC = TMIN in tenths /10
    v = raw.get(ds, {})
    return round(v["TMIN"] / 10.0, 1) if "TMIN" in v else None
def day_prcp(ds):   # precip mm = tenths /10
    v = raw.get(ds, {})
    return round(v["PRCP"] / 10.0, 1) if "PRCP" in v else None

# --- leap-year calendar (366 slots) ---
base = date(2024, 1, 1)
days = [base + timedelta(days=k) for k in range(366)]
obs = Observer(latitude=LAT, longitude=LON)
def sunset_hours(dt):
    s = sun(obs, date=dt, tzinfo=TZ)["sunset"]
    return round(s.hour + s.minute / 60.0 + s.second / 3600.0, 3)

M_FROM, M_TO = 3, 8
CLIMO = []
for i, dt in enumerate(days):
    mm, dd = dt.month, dt.day
    entry = {"i": i, "m": mm - 1, "d": dd, "ss": sunset_hours(dt)}
    if M_FROM <= mm - 1 <= M_TO:
        # per-year arrays aligned to YEARS (null where missing); Feb 29 not in window
        hi = []; lo = []; p = []
        for y in YEARS:
            ds = f"{y:04d}{mm:02d}{dd:02d}"
            hi.append(day_hi(ds)); lo.append(day_lo(ds)); p.append(day_prcp(ds))
        entry["hi"] = hi; entry["lo"] = lo; entry["p"] = p
    CLIMO.append(entry)

# --- emit JS source: YEARS + CLIMO ---
def num(x):
    if x is None: return "null"
    if isinstance(x, float) and x == int(x): return str(int(x)) if False else str(x)
    return str(x)
def arr(a): return "[" + ",".join(num(x) for x in a) + "]"
def fmt_entry(e):
    parts = [f'i:{e["i"]}', f'm:{e["m"]}', f'd:{e["d"]}', f'ss:{e["ss"]}']
    if "hi" in e:
        parts.append("hi:" + arr(e["hi"]))
        parts.append("lo:" + arr(e["lo"]))
        parts.append("p:" + arr(e["p"]))
    return "{" + ",".join(parts) + "}"

with open("climo_array.txt", "w") as f:
    f.write("[\n")
    f.write(",\n".join("  " + fmt_entry(e) for e in CLIMO))
    f.write("\n]")
with open("years.txt", "w") as f:
    f.write("[" + ",".join(str(y) for y in YEARS) + "]")

# --- sanity: replicate the default (all 20 years) aggregation ---
toF = lambda c: c * 9 / 5 + 32
MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
win = [e for e in CLIMO if "hi" in e]
agg = []
for e in win:
    ts = [(h + l) / 2.0 for h, l in zip(e["hi"], e["lo"]) if h is not None and l is not None]
    ps = [v for v in e["p"] if v is not None]
    agg.append({"m": e["m"], "d": e["d"], "i": e["i"],
                "mean": statistics.fmean(ts), "sd": statistics.stdev(ts),
                "n": len(ts), "pmean": statistics.fmean(ps) if ps else 0.0,
                "ss": e["ss"]})
annual = statistics.fmean(toF(a["mean"]) for a in agg)
warm = max(agg, key=lambda a: a["mean"]); cold = min(agg, key=lambda a: a["mean"])
latest = max(CLIMO, key=lambda e: e["ss"])
lbl = lambda a: f'{MONTHS[a["m"]]} {a["d"]}'
print("=== SANITY (default = all", len(YEARS), "years) ===")
print(f"Apr-Sep mean:  {annual:.1f} F")
print(f"warmest day:   {lbl(warm)}  {toF(warm['mean']):.1f} F")
print(f"coldest day:   {lbl(cold)}  {toF(cold['mean']):.1f} F")
print(f"latest sunset: {MONTHS[latest['m']]} {latest['d']}  {latest['ss']:.3f}h")
for m in range(3, 9):
    v = statistics.fmean(a["pmean"] for a in agg if a["m"] == m)
    print(f"  daily-mean precip {MONTHS[m]}: {v:.2f} mm")
print("entries:", len(CLIMO), " window:", len(win))

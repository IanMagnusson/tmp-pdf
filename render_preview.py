# -*- coding: utf-8 -*-
"""Static PNG preview of the Seattle climatology viz (default state:
Mid base, all 20 years, degF). Mirrors the React/Recharts design."""
import json, statistics
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap

import re
raw = open("climo_array.txt").read()
CLIMO = json.loads(re.sub(r'([a-z]+):', r'"\1":', raw))
YEARS = json.load(open("years.txt"))
toF = lambda c: c * 9 / 5 + 32

WIN = [r for r in CLIMO if 3 <= r["m"] <= 8 and "hi" in r]
xs, mean, sd, ss = [], [], [], []
pmean = []
for r in WIN:
    ts = [(h + l) / 2 for h, l in zip(r["hi"], r["lo"]) if h is not None and l is not None]
    ps = [v for v in r["p"] if v is not None]
    xs.append(r["i"]); mean.append(toF(statistics.fmean(ts)))
    sd.append(statistics.stdev(ts) * 9 / 5); ss.append(r["ss"]); pmean.append(statistics.fmean(ps))
xs = np.array(xs); mean = np.array(mean); sd = np.array(sd); ss = np.array(ss)

# weekly precip: 7-day chunks, total on center day
bars_x, bars_h = [], []
for c in range(0, len(WIN), 7):
    chunk = pmean[c:c + 7]
    total = round(sum(chunk), 1)
    center = c + len(chunk) // 2
    bars_x.append(xs[center]); bars_h.append(total)
bars_x = np.array(bars_x); bars_h = np.array(bars_h)

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
# month boundaries (first-of-month index) within window
bounds = {}
for r in WIN:
    bounds.setdefault(r["m"], r["i"])
border = sorted(bounds.values())
xmax = max(xs) + 1
centers = [(border[k] + (border[k + 1] if k + 1 < len(border) else xmax)) / 2 for k in range(len(border))]
mnames = [MONTHS[m] for m in sorted(bounds)]

BG = "#0b1418"; PANEL = "#0f1c23"
fig = plt.figure(figsize=(9.2, 5.2), dpi=150)
fig.patch.set_facecolor(BG)
ax = fig.add_axes([0.075, 0.13, 0.85, 0.74]); ax.set_facecolor(PANEL)
axr = ax.twinx()

# precip bars (behind), scaled so tallest ~36% of temp-axis height
ylo, yhi = mean.min() - sd.max() - 2, mean.max() + sd.max() + 2
pscale = (yhi - ylo) * 0.36 / bars_h.max()
ax.bar(bars_x, bars_h * pscale, bottom=ylo, width=2.4, color="#4f86b8",
       alpha=0.55, zorder=1, edgecolor="none")

# +/-1 sigma band
ax.fill_between(xs, mean - sd, mean + sd, color="#5fd0c4", alpha=0.13, zorder=2, linewidth=0)

# sunset dashed violet on right axis
axr.plot(xs, ss, color="#b794f6", lw=1.8, ls=(0, (5, 4)), zorder=3)

# gradient temp line (amber high -> teal -> blue low), colored by value
cmap = LinearSegmentedColormap.from_list("t", ["#5aa9f0", "#5fd0c4", "#f4a259"])
pts = np.array([xs, mean]).T.reshape(-1, 1, 2)
segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
norm = plt.Normalize(mean.min(), mean.max())
lc = LineCollection(segs, cmap=cmap, norm=norm, lw=2.6, zorder=4)
lc.set_array((mean[:-1] + mean[1:]) / 2)
ax.add_collection(lc)

ax.set_xlim(border[0], xmax); ax.set_ylim(ylo, yhi)
axr.set_ylim(ss.min() - 0.4, ss.max() + 0.4)

# temp ticks
for s in ax.spines.values(): s.set_visible(False)
for s in axr.spines.values(): s.set_visible(False)
ax.tick_params(colors="#9fb3ba", labelsize=9, length=0)
ax.set_yticks(np.arange(45, 76, 5)); ax.set_yticklabels([f"{v}°" for v in range(45, 76, 5)])
# month boundary gridlines + centered labels
for b in border:
    ax.axvline(b, color="white", alpha=0.06, lw=1, zorder=0)
ax.set_xticks(centers); ax.set_xticklabels(mnames, color="#c2d2d8", fontsize=11)
ax.tick_params(axis="x", length=0)
ax.grid(axis="y", color="white", alpha=0.05)

# sunset clock ticks on right
def clock(h):
    hr = int(h); mn = round((h - hr) * 60)
    if mn == 60: hr += 1; mn = 0
    ap = "p" if hr >= 12 else "a"; hh = hr % 12 or 12
    return f"{hh}:{mn:02d}{ap}"
st = np.arange(np.floor(ss.min() * 2) / 2, ss.max() + 0.5, 0.5)
axr.set_yticks(st); axr.set_yticklabels([clock(h) for h in st])
axr.tick_params(colors="#c4a6ef", labelsize=9, length=0)

fig.text(0.075, 0.93, "Seattle’s warm half, April–September", color="#e8eef0",
         fontsize=15, fontweight="bold")
fig.text(0.075, 0.895, "daily-temperature midpoint · 2005–2024 (20 yrs) · ±1σ band · "
         "sunset (violet) · weekly rain (bars)", color="#8aa0a8", fontsize=8.5)
fig.text(0.925, 0.045, "NOAA GHCN-Daily · static preview of the React artifact",
         color="#5d7480", fontsize=7.5, ha="right")
fig.savefig("seattle-climatology-preview.png", facecolor=BG)
print("wrote seattle-climatology-preview.png")

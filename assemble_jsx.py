# -*- coding: utf-8 -*-
arr = open("climo_array.txt").read().strip()
years = open("years.txt").read().strip()

HEAD = '''import React, { useMemo, useState } from "react";
import {
  ComposedChart,
  Area,
  Line,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

// Calendar years available in the embedded record (one column per year in hi[]/lo[]/p[]).
const YEARS = __YEARS__;
const MIN_YEAR = YEARS[0];
const MAX_YEAR = YEARS[YEARS.length - 1];

// Per day-of-year (leap calendar, 366 slots). Window days (Apr-Sep) carry the raw
// per-year arrays hi[] (daily high, degC), lo[] (daily low, degC) and p[] (precip, mm)
// aligned to YEARS, with null where a day is missing. The climatology (mean/sd of the
// chosen base + weekly precip) is computed at render time from whichever year span the
// sliders select. ss is the astronomical sunset (local decimal hours), year-independent.
const CLIMO = __CLIMO__;

const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const toF = (c) => c * 9 / 5 + 32;

// Window: April (m=3) through September (m=8), inclusive. These are the days that
// carry per-year hi[]/lo[]/p[] arrays, so we key the whole window off their presence.
const M_FROM = 3, M_TO = 8;
const WINDOW = CLIMO.filter((r) => r.m >= M_FROM && r.m <= M_TO && r.hi);

// What the temperature line is built from: daily high, the high/low midpoint, or the low.
const BASE_INFO = {
  high: { label: "high", desc: "the daytime high" },
  mid: { label: "temperature", desc: "the midpoint of the day\\u2019s high and low" },
  low: { label: "low", desc: "the overnight low" },
};

// Month bands: each month's first-of-month index (boundary), a centered label
// position, and the next boundary so the last band has a right edge to close on.
const MONTH_BANDS = (() => {
  const by = {}; const order = [];
  for (const r of WINDOW) {
    if (!(r.m in by)) { by[r.m] = { start: r.i, idxs: [] }; order.push(r.m); }
    by[r.m].idxs.push(r.i);
  }
  const bands = order.map((m) => {
    const o = by[m];
    return { m, start: o.start, end: o.idxs[o.idxs.length - 1], name: MONTHS[m] };
  });
  // close the final band one day past the last observation (~Oct 1)
  for (let k = 0; k < bands.length; k++) {
    bands[k].next = k + 1 < bands.length ? bands[k + 1].start : bands[k].end + 1;
    bands[k].center = (bands[k].start + bands[k].next) / 2;
  }
  return bands;
})();
const X_MIN = WINDOW[0].i;
const X_MAX = MONTH_BANDS[MONTH_BANDS.length - 1].next; // one day past Sep 30
const BOUND_TICKS = MONTH_BANDS.map((b) => b.start).concat(X_MAX); // 1st of each month + closing edge
const LABEL_TICKS = MONTH_BANDS.map((b) => b.center);
const CENTER_NAME = Object.fromEntries(MONTH_BANDS.map((b) => [b.center, b.name]));

// "Nice" round step so the axis lands on clean numbers with ~8 ticks.
function niceStep(span, target) {
  const rough = span / target;
  const pow = Math.pow(10, Math.floor(Math.log10(rough)));
  return ([1, 2, 2.5, 5, 10].map((c) => c * pow).find((c) => c >= rough)) || 10 * pow;
}
function buildYAxis(lo, hi) {
  const step = niceStep(hi - lo, 9);
  const dmin = Math.floor(lo / step) * step;
  const dmax = Math.ceil(hi / step) * step;
  const ticks = [];
  for (let v = dmin; v <= dmax + 1e-9; v += step) ticks.push(Math.round(v * 100) / 100);
  return { domain: [dmin, dmax], ticks };
}

// Sample standard deviation (ddof = 1) over a list of numbers.
function sampleStd(a) {
  const n = a.length;
  if (n < 2) return 0;
  const mean = a.reduce((s, x) => s + x, 0) / n;
  const v = a.reduce((s, x) => s + (x - mean) * (x - mean), 0) / (n - 1);
  return Math.sqrt(v);
}

export default function SeattleClimatology() {
  const [unit, setUnit] = useState("F");
  // Which daily temperature to chart: "high", "mid" (default), or "low".
  const [base, setBase] = useState("mid");
  // Slider state: how many years to include, and the most recent year included.
  const [nYears, setNYears] = useState(YEARS.length);
  const [endYear, setEndYear] = useState(MAX_YEAR);

  const { data, summary, yDomain, yTicks, ssDomain, ssTicks, precipMax, span } = useMemo(() => {
    const conv = (c) => (c === null ? null : unit === "F" ? toF(c) : c);
    const convSpread = (c) => (unit === "F" ? c * 9 / 5 : c);

    // Resolve the selected span; clamp the start to the earliest year on record.
    const startYear = Math.max(MIN_YEAR, endYear - nYears + 1);
    const effYears = endYear - startYear + 1;
    const cols = [];
    for (let k = 0; k < YEARS.length; k++) if (YEARS[k] >= startYear && YEARS[k] <= endYear) cols.push(k);

    // Aggregate each window day across the selected years, building the per-year
    // base temperature from high / midpoint / low as the toggle dictates.
    const agg = WINDOW.map((r) => {
      const ts = [], ps = [];
      for (const k of cols) {
        const h = r.hi[k], l = r.lo[k];
        let tv = null;
        if (base === "high") tv = h;
        else if (base === "low") tv = l;
        else if (h !== null && h !== undefined && l !== null && l !== undefined) tv = (h + l) / 2;
        if (tv !== null && tv !== undefined) ts.push(tv);
        const pv = r.p[k]; if (pv !== null && pv !== undefined) ps.push(pv);
      }
      const meanC = ts.length ? ts.reduce((s, x) => s + x, 0) / ts.length : null;
      const sdC = sampleStd(ts);
      const pmean = ps.length ? ps.reduce((s, x) => s + x, 0) / ps.length : 0;
      return { i: r.i, m: r.m, d: r.d, n: ts.length, meanC, sdC, pmean, ss: r.ss };
    });

    // Weekly precip: consecutive 7-day chunks in window order. weekTotal on every
    // day (pw, tooltip) and on the week's center day only (pb, drives the bar).
    for (let c = 0; c < agg.length; c += 7) {
      const chunk = agg.slice(c, c + 7);
      const total = Math.round(chunk.reduce((s, e) => s + e.pmean, 0) * 10) / 10;
      const center = chunk[Math.floor(chunk.length / 2)];
      for (const e of chunk) e.pw = total;
      center.pb = total;
    }

    // Convert to display units and assemble chart rows.
    const data = agg.map((e) => {
      const m = conv(e.meanC);
      const sd = convSpread(e.sdC);
      return { i: e.i, m: e.m, d: e.d, n: e.n, mean: m, sd, range: m === null ? [null, null] : [m - sd, m + sd], ss: e.ss, pw: e.pw, pb: e.pb };
    });

    const warmest = data.reduce((a, b) => (b.mean > a.mean ? b : a), data[0]);
    const coldest = data.reduce((a, b) => (b.mean < a.mean ? b : a), data[0]);
    const annual = data.reduce((s, d) => s + d.mean, 0) / data.length;
    const avgSpread = data.reduce((s, d) => s + d.sd, 0) / data.length;
    let lo = Infinity, hi = -Infinity;
    for (const d of data) { lo = Math.min(lo, d.range[0]); hi = Math.max(hi, d.range[1]); }
    const { domain, ticks } = buildYAxis(lo, hi);
    // Sunset axis: snap to half-hour marks spanning the data.
    let sLo = Infinity, sHi = -Infinity;
    for (const d of data) { sLo = Math.min(sLo, d.ss); sHi = Math.max(sHi, d.ss); }
    const sdMin = Math.floor(sLo * 2) / 2;
    const sdMax = Math.ceil(sHi * 2) / 2;
    const sTicks = [];
    for (let v = sdMin; v <= sdMax + 1e-9; v += 0.5) sTicks.push(Math.round(v * 100) / 100);
    // Precip bars: scale so the tallest week reaches ~36% of plot height.
    let pMax = 0;
    for (const d of data) if (d.pb !== undefined) pMax = Math.max(pMax, d.pb);
    const precipMax = pMax > 0 ? pMax / 0.36 : 1;
    return {
      data, yDomain: domain, yTicks: ticks,
      ssDomain: [sdMin, sdMax], ssTicks: sTicks, precipMax,
      summary: { warmest, coldest, annual, avgSpread },
      span: { startYear, endYear, effYears },
    };
  }, [unit, base, nYears, endYear]);

  // Decimal hours -> "7:30p" clock label.
  const clock = (h) => {
    let hr = Math.floor(h), mn = Math.round((h - hr) * 60);
    if (mn === 60) { hr += 1; mn = 0; }
    const ampm = hr >= 12 ? "p" : "a";
    let hh = hr % 12; if (hh === 0) hh = 12;
    return `${hh}:${String(mn).padStart(2, "0")}${ampm}`;
  };

  const u = `°${unit}`;
  const fmt = (v, dp = 1) => (v === undefined || v === null ? "—" : v.toFixed(dp));
  const dateLabel = (d) => `${MONTHS[d.m]} ${d.d}`;
  const yearWord = span.effYears === 1 ? "year" : "years";
  const baseInfo = BASE_INFO[base];

  const CustomTooltip = ({ active, payload }) => {
    if (!active || !payload || !payload.length) return null;
    const p = payload[0].payload;
    if (p.mean === undefined) return null;
    return (
      <div style={tip.box}>
        <div style={tip.date}>{dateLabel(p)}</div>
        <div style={tip.big}>{fmt(p.mean)}<span style={tip.unit}>{u}</span></div>
        <div style={tip.row}>typical range&nbsp;<span style={tip.mono}>{fmt(p.mean - p.sd)} – {fmt(p.mean + p.sd)}{u}</span></div>
        <div style={tip.row}>± 1 std&nbsp;<span style={tip.mono}>{fmt(p.sd)}{u}</span></div>
        <div style={{ ...tip.row, color: "#8fb8e0" }}>this week&nbsp;<span style={{ ...tip.mono, color: "#bcd6f0" }}>{p.pw} mm rain</span></div>
        <div style={{ ...tip.row, color: "#c4a6ef" }}>sunset&nbsp;<span style={{ ...tip.mono, color: "#d9c6f6" }}>{clock(p.ss)}</span></div>
      </div>
    );
  };

  return (
    <div style={S.page}>
      <style>{CSS}</style>

      <header style={S.header}>
        <div style={S.eyebrow}>Seattle · 47.6°N, 122.3°W · NOAA GHCN-Daily records</div>
        <h1 style={S.h1}>Seattle’s warm half,<br/>April to September</h1>
        <p style={S.sub}>
          Each point is that calendar day’s typical {baseInfo.label} across{" "}
          <span style={S.subStrong}>{span.startYear}–{span.endYear}</span> — {baseInfo.desc},
          meaned over {span.effYears} {yearWord}. The shaded envelope is ±1 standard deviation: how much a given
          date tends to swing from its norm. The dashed violet line is sunset in local Seattle
          time (right axis), and the blue bars are typical rainfall per week — Seattle’s dry
          season arriving and leaving.
        </p>
      </header>

      <div style={S.controls}>
        <div style={S.toggleGroup}>
          <div style={S.toggle} role="group" aria-label="Temperature unit">
            {["F", "C"].map((x) => (
              <button
                key={x}
                onClick={() => setUnit(x)}
                aria-pressed={unit === x}
                className="unitBtn"
                style={{ ...S.toggleBtn, ...(unit === x ? S.toggleOn : {}) }}
              >°{x}</button>
            ))}
          </div>
          <div style={S.toggle} role="group" aria-label="Temperature base">
            {[["high", "High"], ["mid", "Mid"], ["low", "Low"]].map(([k, lbl]) => (
              <button
                key={k}
                onClick={() => setBase(k)}
                aria-pressed={base === k}
                className="unitBtn"
                style={{ ...S.toggleBtn, ...(base === k ? S.toggleOn : {}) }}
              >{lbl}</button>
            ))}
          </div>
        </div>
        <div style={S.stats}>
          <Stat label="Apr–Sep mean" value={`${fmt(summary.annual)}${u}`} />
          <Stat label="warmest day" value={`${fmt(summary.warmest.mean)}${u}`} sub={dateLabel(summary.warmest)} />
          <Stat label="coldest day" value={`${fmt(summary.coldest.mean)}${u}`} sub={dateLabel(summary.coldest)} />
          <Stat label="avg ± std" value={`${fmt(summary.avgSpread)}${u}`} />
        </div>
      </div>

      <div style={S.sliders}>
        <div style={S.sliderCell}>
          <div style={S.sliderHead}>
            <span style={S.sliderLabel}>years included</span>
            <span style={S.sliderVal}>{nYears}</span>
          </div>
          <input
            type="range" className="yrSlider" aria-label="Number of years included"
            min={1} max={YEARS.length} step={1} value={nYears}
            onChange={(e) => setNYears(Number(e.target.value))}
          />
        </div>
        <div style={S.sliderCell}>
          <div style={S.sliderHead}>
            <span style={S.sliderLabel}>last year included</span>
            <span style={S.sliderVal}>{endYear}</span>
          </div>
          <input
            type="range" className="yrSlider" aria-label="Last year included"
            min={MIN_YEAR} max={MAX_YEAR} step={1} value={endYear}
            onChange={(e) => setEndYear(Number(e.target.value))}
          />
        </div>
        <div style={S.spanReadout}>
          <span style={S.spanYears}>{span.startYear}–{span.endYear}</span>
          <span style={S.spanSub}>{span.effYears} {yearWord} averaged</span>
        </div>
      </div>

      <div style={S.chartCard}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 16, right: 14, bottom: 4, left: -6 }}>
            <defs>
              <linearGradient id="meanStroke" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#f4a259" />
                <stop offset="45%" stopColor="#5fd0c4" />
                <stop offset="100%" stopColor="#5aa9f0" />
              </linearGradient>
              <linearGradient id="bandFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#f4a259" stopOpacity={0.16} />
                <stop offset="50%" stopColor="#5fd0c4" stopOpacity={0.12} />
                <stop offset="100%" stopColor="#5aa9f0" stopOpacity={0.16} />
              </linearGradient>
              <linearGradient id="precipFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#5b9bd6" stopOpacity={0.7} />
                <stop offset="100%" stopColor="#3f6f9e" stopOpacity={0.45} />
              </linearGradient>
            </defs>

            <CartesianGrid xAxisId={0} yAxisId="temp" stroke="rgba(255,255,255,0.05)" />
            {/* Boundary axis: tick marks + gridlines on the 1st of each month */}
            <XAxis
              xAxisId={0}
              dataKey="i"
              type="number"
              domain={[X_MIN, X_MAX]}
              ticks={BOUND_TICKS}
              tickFormatter={() => ""}
              tick={{ fill: "transparent", fontSize: 1 }}
              tickLine={{ stroke: "rgba(255,255,255,0.3)" }}
              tickSize={6}
              axisLine={{ stroke: "rgba(255,255,255,0.18)" }}
              interval={0}
            />
            {/* Label axis: month name centered over its span, no marks */}
            <XAxis
              xAxisId="months"
              dataKey="i"
              type="number"
              domain={[X_MIN, X_MAX]}
              ticks={LABEL_TICKS}
              tickFormatter={(i) => CENTER_NAME[i] || ""}
              tick={{ fill: "#c2d2d8", fontSize: 12.5, fontWeight: 500, fontFamily: "Space Grotesk, sans-serif" }}
              tickLine={false}
              axisLine={false}
              interval={0}
              height={22}
            />
            <YAxis
              yAxisId="temp"
              width={44}
              tick={{ fill: "#9fb3ba", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v) => `${v}°`}
              domain={yDomain}
              ticks={yTicks}
              interval={0}
              allowDecimals
            />
            <YAxis
              yAxisId="sun"
              orientation="right"
              width={52}
              tick={{ fill: "#c4a6ef", fontSize: 11, fontFamily: "JetBrains Mono, monospace" }}
              tickLine={false}
              axisLine={false}
              tickFormatter={clock}
              domain={ssDomain}
              ticks={ssTicks}
              interval={0}
            />
            <YAxis yAxisId="precip" hide domain={[0, precipMax]} />
            <Tooltip content={<CustomTooltip />} cursor={{ stroke: "rgba(255,255,255,0.25)", strokeWidth: 1 }} />
            <Bar yAxisId="precip" dataKey="pb" fill="url(#precipFill)" barSize={11} radius={[2, 2, 0, 0]} isAnimationActive={false} />
            <Area yAxisId="temp" type="monotone" dataKey="range" stroke="none" fill="url(#bandFill)" isAnimationActive={false} connectNulls />
            <Line yAxisId="sun" type="monotone" dataKey="ss" stroke="#b794f6" strokeWidth={1.8} strokeDasharray="5 4" dot={false} isAnimationActive={true} animationDuration={900} connectNulls />
            <Line yAxisId="temp" type="monotone" dataKey="mean" stroke="url(#meanStroke)" strokeWidth={2.4} dot={false} isAnimationActive={true} animationDuration={900} connectNulls />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <footer style={S.footer}>
        <span style={S.legendLine} /> daily mean
        <span style={S.legendBand} /> ±1 std
        <span style={S.legendSun} /> sunset (PDT)
        <span style={S.legendBar} /> weekly rain
        <span style={S.src}>temp + rain: NOAA GHCN-Daily (2005–2024) · sunset: astronomical</span>
      </footer>
    </div>
  );
}

function Stat({ label, value, sub }) {
  return (
    <div style={S.stat}>
      <div style={S.statLabel}>{label}</div>
      <div style={S.statValue}>{value}</div>
      <div style={S.statSub}>{sub || "\\u00A0"}</div>
    </div>
  );
}

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
.unitBtn { cursor: pointer; transition: color .15s, background .15s; }
.unitBtn:focus-visible { outline: 2px solid #5fd0c4; outline-offset: 2px; }
.yrSlider { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 3px; background: linear-gradient(90deg, #2a4250, #3a5a6e); outline: none; cursor: pointer; }
.yrSlider::-webkit-slider-thumb { -webkit-appearance: none; appearance: none; width: 15px; height: 15px; border-radius: 50%; background: #5fd0c4; border: 2px solid #0b1418; box-shadow: 0 0 0 1px rgba(95,208,196,0.5); cursor: pointer; }
.yrSlider::-moz-range-thumb { width: 15px; height: 15px; border-radius: 50%; background: #5fd0c4; border: 2px solid #0b1418; box-shadow: 0 0 0 1px rgba(95,208,196,0.5); cursor: pointer; }
.yrSlider:focus-visible { outline: 2px solid #5fd0c4; outline-offset: 4px; }
`;

const S = {
  page: {
    fontFamily: "'Space Grotesk', system-ui, sans-serif",
    background: "radial-gradient(120% 80% at 50% -10%, #16252e 0%, #0b1418 60%)",
    color: "#e8eef0",
    minHeight: "100%",
    padding: "22px 18px 18px",
    boxSizing: "border-box",
  },
  header: { maxWidth: 760, margin: "0 auto" },
  eyebrow: { fontFamily: "'JetBrains Mono', monospace", fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: "#5fd0c4", marginBottom: 12 },
  h1: { fontSize: "clamp(26px, 6vw, 40px)", lineHeight: 1.05, fontWeight: 600, margin: "0 0 12px", letterSpacing: "-0.01em" },
  sub: { fontSize: 14, lineHeight: 1.55, color: "#a9bcc3", maxWidth: 560, margin: 0 },
  subStrong: { color: "#e8eef0", fontFamily: "'JetBrains Mono', monospace", fontSize: 13 },

  controls: { maxWidth: 760, margin: "20px auto 14px", display: "flex", flexWrap: "wrap", gap: 14, alignItems: "flex-end", justifyContent: "space-between" },
  toggleGroup: { display: "flex", gap: 10, flexWrap: "wrap" },
  toggle: { display: "inline-flex", background: "#0e1c23", border: "1px solid rgba(255,255,255,0.09)", borderRadius: 10, padding: 3 },
  toggleBtn: { border: "none", background: "transparent", color: "#8aa0a8", fontFamily: "'JetBrains Mono', monospace", fontSize: 13, fontWeight: 500, padding: "7px 14px", borderRadius: 7 },
  toggleOn: { background: "#1d3240", color: "#e8eef0" },

  stats: { display: "flex", gap: 18, flexWrap: "wrap" },
  stat: { minWidth: 76 },
  statLabel: { fontFamily: "'JetBrains Mono', monospace", fontSize: 10, letterSpacing: "0.08em", textTransform: "uppercase", color: "#6f8893" },
  statValue: { fontSize: 18, fontWeight: 600, marginTop: 2, fontVariantNumeric: "tabular-nums" },
  statSub: { fontFamily: "'JetBrains Mono', monospace", fontSize: 10.5, color: "#8aa0a8", marginTop: 1 },

  sliders: {
    maxWidth: 760, margin: "0 auto 14px", display: "flex", flexWrap: "wrap", gap: "14px 22px", alignItems: "flex-end",
    background: "linear-gradient(180deg, rgba(20,32,42,0.5), rgba(11,20,24,0.5))",
    border: "1px solid rgba(255,255,255,0.06)", borderRadius: 12, padding: "12px 16px", boxSizing: "border-box",
  },
  sliderCell: { flex: "1 1 220px", minWidth: 180 },
  sliderHead: { display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 7 },
  sliderLabel: { fontFamily: "'JetBrains Mono', monospace", fontSize: 10, letterSpacing: "0.08em", textTransform: "uppercase", color: "#6f8893" },
  sliderVal: { fontFamily: "'JetBrains Mono', monospace", fontSize: 14, fontWeight: 500, color: "#5fd0c4", fontVariantNumeric: "tabular-nums" },
  spanReadout: { display: "flex", flexDirection: "column", alignItems: "flex-end", minWidth: 96, paddingBottom: 1 },
  spanYears: { fontFamily: "'JetBrains Mono', monospace", fontSize: 15, fontWeight: 500, color: "#e8eef0", fontVariantNumeric: "tabular-nums" },
  spanSub: { fontFamily: "'JetBrains Mono', monospace", fontSize: 10, color: "#6f8893", marginTop: 2, letterSpacing: "0.04em" },

  chartCard: {
    maxWidth: 760, margin: "0 auto", height: "min(52vh, 440px)", minHeight: 300,
    background: "linear-gradient(180deg, rgba(20,32,42,0.7), rgba(11,20,24,0.7))",
    border: "1px solid rgba(255,255,255,0.07)", borderRadius: 16, padding: "10px 8px 6px", boxSizing: "border-box",
  },

  footer: { maxWidth: 760, margin: "14px auto 0", display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", fontSize: 12, color: "#8aa0a8", fontFamily: "'JetBrains Mono', monospace" },
  legendLine: { width: 18, height: 2.4, borderRadius: 2, background: "linear-gradient(90deg, #5aa9f0, #5fd0c4, #f4a259)", display: "inline-block", marginRight: 2 },
  legendBand: { width: 18, height: 11, borderRadius: 3, background: "rgba(95,208,196,0.18)", border: "1px solid rgba(95,208,196,0.3)", display: "inline-block", margin: "0 2px 0 12px" },
  legendSun: { width: 18, height: 0, borderTop: "1.8px dashed #b794f6", display: "inline-block", margin: "0 2px 0 12px", verticalAlign: "middle" },
  legendBar: { width: 11, height: 11, borderRadius: 2, background: "linear-gradient(180deg, #5b9bd6, #3f6f9e)", display: "inline-block", margin: "0 2px 0 12px" },
  src: { marginLeft: "auto", color: "#5d7480" },
};

const tip = {
  box: { background: "rgba(9,16,20,0.94)", border: "1px solid rgba(95,208,196,0.3)", borderRadius: 10, padding: "10px 12px", fontFamily: "'Space Grotesk', sans-serif", boxShadow: "0 8px 24px rgba(0,0,0,0.4)" },
  date: { fontFamily: "'JetBrains Mono', monospace", fontSize: 11, letterSpacing: "0.06em", color: "#5fd0c4", textTransform: "uppercase", marginBottom: 3 },
  big: { fontSize: 22, fontWeight: 600, color: "#e8eef0", lineHeight: 1, fontVariantNumeric: "tabular-nums" },
  unit: { fontSize: 13, color: "#8aa0a8", marginLeft: 2 },
  row: { fontSize: 11.5, color: "#a9bcc3", marginTop: 5 },
  mono: { fontFamily: "'JetBrains Mono', monospace", color: "#e8eef0" },
};
'''

out = HEAD.replace("__YEARS__", years).replace("__CLIMO__", arr)
# the only intended backslash escape in the template
out = out.replace('"\\\\u00A0"', '"\\u00A0"')
with open("seattle-climatology.jsx", "w", encoding="utf-8") as f:
    f.write(out)
print("wrote seattle-climatology.jsx", len(out), "bytes")

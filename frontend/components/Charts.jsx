"use client";

import { useState } from "react";
import { money } from "../lib/format";

function buildPoints(values, width, height, pad) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  return values.map((value, index) => {
    const x = pad.l + (values.length === 1 ? innerW / 2 : (index / (values.length - 1)) * innerW);
    const y = pad.t + (1 - (value - min) / span) * innerH;
    return { x, y, value };
  });
}

export function PriceChart({ series, currency }) {
  const [hover, setHover] = useState(null);
  if (!series?.length) {
    return <p className="muted">No settled sessions were returned for this symbol.</p>;
  }

  const width = 680;
  const height = 280;
  const pad = { l: 12, r: 16, t: 16, b: 16 };
  const closes = series.map((point) => Number(point.close));
  const pts = buildPoints(closes, width, height, pad).map((point, index) => ({
    ...point,
    date: series[index].date,
  }));
  const rising = closes[closes.length - 1] >= closes[0];
  const stroke = rising ? "#1f6b45" : "#9d2c2c";
  const base = height - pad.b;
  const line = pts.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");
  const area = `${line} L ${pts[pts.length - 1].x} ${base} L ${pts[0].x} ${base} Z`;
  const low = Math.min(...closes);
  const high = Math.max(...closes);

  function onMove(event) {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * width;
    let nearest = pts[0];
    let best = Infinity;
    pts.forEach((point) => {
      const distance = Math.abs(point.x - x);
      if (distance < best) {
        best = distance;
        nearest = point;
      }
    });
    setHover(nearest);
  }

  return (
    <div className="chart-frame">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`Closing prices from ${series[0].date} to ${series[series.length - 1].date}. Last close ${money(currency, closes[closes.length - 1])}.`}
        onMouseMove={onMove}
        onMouseLeave={() => setHover(null)}
      >
        <path d={area} fill={stroke} opacity="0.12" />
        <path d={line} fill="none" stroke={stroke} strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
        {hover && (
          <>
            <line x1={hover.x} x2={hover.x} y1={pad.t} y2={base} stroke="#1c1915" strokeOpacity="0.18" />
            <circle cx={hover.x} cy={hover.y} r="4.5" fill={stroke} />
          </>
        )}
        {!hover && (
          <circle cx={pts[pts.length - 1].x} cy={pts[pts.length - 1].y} r="4.5" fill={stroke} />
        )}
      </svg>
      {hover && (
        <div
          className="chart-tip"
          style={{ left: `${(hover.x / width) * 100}%`, top: `${(hover.y / height) * 100}%` }}
        >
          {hover.date} · {money(currency, hover.value)}
        </div>
      )}
      <p className="chart-meta">
        <span>{series[0].date}</span>
        <span>Low {money(currency, low)} · High {money(currency, high)}</span>
        <span>{series[series.length - 1].date}</span>
      </p>
    </div>
  );
}

export function CandlestickChart({ series, currency }) {
  const [hover, setHover] = useState(null);
  if (!series?.length) {
    return <p className="muted">No OHLC data available for this symbol.</p>;
  }

  // Show last 60 candles maximum so they remain readable
  const candles = series.slice(-60);
  const width = 720;
  const height = 300;
  const pad = { l: 48, r: 16, t: 16, b: 32 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;

  const allValues = candles.flatMap((c) => [Number(c.high), Number(c.low)]).filter(Number.isFinite);
  const minVal = Math.min(...allValues);
  const maxVal = Math.max(...allValues);
  const span = maxVal - minVal || 1;
  // 5% padding top and bottom
  const domainLo = minVal - span * 0.05;
  const domainHi = maxVal + span * 0.05;
  const domainSpan = domainHi - domainLo;

  const yOf = (v) => pad.t + (1 - (v - domainLo) / domainSpan) * innerH;
  const candleW = Math.max(3, Math.floor(innerW / candles.length) - 2);
  const halfW = Math.floor(candleW / 2);

  // Y-axis ticks (5 evenly spaced)
  const ticks = Array.from({ length: 5 }, (_, i) => {
    const v = domainLo + (domainSpan * i) / 4;
    return { y: yOf(v), label: v >= 1000 ? `${(v / 1000).toFixed(1)}k` : v.toFixed(2) };
  });

  return (
    <div className="chart-frame">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`Candlestick chart from ${candles[0].date} to ${candles[candles.length - 1].date}`}
        onMouseLeave={() => setHover(null)}
      >
        {/* Y-axis grid lines and labels */}
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={pad.l} x2={width - pad.r} y1={t.y} y2={t.y} stroke="var(--line)" strokeWidth="0.7" strokeDasharray="3 3" />
            <text x={pad.l - 4} y={t.y + 4} textAnchor="end" fontSize="9" fill="var(--muted)">{t.label}</text>
          </g>
        ))}

        {candles.map((c, i) => {
          const open  = Number(c.open);
          const close = Number(c.close);
          const high  = Number(c.high);
          const low   = Number(c.low);

          // Guard: skip any candle with non-finite OHLC data
          if (!Number.isFinite(open) || !Number.isFinite(close) ||
              !Number.isFinite(high) || !Number.isFinite(low)) return null;

          const x = pad.l + (i / (candles.length - 1 || 1)) * innerW;

          // ── Colour: strict strict price comparison ──────────────────────
          // close > open  →  GREEN (bullish, price rose)
          // close < open  →  RED   (bearish, price fell)
          // close === open →  GREY  (doji, no net movement)
          const color = close > open ? "#00b386"
                      : close < open ? "#eb5757"
                      :                "#93a1b3";

          // ── Y-axis pixel positions ──────────────────────────────────────
          // yOf() maps price to SVG y-coordinate.
          // Higher price  →  smaller y  (nearer the top of the SVG viewport)
          // Lower  price  →  larger  y  (nearer the bottom)
          const yHigh  = yOf(high);   // topmost pixel (smallest y)
          const yLow   = yOf(low);    // bottommost pixel (largest y)

          // Body: spans from the HIGHER price to the LOWER price of open/close.
          // Because higher price = smaller y, the top of the body rect is:
          //   yOf(max(open, close))  — whichever of open/close is the higher price
          // and the bottom is:
          //   yOf(min(open, close))
          const priceBodyHigh = Math.max(open, close); // higher price  = top of body
          const priceBodyLow  = Math.min(open, close); // lower  price  = bottom of body
          const bodyTop       = yOf(priceBodyHigh);    // small y value
          const bodyBot       = yOf(priceBodyLow);     // large y value
          // Floating-point guard: ensure height is always ≥ 0 before min-height clamp
          const rawBodyH      = Math.max(0, bodyBot - bodyTop);
          const bodyH         = Math.max(2, rawBodyH); // 2px minimum so doji is visible

          const isHovered = hover?.i === i;

          return (
            <g
              key={i}
              onMouseEnter={() => setHover({ i, c, x, y: bodyTop })}
              style={{ cursor: "crosshair" }}
            >
              {/*
                Wick: single vertical line spanning the full High-to-Low range.
                y1 = yOf(high) = smallest y = top of wick (highest price point)
                y2 = yOf(low)  = largest  y = bottom of wick (lowest price point)
                The body rect sits INSIDE this wick range in all cases.
              */}
              <line
                x1={x} x2={x}
                y1={yHigh}
                y2={yLow}
                stroke={color}
                strokeWidth="1.4"
                strokeLinecap="round"
              />
              {/*
                Body rect:
                  x      = centred on the candle's x position
                  y      = bodyTop (the HIGHER price end, smaller y pixel value)
                  height = bodyH   (always positive after the guard above)
                Both bullish (green) and bearish (red) use identical shape logic.
                Only fill colour differs.
              */}
              <rect
                x={x - halfW}
                y={bodyTop}
                width={candleW}
                height={bodyH}
                fill={color}
                opacity={isHovered ? 1 : 0.88}
                rx="1"
              />
              {i % Math.max(1, Math.round(candles.length / 8)) === 0 && (
                <text
                  x={x}
                  y={height - 4}
                  textAnchor="middle"
                  fontSize="9"
                  fill="var(--muted)"
                >
                  {c.date}
                </text>
              )}
            </g>
          );
        })}

        {/* Hover crosshair */}
        {hover && (
          <line x1={hover.x} x2={hover.x} y1={pad.t} y2={height - pad.b} stroke="var(--muted)" strokeWidth="0.8" strokeDasharray="4 2" />
        )}
      </svg>

      {hover && (
        <div
          className="chart-tip candle-tip"
          style={{
            left: `${((hover.x) / width) * 100}%`,
            top:  `${((hover.y) / height) * 100}%`,
          }}
        >
          <strong>{hover.c.date}</strong>
          <span>O {money(currency, hover.c.open)}</span>
          <span>H {money(currency, hover.c.high)}</span>
          <span>L {money(currency, hover.c.low)}</span>
          <span>C {money(currency, hover.c.close)}</span>
          {hover.c.volume && <span>Vol {Number(hover.c.volume).toLocaleString()}</span>}
        </div>
      )}

      <p className="chart-meta">
        <span>{candles[0].date}</span>
        <span>
          <span className="candle-legend candle-up" /> Bullish &nbsp;
          <span className="candle-legend candle-dn" /> Bearish
        </span>
        <span>{candles[candles.length - 1].date}</span>
      </p>
    </div>
  );
}

export function CorridorChart({ series, currency, forecast, low1, high1, low2, high2, multiDay = [] }) {
  const [hover, setHover] = useState(null);
  const closes = (series || []).map((point) => Number(point.close)).filter(Number.isFinite);
  const forecastValue = Number(forecast);
  if (!closes.length || !Number.isFinite(forecastValue)) {
    return <p className="muted">The corridor appears once both the price history and the blend are in.</p>;
  }

  const width = 680;
  const height = 300;
  const pad = { l: 16, r: 40, t: 20, b: 36 };

  // Calculate domain across history and forecast corridors
  const multiCloses = (multiDay || []).map((d) => Number(d.predicted_close)).filter(Number.isFinite);
  const multiLows = (multiDay || []).map((d) => Number(d.corridor_2sigma?.low)).filter(Number.isFinite);
  const multiHighs = (multiDay || []).map((d) => Number(d.corridor_2sigma?.high)).filter(Number.isFinite);

  const domain = [
    low2, high2, low1, high1, forecastValue,
    ...closes, ...multiCloses, ...multiLows, ...multiHighs
  ].map(Number).filter(Number.isFinite);

  const min = Math.min(...domain);
  const max = Math.max(...domain);
  const span = max - min || 1;
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const yOf = (value) => pad.t + (1 - (value - min) / span) * innerH;

  const hasMulti = Array.isArray(multiDay) && multiDay.length > 1;
  const futureSteps = hasMulti ? multiDay.length : 1;
  // Divide horizontal space: history gets 70-80%, future horizon gets 20-30%
  const historyW = hasMulti ? innerW * 0.72 : innerW - 36;
  const futureW = innerW - historyW;

  const pts = closes.map((value, index) => ({
    x: pad.l + (closes.length === 1 ? 0 : (index / (closes.length - 1)) * historyW),
    y: yOf(value),
    date: series[index].date,
    value,
    isHistory: true,
  }));
  const last = pts[pts.length - 1];
  const histLine = pts.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");

  // Build future points
  const futurePts = hasMulti
    ? multiDay.map((d, idx) => {
        const x = last.x + ((idx + 1) / futureSteps) * futureW;
        const y = yOf(d.predicted_close);
        return {
          x,
          y,
          yLow1: yOf(d.corridor_1sigma?.low),
          yHigh1: yOf(d.corridor_1sigma?.high),
          yLow2: yOf(d.corridor_2sigma?.low),
          yHigh2: yOf(d.corridor_2sigma?.high),
          date: d.display_date || d.date,
          day: d.day,
          value: d.predicted_close,
          diffPct: d.predicted_change_percent,
          isFuture: true,
        };
      })
    : [
        {
          x: pad.l + innerW,
          y: yOf(forecastValue),
          yLow1: yOf(low1),
          yHigh1: yOf(high1),
          yLow2: yOf(low2),
          yHigh2: yOf(high2),
          date: "Next",
          day: 1,
          value: forecastValue,
          isFuture: true,
        },
      ];

  const up = (futurePts[futurePts.length - 1]?.value ?? forecastValue) >= closes[closes.length - 1];
  const dotColor = up ? "#1f6b45" : "#9d2c2c";
  const futureLine = `M ${last.x} ${last.y} ` + futurePts.map((p) => `L ${p.x} ${p.y}`).join(" ");

  // Multi-day corridor ribbons
  let ribbon1 = "";
  let ribbon2 = "";
  if (hasMulti) {
    const top2 = [`M ${last.x} ${last.y}`, ...futurePts.map((p) => `L ${p.x} ${p.yHigh2}`)].join(" ");
    const btm2 = futurePts.slice().reverse().map((p) => `L ${p.x} ${p.yLow2}`).join(" ");
    ribbon2 = `${top2} ${btm2} Z`;

    const top1 = [`M ${last.x} ${last.y}`, ...futurePts.map((p) => `L ${p.x} ${p.yHigh1}`)].join(" ");
    const btm1 = futurePts.slice().reverse().map((p) => `L ${p.x} ${p.yLow1}`).join(" ");
    ribbon1 = `${top1} ${btm1} Z`;
  }

  return (
    <div className="chart-frame">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`History into forecast of ${money(currency, forecastValue)}.`}
        onMouseLeave={() => setHover(null)}
      >
        {/* Shaded future corridors */}
        {hasMulti ? (
          <>
            <path d={ribbon2} fill="rgba(30,58,95,0.14)" />
            <path d={ribbon1} fill="rgba(31,107,69,0.22)" />
          </>
        ) : (
          <>
            <line x1={futurePts[0].x} x2={futurePts[0].x} y1={futurePts[0].yHigh2} y2={futurePts[0].yLow2} stroke="rgba(30,58,95,0.22)" strokeWidth="16" strokeLinecap="round" />
            <line x1={futurePts[0].x} x2={futurePts[0].x} y1={futurePts[0].yHigh1} y2={futurePts[0].yLow1} stroke="rgba(31,107,69,0.72)" strokeWidth="8" strokeLinecap="round" />
          </>
        )}

        {/* History settled line */}
        <path d={histLine} fill="none" stroke="#1e3a5f" strokeWidth="2.3" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={last.x} cy={last.y} r="3.5" fill="#1e3a5f" />

        {/* Projected future trajectory line */}
        <path d={futureLine} fill="none" stroke={dotColor} strokeWidth="2" strokeDasharray="4 4" strokeLinejoin="round" />

        {/* Future dots */}
        {futurePts.map((p) => (
          <g key={p.day} onMouseEnter={() => setHover(p)} style={{ cursor: "pointer" }}>
            <circle cx={p.x} cy={p.y} r={p.day === futureSteps ? 5.5 : 4} fill={dotColor} />
            <text x={p.x} y={height - 8} textAnchor="middle" fontSize="10" fill="#6b645b">
              {p.day === 1 ? "D1" : `D${p.day}`}
            </text>
          </g>
        ))}

        {hover && (
          <circle cx={hover.x} cy={hover.y} r="7" fill="none" stroke={dotColor} strokeWidth="2" />
        )}
      </svg>

      {hover && (
        <div
          className="chart-tip"
          style={{ left: `${(hover.x / width) * 100}%`, top: `${(hover.y / height) * 100}%` }}
        >
          Day {hover.day} ({hover.date}): {money(currency, hover.value)}
          {hover.diffPct !== undefined ? ` (${hover.diffPct > 0 ? "+" : ""}${hover.diffPct}%)` : ""}
        </div>
      )}

      <div className="legend">
        <span><i className="swatch-history" /> Settled closes</span>
        <span><i className="swatch-forecast" /> {hasMulti ? `${futureSteps}-Day Forecast Trajectory` : "Ensemble"}</span>
        <span><i className="swatch-inner" /> 1σ band</span>
        <span><i className="swatch-outer" /> 2σ band</span>
      </div>
    </div>
  );
}

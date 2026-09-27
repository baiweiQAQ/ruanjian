from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

from poly_capture.btc_feed import BTCCandle


def render_btc_kline_html(path: Path, candles: list[BTCCandle], title: str = "BTC-USD K Line") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "time": datetime.fromtimestamp(item.ts, timezone.utc).isoformat(),
            "open": item.open,
            "high": item.high,
            "low": item.low,
            "close": item.close,
            "volume": item.volume,
        }
        for item in candles
    ]
    payload = json.dumps(rows, separators=(",", ":"))
    safe_title = html.escape(title)
    path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; background: #f7f7f4; color: #202124; }}
    main {{ max-width: 1180px; margin: 0 auto; padding: 24px; }}
    h1 {{ margin: 0 0 6px; font-size: 22px; font-weight: 700; }}
    .meta {{ margin-bottom: 16px; color: #5f6368; font-size: 13px; }}
    svg {{ width: 100%; height: 620px; background: #ffffff; border: 1px solid #d8d8d2; }}
    .axis {{ stroke: #b5b5ae; stroke-width: 1; }}
    .grid {{ stroke: #ecece7; stroke-width: 1; }}
    .label {{ fill: #5f6368; font-size: 12px; }}
    .up {{ stroke: #0f8f63; fill: #0f8f63; }}
    .down {{ stroke: #c74440; fill: #c74440; }}
    .wick {{ stroke-width: 1.2; }}
    .line {{ fill: none; stroke: #2454a6; stroke-width: 1.8; }}
  </style>
</head>
<body>
<main>
  <h1>{safe_title}</h1>
  <div class="meta" id="meta"></div>
  <svg id="chart" viewBox="0 0 1180 620" role="img" aria-label="{safe_title}"></svg>
</main>
<script>
const candles = {payload};
const svg = document.getElementById("chart");
const meta = document.getElementById("meta");
const width = 1180, height = 620;
const margin = {{ left: 72, right: 72, top: 30, bottom: 72 }};
const plotW = width - margin.left - margin.right;
const plotH = height - margin.top - margin.bottom;

function el(name, attrs) {{
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  svg.appendChild(node);
  return node;
}}

function yScale(value, minPrice, maxPrice) {{
  return margin.top + (maxPrice - value) / (maxPrice - minPrice || 1) * plotH;
}}

if (!candles.length) {{
  meta.textContent = "No candle data captured yet.";
}} else {{
  const highs = candles.map(c => c.high);
  const lows = candles.map(c => c.low);
  const closes = candles.map(c => c.close);
  let minPrice = Math.min(...lows);
  let maxPrice = Math.max(...highs);
  const pad = Math.max(1, (maxPrice - minPrice) * 0.06);
  minPrice -= pad;
  maxPrice += pad;
  meta.textContent = `${{candles[0].time}} to ${{candles[candles.length - 1].time}} UTC, latest close ${{closes[closes.length - 1].toFixed(2)}}`;

  for (let i = 0; i <= 5; i++) {{
    const y = margin.top + (plotH / 5) * i;
    el("line", {{ x1: margin.left, y1: y, x2: width - margin.right, y2: y, class: "grid" }});
    const price = maxPrice - ((maxPrice - minPrice) / 5) * i;
    el("text", {{ x: width - margin.right + 8, y: y + 4, class: "label" }}).textContent = price.toFixed(2);
  }}
  el("line", {{ x1: margin.left, y1: margin.top, x2: margin.left, y2: height - margin.bottom, class: "axis" }});
  el("line", {{ x1: margin.left, y1: height - margin.bottom, x2: width - margin.right, y2: height - margin.bottom, class: "axis" }});

  const step = plotW / candles.length;
  const bodyW = Math.max(3, step * 0.58);
  let closePath = "";
  candles.forEach((c, index) => {{
    const x = margin.left + step * index + step / 2;
    const openY = yScale(c.open, minPrice, maxPrice);
    const closeY = yScale(c.close, minPrice, maxPrice);
    const highY = yScale(c.high, minPrice, maxPrice);
    const lowY = yScale(c.low, minPrice, maxPrice);
    const klass = c.close >= c.open ? "up" : "down";
    el("line", {{ x1: x, y1: highY, x2: x, y2: lowY, class: `${{klass}} wick` }});
    el("rect", {{
      x: x - bodyW / 2,
      y: Math.min(openY, closeY),
      width: bodyW,
      height: Math.max(1, Math.abs(openY - closeY)),
      class: klass
    }});
    closePath += `${{index === 0 ? "M" : "L"}} ${{x.toFixed(2)}} ${{closeY.toFixed(2)}} `;
  }});
  el("path", {{ d: closePath.trim(), class: "line" }});

  const tickCount = Math.min(6, candles.length);
  for (let i = 0; i < tickCount; i++) {{
    const index = Math.round((candles.length - 1) * i / Math.max(1, tickCount - 1));
    const x = margin.left + step * index + step / 2;
    const label = candles[index].time.slice(11, 16);
    el("text", {{ x: x - 14, y: height - margin.bottom + 24, class: "label" }}).textContent = label;
  }}
}}
</script>
</body>
</html>
""",
        encoding="utf-8",
    )

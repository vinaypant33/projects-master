"""Tiny inline-SVG chart helpers, so the report is one self-contained HTML file.

No JavaScript and no external assets: every chart is a string of SVG built
from the numbers, styled to match the report's editorial palette.
"""
from __future__ import annotations

import math
from html import escape

INK = "#2b2118"
MUTED = "#8a7b6b"
GRID = "#e6dccd"
PALETTE = ["#c4572e", "#2f6f73", "#d9a441", "#7a4e7a", "#5b6770", "#8c9c4a"]
FONT = "font-family=\"Georgia, 'Times New Roman', serif\""


def _fmt(v: float, pct: bool) -> str:
    if pct:
        # axis ticks like 2.5% need the decimal; whole percentages do not
        return f"{v:.0%}" if abs(v * 100 - round(v * 100)) < 1e-9 else f"{v:.1%}"
    return f"{v:,.0f}"


def nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(v))
    for step in (1, 2, 2.5, 5, 10):
        if v <= step * exp:
            return step * exp
    return 10 * exp


def spread_labels(labels: list[list], gap: float = 14) -> list[list]:
    """Push end-of-line labels apart vertically so they do not overprint."""
    labels = sorted(labels, key=lambda item: item[0])
    for i in range(1, len(labels)):
        labels[i][0] = max(labels[i][0], labels[i - 1][0] + gap)
    return labels


def line_chart(series: dict[str, list[float]], x_labels: list, width=640, height=300,
               y_max: float | None = None, pct=True, title: str = "") -> str:
    left, right, top, bottom = 48, 120, 16, 36
    w, h = width - left - right, height - top - bottom
    y_max = y_max or nice_max(max(v for s in series.values() for v in s if v == v))
    n = len(x_labels)
    sx = lambda i: left + (w * i / max(n - 1, 1))
    sy = lambda v: top + h - h * v / y_max
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" {FONT}>']
    for k in range(5):
        v = y_max * k / 4
        parts.append(f'<line x1="{left}" x2="{left + w}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{left - 8}" y="{sy(v) + 4:.1f}" text-anchor="end" font-size="11" '
                     f'fill="{MUTED}">{_fmt(v, pct)}</text>')
    step = max(1, n // 12)
    for i in range(0, n, step):
        parts.append(f'<text x="{sx(i):.1f}" y="{top + h + 18}" text-anchor="middle" font-size="11" '
                     f'fill="{MUTED}">{escape(str(x_labels[i]))}</text>')
    ends = []
    for j, (name, values) in enumerate(series.items()):
        color = PALETTE[j % len(PALETTE)]
        pts = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(values) if v == v)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        last = max(i for i, v in enumerate(values) if v == v)
        ends.append([sy(values[last]) + 4, sx(last) + 8, color, f"{name} {_fmt(values[last], pct)}"])
    for y, x, color, text in spread_labels(ends):
        parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="12" fill="{color}">'
                     f'{escape(text.replace("_", " "))}</text>')
    parts.append("</svg>")
    return "".join(parts)


def heatmap(rows: list[str], cols: list, values: list[list[float]], width=640, cell_h=18,
            title: str = "") -> str:
    left, top = 64, 22
    cell_w = (width - left - 8) / max(len(cols), 1)
    height = top + cell_h * len(rows) + 8
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" {FONT}>']
    for j, c in enumerate(cols):
        parts.append(f'<text x="{left + cell_w * (j + .5):.1f}" y="14" text-anchor="middle" font-size="10" '
                     f'fill="{MUTED}">{escape(str(c))}</text>')
    for i, r in enumerate(rows):
        y = top + i * cell_h
        parts.append(f'<text x="{left - 6}" y="{y + cell_h * .7:.1f}" text-anchor="end" font-size="10" '
                     f'fill="{MUTED}">{escape(str(r))}</text>')
        for j, v in enumerate(values[i]):
            if v != v:  # NaN: cohort has not reached this age
                continue
            # light sand at 40% retention to deep teal at 100%
            t = min(max((v - 0.4) / 0.6, 0), 1)
            rgb = tuple(round(a + (b - a) * t) for a, b in zip((243, 231, 214), (47, 111, 115)))
            text = "#fff" if t > 0.55 else INK
            parts.append(f'<rect x="{left + j * cell_w:.1f}" y="{y}" width="{cell_w - 1:.1f}" '
                         f'height="{cell_h - 1}" fill="rgb{rgb}"/>')
            parts.append(f'<text x="{left + (j + .5) * cell_w:.1f}" y="{y + cell_h * .7:.1f}" '
                         f'text-anchor="middle" font-size="9" fill="{text}">{v * 100:.0f}</text>')
    parts.append("</svg>")
    return "".join(parts)


def bar_chart(labels: list[str], values: list[float], lows: list[float] | None = None,
              highs: list[float] | None = None, reference: float | None = None, width=640,
              bar_h=20, pct=True, title: str = "", color: str = PALETTE[0]) -> str:
    left, right, top = 170, 60, 8
    w = width - left - right
    height = top + bar_h * len(labels) + 24
    v_max = nice_max(max(highs or values) * 1.05)
    sx = lambda v: left + w * v / v_max
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" {FONT}>']
    for i, (label, v) in enumerate(zip(labels, values)):
        y = top + i * bar_h
        parts.append(f'<text x="{left - 8}" y="{y + bar_h * .68:.1f}" text-anchor="end" font-size="12" '
                     f'fill="{INK}">{escape(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y + 3}" width="{sx(v) - left:.1f}" height="{bar_h - 7}" '
                     f'fill="{color}" opacity=".85"/>')
        if lows and highs:
            yc = y + bar_h / 2 - 0.5
            parts.append(f'<line x1="{sx(lows[i]):.1f}" x2="{sx(highs[i]):.1f}" y1="{yc:.1f}" y2="{yc:.1f}" '
                         f'stroke="{INK}" stroke-width="1.2"/>')
        end = sx(highs[i]) if highs else sx(v)
        parts.append(f'<text x="{end + 6:.1f}" y="{y + bar_h * .68:.1f}" font-size="11" '
                     f'fill="{MUTED}">{_fmt(v, pct)}</text>')
    if reference is not None:
        x = sx(reference)
        parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top}" y2="{top + bar_h * len(labels)}" '
                     f'stroke="{INK}" stroke-dasharray="3 3"/>')
        parts.append(f'<text x="{x:.1f}" y="{top + bar_h * len(labels) + 16}" text-anchor="middle" '
                     f'font-size="11" fill="{INK}">overall {_fmt(reference, pct)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def column_chart(labels: list[str], values: list[float], width=640, height=220, pct=True,
                 title: str = "", color: str = PALETTE[1]) -> str:
    left, top, bottom = 48, 12, 34
    w, h = width - left - 10, height - top - bottom
    v_max = nice_max(max(values))
    bw = w / len(values)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" {FONT}>']
    for k in range(5):
        v = v_max * k / 4
        y = top + h - h * v / v_max
        parts.append(f'<line x1="{left}" x2="{left + w}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="11" '
                     f'fill="{MUTED}">{_fmt(v, pct)}</text>')
    for i, (label, v) in enumerate(zip(labels, values)):
        bh = h * v / v_max
        parts.append(f'<rect x="{left + i * bw + 2:.1f}" y="{top + h - bh:.1f}" width="{bw - 4:.1f}" '
                     f'height="{bh:.1f}" fill="{color}"/>')
        if i % max(1, len(values) // 8) == 0:
            parts.append(f'<text x="{left + (i + .5) * bw:.1f}" y="{top + h + 16}" text-anchor="middle" '
                         f'font-size="10" fill="{MUTED}">{escape(str(label))}</text>')
    parts.append("</svg>")
    return "".join(parts)

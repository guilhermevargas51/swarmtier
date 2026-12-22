"""Build assets/cost-chart.svg: index against cost per task, by model and effort.

The numbers are read from docs/cost-map.md (section 1), so the chart cannot drift from the table.
Run: python assets/_src/build_chart.py
"""
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SOURCE = "Artificial Analysis, Intelligence Index v5.1, read 2026-12-21"


def rows():
    """[(model, effort, index, cost)] from the table in docs/cost-map.md."""
    text = (ROOT / "docs" / "cost-map.md").read_text(encoding="utf-8")
    found = re.findall(r"^\| (Haiku|Sonnet|Opus) [\d.]+ (\w+) \| ([\d.]+) \| \$([\d.]+) \|", text, re.M)
    if len(found) != 15:
        raise SystemExit("expected 15 rows in docs/cost-map.md, found %d" % len(found))
    return [(m, e, float(i), float(c)) for m, e, i, c in found]


# Mid tones: readable on white and on GitHub's dark background.
INK = "#747d88"
COLOR = {"Haiku": "#0d9488", "Sonnet": "#c2690a", "Opus": "#8b5cf6"}
W, H, X0, X1, Y0, Y1 = 760, 650, 62, 735, 96, 545
CMIN, CMAX, IMIN, IMAX = 0.15, 14, 10, 72

# Points in the map: label anchor, dx, dy of the first line, what we use it for.
USED = {
    ("Haiku", "low"): ("start", 16, 18, "extract, count, list"),
    ("Sonnet", "low"): ("end", -18, 2, "classify, check"),
    ("Sonnet", "medium"): ("start", 14, 22, "code, analysis"),
    ("Opus", "low"): ("end", -18, -8, "Sonnet is stuck"),
    ("Opus", "medium"): ("end", 22, -54, "main session"),
}
CRITICAL = {("Opus", "high"), ("Opus", "xhigh")}
SMALL = {("Haiku", "medium"): (0, -13, "middle"),
         ("Sonnet", "high"): (12, 17, "start"), ("Opus", "high"): (2, -15, "middle"),
         ("Opus", "xhigh"): (2, -15, "middle"), ("Opus", "max"): (12, -15, "end"),
         ("Sonnet", "max"): (12, 25, "end")}


def x(c):
    return X0 + (X1 - X0) * math.log(c / CMIN) / math.log(CMAX / CMIN)


def y(i):
    return Y1 - (Y1 - Y0) * (i - IMIN) / (IMAX - IMIN)


def text(px, py, s, size=15, fill=INK, anchor="start", weight=400):
    return (f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')


def build():
    data = rows()
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-labelledby="t d" font-family="Segoe UI,Helvetica,Arial,sans-serif">',
         '<title id="t">Intelligence index against cost per task, by model and effort</title>',
         '<desc id="d">' + "; ".join(f"{m} {e}: index {i}, ${c:.2f}" for m, e, i, c in data) + "</desc>",
         text(X0 - 40, 28, "Intelligence index against cost per task", 22, weight=700)]
    # legend
    ly = 56
    p += [f'<circle cx="30" cy="{ly}" r="8" fill="{INK}"/>', text(45, ly + 5, "in the map", 16),
          f'<circle cx="152" cy="{ly}" r="6" fill="none" stroke="{INK}" stroke-width="2.5"/>',
          text(166, ly + 5, "very critical work only", 16),
          f'<circle cx="352" cy="{ly}" r="4.5" fill="{INK}" opacity=".5"/>',
          text(364, ly + 5, "off the map", 16)]
    # grid
    for i in range(10, 71, 10):
        p.append(f'<line x1="{X0}" y1="{y(i):.1f}" x2="{X1}" y2="{y(i):.1f}" stroke="{INK}" '
                 f'stroke-opacity="{.6 if i == 10 else .18}"/>')
        p.append(text(X0 - 10, y(i) + 5, i, 15, anchor="end"))
    for c in (0.2, 0.5, 1, 2, 5, 10):
        p.append(f'<line x1="{x(c):.1f}" y1="{Y1}" x2="{x(c):.1f}" y2="{Y1 + 6}" stroke="{INK}" stroke-opacity=".6"/>')
        p.append(text(x(c), Y1 + 24, f"${c:g}" if c >= 1 else f"${c:.2f}", 15, anchor="middle"))
    p.append(text((X0 + X1) / 2, Y1 + 52, "cost per task in US$ (log scale)", 16, anchor="middle"))
    p.append(text((X0 + X1) / 2, H - 18, "Source: " + SOURCE, 14, anchor="middle"))
    # one line per model, then the points
    for m, col in COLOR.items():
        pts = " ".join(f"{x(c):.1f},{y(i):.1f}" for mm, _, i, c in data if mm == m)
        p.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2" stroke-opacity=".35"/>')
    for m, e, i, c in data:
        k, px, py, col = (m, e), x(c), y(i), COLOR[m]
        if k in USED:
            anchor, dx, dy, use = USED[k]
            if dy < -40:
                p.append(f'<line x1="{px:.1f}" y1="{py - 9:.1f}" x2="{px:.1f}" y2="{py + dy + 27:.1f}" '
                         f'stroke="{col}" stroke-width="1.5"/>')
            p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7" fill="{col}"/>')
            p.append(text(px + dx, py + dy, f"{m} {e}", 19, col, anchor, 700))
            p.append(text(px + dx, py + dy + 20, f"{use} · ${c:.2f}", 16, INK, anchor))
            continue
        if k in CRITICAL:
            p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6" fill="none" stroke="{col}" stroke-width="2.5"/>')
        else:
            p.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{col}" opacity=".5"/>')
        dx, dy, anchor = SMALL.get(k, (0, 22, "middle"))
        p.append(text(px + dx, py + dy, f"{m} {e}" if e == "max" else e, 14, INK, anchor))
    p.append("</svg>")
    out = ROOT / "assets" / "cost-chart.svg"
    out.write_text("\n".join(p) + "\n", encoding="utf-8", newline="\n")
    print(out.name, out.stat().st_size)


if __name__ == "__main__":
    build()

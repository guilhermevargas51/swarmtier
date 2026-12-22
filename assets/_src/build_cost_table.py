"""Build assets/cost-per-effort.png and cost-per-effort.pt-BR.png from docs/cost-map.md.

Needs Pillow and the Segoe UI fonts (Windows). Run: python assets/_src/build_cost_table.py
"""
from PIL import Image, ImageDraw, ImageFont

from build_chart import ROOT, rows

FONT = {w: "C:/Windows/Fonts/" + f for w, f in
        (("regular", "segoeui.ttf"), ("semi", "seguisb.ttf"), ("bold", "segoeuib.ttf"))}
COLOR = {"Haiku": ("#2a9d8f", "#eaf4ef"), "Sonnet": ("#e76f51", "#f8eee8"), "Opus": ("#6a4c93", "#f0ebf7")}
COLS = (40, 190, 330, 470, 640)
TEXT = {
    "": {
        "title": "Claude 5.6 and Haiku 5.5: cost per task, and where we use each",
        "head": ("Model", "Effort", "Index", "US$/task", "We use it for"),
        "use": {("Haiku", "low"): "extract, count, list, summarize",
                ("Sonnet", "low"): "classify, check against a criterion",
                ("Sonnet", "medium"): "code, scripts, analysis",
                ("Opus", "low"): "when Sonnet is stuck",
                ("Opus", "medium"): "main session: plan, decide",
                ("Opus", "high"): "very critical only", ("Opus", "xhigh"): "very critical only"},
        "off": "off the map",
        "foot": ("Source: Artificial Analysis, Intelligence Index v5.1 (read 2026-12-21).",
                 "Opus low ($1.42) scores above Sonnet high ($1.40) for about the same cost."),
    },
    ".pt-BR": {
        "title": "Claude 5.6 e Haiku 5.5: custo por tarefa, e onde usamos cada um",
        "head": ("Modelo", "Effort", "Índice", "US$/tarefa", "Usamos para"),
        "use": {("Haiku", "low"): "extrair, contar, listar, resumir",
                ("Sonnet", "low"): "classificar, conferir contra critério",
                ("Sonnet", "medium"): "código, scripts, análise",
                ("Opus", "low"): "quando o Sonnet trava",
                ("Opus", "medium"): "sessão principal: planejar, decidir",
                ("Opus", "high"): "só o muito crítico", ("Opus", "xhigh"): "só o muito crítico"},
        "off": "fora do mapa",
        "foot": ("Fonte: Artificial Analysis, Intelligence Index v5.1 (lido em 21/12/2026).",
                 "Opus low ($1,42) pontua mais que Sonnet high ($1,40) por quase o mesmo custo."),
    },
}


def font(weight, size):
    return ImageFont.truetype(FONT[weight], size)


def build(suffix):
    t = TEXT[suffix]
    im = Image.new("RGB", (1200, 1070), "#fbfcf8")
    d = ImageDraw.Draw(im)

    def put(px, cy, s, weight, size, fill):
        d.text((px, cy), s, font=font(weight, size), fill=fill, anchor="lm")

    put(40, 54, t["title"], "bold", 34, "#1c1c1c")
    for px, h in zip(COLS, t["head"]):
        put(px, 120, h, "semi", 25, "#3a3a3a")
    d.line((40, 142, 1161, 142), fill="#b0b0b0", width=2)
    for n, (m, e, i, c) in enumerate(rows()):
        cy = 169 + n * 56
        use = t["use"].get((m, e))
        critical = e in ("high", "xhigh") and use
        color, tint = COLOR[m]
        if use and not critical:
            d.rectangle((34, cy - 25, 1166, cy + 25), fill=tint)
        ink = "#262626" if use else "#73777c"
        num = (lambda s: s.replace(".", ",")) if suffix else (lambda s: s)
        put(COLS[0], cy, m, "bold", 25, color)
        put(COLS[1], cy, e, "regular", 25, ink)
        put(COLS[2], cy, num(f"{i:.1f}"), "regular", 25, ink)
        put(COLS[3], cy, num(f"$ {c:.2f}"), "bold" if use else "regular", 25, ink)
        put(COLS[4], cy, use or t["off"], "regular", 25, ink)
    for n, line in enumerate(t["foot"]):
        put(40, 1018 + n * 28, line, "regular", 20, "#6b6b6b")
    out = ROOT / "assets" / f"cost-per-effort{suffix}.png"
    im.save(out, optimize=True)
    print(out.name, out.stat().st_size)


if __name__ == "__main__":
    for s in TEXT:
        build(s)

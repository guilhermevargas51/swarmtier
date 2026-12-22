"""Render assets/demo.gif from assets/_src/demo/index.html (headless).

Needs playwright and an installed Chrome, ffmpeg on the PATH and a copy of gsap.min.js.
Run: python assets/_src/build_demo.py path/to/gsap.min.js
"""
import pathlib
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "demo.gif"
FPS, SECONDS = 15, 14


def main():
    gsap = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
    html = (HERE / "demo" / "index.html").read_text(encoding="utf-8")
    html = html.replace('<script src="gsap.min.js"></script>',
                        "<script>window.__timelines={};</script><script>" + gsap + "</script>")
    with tempfile.TemporaryDirectory() as tmp:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, channel="chrome")
            page = browser.new_page(viewport={"width": 880, "height": 560})
            page.set_content(html)
            for n in range(FPS * SECONDS):
                page.evaluate("t => { window.__timelines.main.seek(t, false) }", n / FPS)
                page.screenshot(path=f"{tmp}/{n:04d}.png")
            browser.close()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", f"{tmp}/%04d.png",
                        "-vf", "split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];"
                               "[b][p]paletteuse=dither=none:diff_mode=rectangle", str(OUT)], check=True)
    print(OUT.name, OUT.stat().st_size)


if __name__ == "__main__":
    main()

"""Shoot assets/dashboard.png: the real dashboard over a sample ledger in a temporary folder.

Needs playwright and an installed Chrome. Run: python assets/_src/build_dashboard.py
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PORT = 8797
H, D = 60, 1440  # minutes
TRIAGE = ("triage", "haiku", "low")
REVIEW = ("reviewer", "sonnet", "low")
CODE = ("executor", "sonnet", "medium")
STUCK = ("executor", "opus", "low")

# title, worker, last event, minutes since it, closing note
TASKS = [
    ("Extract TODO comments into a list", TRIAGE, "created", 12, None),
    ("Check the changelog against the diff", REVIEW, "created", 18, None),
    ("Add a --json flag to the export command", CODE, "assigned", 30, None),
    ("Migrate the config loader to TOML", CODE, "started", 25, None),
    ("Classify 40 open issues by area", REVIEW, "started", 41, None),
    ("Fix the flaky lock test", STUCK, "started", 8, "Sonnet failed the same test twice"),
    ("Which storage backend should the cache use?", ("user-input", None, None), "blocked", 42, None),
    ("Add retry with backoff to the HTTP client", CODE, "artifact_ready", 2 * H, "patch + 6 new tests"),
    ("Review the auth refactor", REVIEW, "artifact_ready", 50, "2 findings, with file:line"),
    ("Summarize the 12 failing CI logs", TRIAGE, "completed", 3 * H, "3 root causes, 9 duplicates"),
    ("Count endpoints without tests", TRIAGE, "completed", 4 * H, "17 of 86"),
    ("Rename the legacy module", CODE, "cancelled", 4 * H, "superseded by the config migration"),
    ("Parse the vendor CSV export", CODE, "failed", 5 * H, "malformed header on row 1"),
    ("Profile the slow import path", CODE, "completed", 3 * D, "one regex, 1.8 s"),
    ("Count public functions without docstrings", TRIAGE, "completed", 4 * D, "47 functions"),
]
PATH = {"created": [], "assigned": ["created"], "started": ["created", "assigned"],
        "blocked": ["created", "assigned"], "cancelled": ["created", "assigned"]}


def write_ledger(path):
    now = datetime.now()
    with open(path, "w", encoding="utf-8") as f:
        for n, (title, (role, model, effort), last, ago, note) in enumerate(TASKS, 101):
            events = PATH.get(last, ["created", "assigned", "started"]) + [last]
            for k, ev in enumerate(events):
                ts = now - timedelta(minutes=ago + 2 * (len(events) - 1 - k))
                line = {"ts": ts.isoformat(timespec="seconds"), "task_id": f"t-{n}", "event": ev, "role": role,
                        "model": model, "effort": effort,
                        "note": title if k == 0 else note if k == len(events) - 1 else None}
                f.write(json.dumps({a: b for a, b in line.items() if b}) + "\n")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = pathlib.Path(tmp) / "ledger.jsonl"
        write_ledger(ledger)
        server = subprocess.Popen([sys.executable, "-m", "dashboard", "--port", str(PORT), "--ledger", str(ledger)],
                                  cwd=ROOT, stdout=subprocess.DEVNULL)
        try:
            url = f"http://127.0.0.1:{PORT}/"
            for _ in range(50):
                try:
                    urllib.request.urlopen(url + "state", timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, channel="chrome")
                page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme="dark")
                page.goto(url)
                page.wait_for_selector(".card")
                print("content height", page.evaluate("document.documentElement.scrollHeight"))
                page.screenshot(path=str(ROOT / "assets" / "dashboard.png"))
                browser.close()
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()

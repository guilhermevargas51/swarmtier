"""Where the spend goes, read from the local Claude Code transcripts.

    python -m core.budget [--since 2026-12-18T02:00] [--top 5]
    python -m core.budget --reset-weekday fri --reset-hour 2 --weekly-percent 40

Read-only. No network, no credentials. Standard library only.

Amounts are API list prices, so they compare models and habits; a subscription is not billed
this way. The split is: context re-read (cache reads), context written (input and cache writes)
and answer (output). ``--weekly-percent`` is the weekly figure you copy from ``/usage`` yourself;
it is used to estimate what 1% of your week is worth.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

# USD per million tokens: (input, output, cache read, cache write 5 min, cache write 1 h).
# Source: platform.claude.com/docs/en/about-claude/pricing. Edit this table when prices change.
# Keyed by model family at current prices: older model versions are priced the same way.
PRICES_DATE = "2026-12-21"
PRICES = {
    "opus": (4, 20, 0.20, 5, 8),
    "sonnet": (2, 10, 0.10, 2.5, 4),
    "haiku": (0.10, 0.50, 0.01, 0.125, 0.20),
    "haiku>100k": (0.50, 2.5, 0.05, 0.625, 1),
    "fable": (8, 40, 0.20, 10, 16),
}
HAIKU_LIMIT = 100_000  # prompt tokens (input + cache read + cache write) above which Haiku costs more
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def cost_parts(model, usage):
    """``(reread, written, answer)`` in USD for one call, or None for a model without a price."""
    family = next((f for f in ("opus", "sonnet", "haiku", "fable") if f in (model or "")), None)
    if not family:
        return None
    inp, out, read = (usage.get(k) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens"))
    write = usage.get("cache_creation_input_tokens") or 0
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens")
    hour = write if hour is None else hour  # no breakdown: assume the 1 h cache
    if family == "haiku" and inp + read + write > HAIKU_LIMIT:
        family = "haiku>100k"
    p = PRICES[family]
    return (read * p[2] / 1e6,
            (inp * p[0] + max(0, write - hour) * p[3] + hour * p[4]) / 1e6,
            out * p[1] / 1e6)


def transcripts_root():
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "projects"


def read_calls(root, since):
    """``(calls, unpriced)``: one dict per API call since ``since``, deduped by message id."""
    calls, unpriced = {}, set()
    for path in Path(root).rglob("*.jsonl"):
        try:
            if path.stat().st_mtime < since.timestamp():
                continue
            sub = path.stem if "subagents" in path.relative_to(root).parts else None
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if '"usage"' not in line:
                        continue
                    try:
                        row = json.loads(line)
                        when = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")).astimezone()
                        msg = row["message"]
                        if row.get("type") != "assistant" or when < since or not msg.get("usage"):
                            continue
                        key = msg.get("id") or row["uuid"]
                        model = msg.get("model") or ""
                        parts = cost_parts(model, msg["usage"])
                    except (ValueError, KeyError, TypeError, AttributeError):
                        continue
                    if parts is None:
                        unpriced.add(key)
                        continue
                    # streaming repeats a message id; the last and largest usage is the bill
                    if key not in calls or sum(parts) >= sum(calls[key]["parts"]):
                        calls[key] = {"when": when, "model": model, "parts": parts, "sub": sub}
        except OSError:
            continue
    return sorted(calls.values(), key=lambda c: c["when"]), len(unpriced)


def week_start(now, weekday, hour):
    """Last weekly reset at or before ``now`` (both in the system time zone)."""
    local = now.astimezone().replace(tzinfo=None)
    start = local.replace(hour=hour, minute=0, second=0, microsecond=0)
    start -= timedelta(days=(start.weekday() - weekday) % 7)
    if start > local:
        start -= timedelta(days=7)
    return start.astimezone()  # naive local time -> aware, DST included


def _weekday(text):
    t = text.strip().lower()[:3]
    if t in WEEKDAYS:
        return WEEKDAYS.index(t)
    raise argparse.ArgumentTypeError("use mon, tue, wed, thu, fri, sat or sun")


def _total(calls):
    return sum(sum(c["parts"]) for c in calls)


def _short(model):
    return re.sub(r"^claude-|-\d{8}$", "", model)


def report(calls, since, top):
    total = _total(calls)
    lines = ["Since %s: $%.2f at API list prices (table of %s), %d calls"
             % (since.strftime("%Y-%m-%d %H:%M"), total, PRICES_DATE, len(calls))]
    if not total:
        return lines
    groups = defaultdict(lambda: [0.0, 0])
    for c in calls:
        g = groups[(_short(c["model"]), "subagent" if c["sub"] else "conversation")]
        g[0] += sum(c["parts"])
        g[1] += 1
    lines.append("By model:")
    for (model, where), (usd, n) in sorted(groups.items(), key=lambda z: -z[1][0]):
        lines.append("  %-18s %-12s $%9.2f %4.0f%%  %d calls" % (model, where, usd, 100 * usd / total, n))
    lines.append("What you paid for:")
    for where in ("conversation", "subagent"):
        chosen = [c for c in calls if bool(c["sub"]) == (where == "subagent")]
        usd = _total(chosen)
        if not usd:
            continue
        shares = [100 * sum(c["parts"][i] for c in chosen) / usd for i in range(3)]
        lines.append("  %-12s %3.0f%% of spend: context re-read %.0f%%, context written %.0f%%, answer %.0f%%"
                     % ((where, 100 * usd / total) + tuple(shares)))
    subs = defaultdict(list)
    for c in calls:
        if c["sub"]:
            subs[c["sub"]].append(c)
    if subs and top > 0:
        lines.append("Most expensive dispatches:")
        for key, group in sorted(subs.items(), key=lambda z: -_total(z[1]))[:top]:
            lines.append("  %s %-18s $%8.2f  %d calls  %s" % (
                group[0]["when"].strftime("%m-%d %H:%M"), _short(group[0]["model"]),
                _total(group), len(group), key[-12:]))
    return lines


def main(argv=None, now=None):
    ap = argparse.ArgumentParser(prog="python -m core.budget", description=__doc__.split("\n")[0])
    ap.add_argument("--since", help="local date or date-time (default: last weekly reset, else 7 days ago)")
    ap.add_argument("--top", type=int, default=5, help="how many dispatches to list (default 5)")
    ap.add_argument("--reset-weekday", type=_weekday, help="day your weekly limit resets (mon..sun)")
    ap.add_argument("--reset-hour", type=int, choices=range(24), metavar="0-23", help="hour of that reset (default 0)")
    ap.add_argument("--weekly-percent", type=float, help="weekly percent used now, as shown by /usage")
    ap.add_argument("--root", help="transcripts folder (default: the Claude Code projects folder)")
    a = ap.parse_args(argv)
    if a.reset_weekday is None and (a.reset_hour is not None or a.weekly_percent is not None):
        ap.error("--reset-hour and --weekly-percent need --reset-weekday")
    if a.weekly_percent is not None and not 0 < a.weekly_percent <= 100:
        ap.error("--weekly-percent must be above 0 and at most 100")

    now = (now or datetime.now()).astimezone()
    start = None
    if a.reset_weekday is not None:
        start = week_start(now, a.reset_weekday, a.reset_hour or 0)
    if a.since:
        try:
            since = datetime.fromisoformat(a.since).astimezone()
        except ValueError:
            ap.error("--since must look like 2026-12-18 or 2026-12-18T02:00")
    else:
        since = start or now - timedelta(days=7)

    root = Path(a.root) if a.root else transcripts_root()
    if not root.is_dir():
        print("No transcripts folder found at %s" % root, file=sys.stderr)
        return 1
    percent = a.weekly_percent
    calls, unpriced = read_calls(root, min(since, start) if percent else since)
    print("\n".join(report([c for c in calls if c["when"] >= since], since, a.top)))
    if unpriced:
        print("Not counted: %d calls from models without a price in the table." % unpriced)
    if percent:
        week = _total([c for c in calls if c["when"] >= start])
        each = week / percent
        days = (start + timedelta(days=7) - now).total_seconds() / 86400
        print("Week since %s: $%.2f for %g%% = about $%.2f per 1%% (100%% = about $%.0f)"
              % (start.strftime("%Y-%m-%d %H:%M"), week, percent, each, 100 * each))
        print("Left: %g%% for %.1f days = about %.0f%% per day. Estimate from this computer's transcripts only."
              % (100 - percent, days, (100 - percent) / max(days, 1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

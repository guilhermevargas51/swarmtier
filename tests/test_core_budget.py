import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import budget  # noqa: E402

NOW = datetime(2026, 12, 16, 12, 0).astimezone()
M = 1_000_000


def row(mid, model, when=NOW - timedelta(hours=1), **usage):
    return json.dumps({"type": "assistant", "timestamp": when.astimezone(timezone.utc).isoformat(),
                       "message": {"id": mid, "model": model, "usage": usage}})


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(rows) + "\nnot json \"usage\"\n", encoding="utf-8")


def test_dedupe_by_message_id_keeps_the_largest(tmp_path):
    write(tmp_path / "p" / "s.jsonl",
          row("m1", "claude-opus-5-6", output_tokens=10),
          row("m1", "claude-opus-5-6", output_tokens=M),
          row("m1", "claude-opus-5-6", output_tokens=10))
    calls, unpriced = budget.read_calls(tmp_path, NOW - timedelta(days=1))
    assert len(calls) == 1 and unpriced == 0
    assert sum(calls[0]["parts"]) == pytest.approx(20, abs=0.001)


def test_haiku_price_tier_above_100k():
    low = budget.cost_parts("claude-haiku-5-5", {"input_tokens": 100_000})
    high = budget.cost_parts("claude-haiku-5-5", {"input_tokens": 100_001})
    assert sum(low) == pytest.approx(0.01)
    assert sum(high) == pytest.approx(0.0500005)


def test_cache_write_5_min_and_1_hour():
    u = {"cache_creation_input_tokens": 2 * M, "cache_read_input_tokens": M,
         "cache_creation": {"ephemeral_5m_input_tokens": M, "ephemeral_1h_input_tokens": M}}
    reread, written, answer = budget.cost_parts("claude-sonnet-5-6", u)
    assert (reread, written, answer) == pytest.approx((0.10, 2.5 + 4, 0))
    del u["cache_creation"]  # no breakdown: all at the 1 h price
    assert budget.cost_parts("claude-sonnet-5-6", u)[1] == pytest.approx(8)
    assert budget.cost_parts("some-other-model", u) is None


def test_report_separates_conversation_and_subagents(tmp_path, capsys):
    write(tmp_path / "p" / "s.jsonl", row("a", "claude-opus-5-6", output_tokens=M))
    write(tmp_path / "p" / "s" / "subagents" / "agent-abc.jsonl",
          row("b", "claude-sonnet-5-6", output_tokens=M), row("c", "mystery", output_tokens=M),
          row("old", "claude-opus-5-6", when=NOW - timedelta(days=30), output_tokens=M))
    args = ["--root", str(tmp_path), "--reset-weekday", "fri", "--reset-hour", "2", "--weekly-percent", "10"]
    assert budget.main(args, now=NOW) == 0
    out = capsys.readouterr().out
    assert "$30.00 at API list prices" in out and "2 calls" in out
    assert "conversation  67% of spend" in out and "subagent      33% of spend" in out
    assert "agent-abc" in out and "Not counted: 1 calls" in out
    assert "about $3.00 per 1%" in out


def test_week_start_uses_the_given_reset():
    wed = datetime(2026, 12, 16, 12, 0)
    assert budget.week_start(wed, 4, 2).strftime("%m-%d %H") == "12-11 02"
    assert budget.week_start(wed, 2, 13).strftime("%m-%d %H") == "12-09 13"  # reset later today


def test_weekly_percent_without_reset_day_is_rejected(tmp_path):
    with pytest.raises(SystemExit) as exc:
        budget.main(["--root", str(tmp_path), "--weekly-percent", "10"])
    assert exc.value.code == 2

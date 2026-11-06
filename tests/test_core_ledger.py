import os
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import ledger  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("SWARMTIER_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path / "proj"))
    (tmp_path / "proj").mkdir()
    return tmp_path


@pytest.mark.parametrize("events,expected", [
    (["created", "assigned", "started", "completed"], None),
    (["created", "assigned", "started", "blocked", "started", "completed"], None),
    (["created", "cancelled"], None),
    (["started", "completed"], "no_creation"),
    (["created", "completed"], "invalid_transition"),
    (["created", "assigned", "started", "completed", "started"], "event_after_terminal"),
])
def test_audit_trajectories(events, expected):
    for e in events:
        ledger.record("T1", e)
    types = {p["type"] for p in ledger.audit()}
    assert (not types) if expected is None else (expected in types)


def test_stuck_and_unrecorded_and_extras():
    for e in ("created", "assigned", "started"):
        ledger.record("T2", e, model="haiku", effort="low", bogus="dropped")
    assert any(p["type"] == "stuck" for p in ledger.audit(now=datetime.now() + timedelta(hours=10)))
    first = ledger.read()[0]
    assert first["effort"] == "low" and "bogus" not in first
    with pytest.raises(ledger.LedgerIncomplete):
        ledger.unrecorded_work(["T2", "T-missing"])
    assert ledger.unrecorded_work(["T2"])
    with pytest.raises(ValueError):
        ledger.record("T3", "exploded")


def _task(tid, events, model="haiku", effort="low", ts=None):
    ts = ts or datetime.now().isoformat(timespec="seconds")
    for e in events:
        line = {"ts": ts, "task_id": tid, "event": e, "model": model}
        if effort:
            line["effort"] = effort
        ledger.jsonl_append(ledger.ledger_path(), line)


def test_scoreboard_counts_ok_failed_open_per_model_effort():
    _task("A", ["created", "assigned", "started", "completed"])
    _task("B", ["created", "assigned", "started", "failed"])
    _task("C", ["created", "assigned", "started"])
    _task("D", ["created", "assigned", "started", "completed"], model="sonnet", effort=None)
    rows = {r["key"]: r for r in ledger.scoreboard()}
    assert rows["haiku/low"]["n"] == 3
    assert (rows["haiku/low"]["ok"], rows["haiku/low"]["failed"], rows["haiku/low"]["open"]) == (1, 1, 1)
    assert rows["sonnet/?"]["ok"] == 1


def test_scoreboard_skips_old_and_modelless_tasks():
    old = (datetime.now() - timedelta(days=30)).isoformat(timespec="seconds")
    _task("OLD", ["created", "completed"], ts=old)
    ledger.record("NOMODEL", "created")
    assert ledger.scoreboard(days=7) == []
    assert len(ledger.scoreboard(days=60)) == 1


def test_scoreboard_cli_prints_rows(capsys):
    _task("A", ["created", "completed"])
    assert ledger._cli(["--scoreboard", "--days", "7"]) == 0
    out = capsys.readouterr().out
    assert "haiku/low" in out and "ok=1" in out

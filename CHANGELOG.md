# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [SemVer](https://semver.org/).

## [0.5.1] - 2026-12-22

Images, diagrams and sample data only. No change to hooks, agents or code.

### Changed
- `assets/cost-chart.svg`: now shows index against cost per task for the 15 model and effort pairs of the cost map. The older chart (work per unit of quota, measured with the 5.5 models) is gone; its numbers stay in `docs/cost-map.md`, section 3.
- `assets/demo.gif`: shows the current message of the `require-effort` hook.
- `assets/dashboard.png`: sample tasks follow the current map.
- `examples/ledger-sample.jsonl`: the classify task now goes to the reviewer (Sonnet low).
- `assets/cost-per-effort.png` and `cost-per-effort.pt-BR.png`: numbers and uses of the current map.
- Diagrams in the README (en and pt-BR) and `docs/architecture.md`: added the reviewer (Sonnet low) and Opus low for when Sonnet is stuck.

### Added
- `assets/_src/`: scripts that rebuild the chart, the tables, the demo and the dashboard image. The chart and the tables read their numbers from `docs/cost-map.md`.

## [0.5.0] - 2026-12-21

### Added
- `core.budget` (`python -m core.budget [--since] [--top N]`): spend from the local Claude Code transcripts at API list prices, by model, conversation versus subagents, context re-read, context written and answer, and the most expensive dispatches. With `--reset-weekday`, `--reset-hour` and `--weekly-percent`, estimates what 1% of the week is worth. Read-only.
- README (en and pt-BR): budget meter section.

### Changed
- Cost map updated to Opus 5.6, Sonnet 5.6 and Haiku 5.5 (Artificial Analysis, Intelligence Index v5.1, read 2026-12-21). The index scale changed and does not compare with the earlier table.
- New rule: Haiku only in low; Sonnet low to classify and check; Sonnet medium for code and analysis; Opus low when Sonnet is stuck; Opus medium for the main session; high or xhigh only for very critical work. Applied to the hook message, template, skills, agents and docs.
- `agents/reviewer`: now Sonnet at low effort, and reads past struck-through or superseded text to find the current version.
- `core.quota.effort`: recommended ceilings are now Haiku low, Sonnet medium, Opus xhigh.
- README (en and pt-BR): the cost-per-task image became a table.

## [0.4.0] - 2026-12-04

### Added
- `agents/reviewer`: Haiku agent that checks work it did not write against the open source, or solves questions blind.

### Changed
- `agents/executor`: contract first, save in batches with a `STATUS.md`, never edit the test that judges it, and three traps learned in real use.
- `agents/triage`: closes every answer with the count (received = sum of the piles).
- `agents/vision-reader`: checklist for video frames.

## [0.3.0] - 2026-11-06

### Added
- `core.ledger.scoreboard()` and `python -m core.ledger --scoreboard [--days N]`: weekly dispatch outcomes (ok, failed, open) per `model/effort`, read-only, to see which tier actually delivers.
- `templates/CLAUDE.md`: when saying "done", show the proof (command and short output) and the decisions taken for the user.
- Tests for the scoreboard in `tests/test_core_ledger.py`.

## [0.2.1] - 2026-10-29

### Added
- README (en and pt-BR): HOL Guard trust badge and a cost-per-task table by model and effort (`assets/cost-per-effort*.png`).

## [0.2.0] - 2026-10-16

### Added
- `dashboard/`: local live board of the dispatch ledger (`python -m dashboard`, stdlib only, 127.0.0.1, light/dark theme, fullscreen).
- `examples/ledger-sample.jsonl`: sample ledger for the demo and the tests.
- `tests/test_dashboard.py`: reducer and server tests.

### Changed
- `core.config`: new `dashboard_port` key (default 8790).
- `.gitignore`: keeps `examples/ledger-sample.jsonl` while ignoring other `*.jsonl`.

## [0.1.1] - 2026-10-16

### Fixed
- `core.config`: the Python 3.10 TOML fallback read list values such as `forbid_max_for = ["sonnet"]` as a string; it now parses them as lists.

### Docs
- README (EN and pt-BR) cites Barry Zhang's talk "How We Build Effective Agents", which leaves budget-awareness as an open question.
- Star history chart hidden until the repository has stars.

## [0.1.0] - 2026-10-15

First public release.

### Added
- Claude Code plugin manifest and marketplace entry (`.claude-plugin/`).
- Hooks: `require-effort` (blocks dispatch without `effort`, refuses `max` on Sonnet), `delegation-ledger`,
  `cold-cache`, `cold-cache-watch`, `lesson-inject`, `lesson-capture`, `user-correction`.
- Core: `core.quota` (manual reading from `/usage`, with age), `core.swarm_split` (batches under a token ceiling),
  `core.learning` (lesson store and search), `core.ledger`, `core.config`.
- Agents: `triage` (Haiku), `executor` (Sonnet), `vision-reader` (Sonnet).
- Skills: `dispatch-by-cost`, `swarm-split`, `improve-skills`.
- Templates: orchestrator `CLAUDE.md` and `config.example.toml`.
- Docs: architecture, dispatch line, cost map, scenarios, FAQ.
- `scripts/pii_scan.py` personal-data scan, run in CI with the test suite.
- README in English and Brazilian Portuguese, CONTRIBUTING, SECURITY.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

服務監控 Dashboard — a FastAPI-based service health monitoring platform (see SPEC.md for full spec, in Chinese). It periodically checks registered services (HTTP/TCP/Ping), shows live status on a dashboard, and enforces per-user visibility via a permission-tier + service-group model.

## Commands

Run locally (Windows venv already set up at `.venv`):
```bash
./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```
Open http://127.0.0.1:8000. Default admin: `admin@example.com` / `admin1234` (only seeded when no Admin exists yet).

Docker:
```bash
docker compose up -d --build
```

There is no test suite, linter, or formatter configured in this repo. `examples/test_service.py` is a standalone dummy HTTP service used as a monitoring target for manual testing, not a unit test.

## Architecture

**Stack**: FastAPI + SQLAlchemy (async, `aiosqlite`) + APScheduler, server-rendered Jinja2 templates + vanilla JS/CSS (no frontend build step — files served directly from `app/static`).

**Auth**: JWT stored in an HttpOnly cookie (`dashboard_session`, see `app/security.py`). `app/deps.py` provides the three auth dependencies used throughout routers: `get_optional_user` (nullable), `get_current_user` (401 if not active), `get_current_admin` (403 if not admin). Page routes in `app/main.py` do manual redirect-based auth (redirect to `/login`) since they render HTML, while `/api/*` routes raise HTTP errors via these dependencies.

**Permission model** (see SPEC.md §2 for the full rationale): two-layer authorization —
- `PermissionTier` (custom, admin-defined) gates *capabilities*: `can_view_history`, `can_manual_check`, `can_customize`, etc.
- `ServiceGroup` + `TierGroupMap`/`UserGroupMap` gates *visibility*: which services a tier (or an individual user, via extra grants) can see.
- Admins bypass both and see everything. The core visibility computation lives in `visible_group_ids()` in `app/routers/dashboard.py` — reused by both the REST endpoints and the `/ws/status` WebSocket handshake in `app/main.py`.

**Monitoring engine** (`app/checker.py` + `app/scheduler.py`): APScheduler polls every 10 seconds via `run_check_for_all_due`, which only actually checks a service once its own `interval_sec` has elapsed since `last_checked_at` (per-service polling interval, not a global one). `run_check()` for a single service: runs the type-specific checker (`CHECKERS` dict: `http`/`tcp`/`ping`), applies `fail_threshold` to decide `up` vs `degraded` vs `down` (raw check failure doesn't mean DOWN until N consecutive failures), records a `CheckResult`, and on any status transition writes a `StatusEvent`, fires `dispatch_status_notification` (`app/notifier.py`, email/webhook per service group), and broadcasts via `ws_manager.manager` to WebSocket clients — filtered by which service groups each connected client can see.

**WebSocket + polling fallback**: `/ws/status` pushes real-time updates; frontend JS also polls periodically as a degraded fallback if the socket drops (see `app/static/dashboard.js`).

**Data model** (`app/models.py`): all datetimes are stored as naive UTC (`now_utc()` uses `dt.datetime.utcnow()`) — SQLite has no native timezone-aware storage, so mixing aware/naive datetimes anywhere in new code will raise. Historical `check_results` rows are purged on a schedule per `HISTORY_RETENTION_DAYS` (`app/config.py`).

**Config** (`app/config.py`): all runtime config is read from `DASHBOARD_*` environment variables with defaults for local dev (SQLite file, dev secret key). No `.env` loading library is wired in — env vars must be exported before launch or passed through `docker-compose.yml`.

## Known limitations (see README.md for details)

- SMTP credentials are stored in plaintext in the DB (`SmtpSettings`).
- Docker deployment is written but not yet build-verified in this dev environment.
- Layout customization (card resize, custom sections) from SPEC.md §3.5 is not implemented — current layout support is limited to show/hide + reorder (`DashboardLayout.layout_json`).

# Alcovia Tools Service

FastAPI tool layer for the Alcovia AI assistant, exposing 8 tools (`POST /tools/<tool_name>`), `GET /tools`, `POST /reset`, and `GET /health`.

## Run & Test

```bash
uv sync
uv run uvicorn app.main:app --port 8000
```

Run tests:

```bash
uv run pytest -v
```

## Findings in `data/`

- **`students.json` / `roadmaps.json`:** `ST011` has `" aarav khanna"` (leading space, lowercase) and shares `"aarav"` with `ST003` (`"Aarav Mehta"`). `ST015` has no roadmap entry.
- **`sessions.json`:** `S007` and `S008` use UTC `Z` timestamps (`2026-12-21T06:00:00Z`), `S006` has `status: "scheduled"` despite a past start time (`2026-12-15`), and records include `internal_note` and `mentor_id` that must not leak to families.
- **`progress_logs.json`:** `L006`, `L023`, and `L042` use `DD/MM/YYYY` instead of `YYYY-MM-DD`.
- **`faqs.json`:** Contains `audience: "internal"` entries alongside `"all"`.

## Assumptions & Design Decisions

- **Centralized Permission Gate (`app/permissions.py`):** Every student-scoped tool calls `can_access()` before reading/modifying data. Unknown IDs and unauthorized IDs return the same `forbidden` error to prevent ID probing.
- **Clock & Session Status (`app/clock.py`):** `now` is always read from `data/meta.json`. `list_sessions` determines `upcoming` vs `past` by comparing `start` with `now`, not by trusting `status`.
- **Reschedule Rules (`app/action_tools.py`):** `teen`, `parent`, and `coach` may reschedule within their own scope. Naive datetimes default to IST (`+05:30`). Clashes are checked against both the student's and mentor's non-cancelled sessions.
- **Concurrency & Action Log (`app/data.py`):** Action tools run under a `threading.Lock`, mutate the in-memory working copy, and append to `actions_log.jsonl` only after all checks pass.
- **Audience & Data Minimization:** `internal` FAQs are filtered out for `teen` and `parent` callers; `internal_note`, `phone`, and `joined_on` are omitted from responses; validation errors return the standard `{"ok": false, "error": ...}` envelope.

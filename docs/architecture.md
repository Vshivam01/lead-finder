# Architecture

This document describes the internal design of `lead-finder`. For setup and usage, see the top-level [README.md](../README.md).

## Goals

1. **Reproducibility** — the same CLI invocation produces the same CSV (no hidden state between runs).
2. **Failure isolation** — a single failed city search or transient API error must never abort the whole run.
3. **Testability** — business logic (filtering, CSV shape) lives in pure functions, decoupled from network I/O.

## Module layout

| Module | Responsibility | Depends on |
|---|---|---|
| `config.py` | Load `.env`, validate required env vars, return a frozen `Config` dataclass. | `python-dotenv` |
| `places_client.py` | Thin HTTP wrapper over the Places API (New) Text Search endpoint. Handles pagination and retry. | `requests`, `tenacity` |
| `filters.py` | Pure predicates (`has_no_website`, etc.) plus a composite `apply_filters` that returns both the kept leads and a `FilterStats` breakdown. | stdlib only |
| `exporter.py` | `place_to_row` shapes a raw API record into the CSV schema; `write_csv` writes it. | stdlib only |
| `cli.py` | Orchestration: argparse, logging, iterate cities, dedupe, sort, export, print summary. | all of the above, `tqdm` |

Tests sit under `tests/` and only exercise the pure modules (`filters`, `exporter`). The HTTP client is not unit-tested against a mock server — it's a thin pass-through and integration is validated manually with `--dry-run`.

## Data flow

```mermaid
flowchart LR
    CLI[cli.py<br/>argparse + logging] --> CFG[config.py<br/>load_config]
    CFG --> PC[PlacesClient]
    CLI -->|per city| PC
    PC -->|Text Search<br/>+ pagination + retry| API[(Google Places API<br/>New)]
    API --> PC
    PC --> RAW[Raw place dicts]
    RAW --> DEDUPE[Dedupe by place_id]
    DEDUPE --> FILT[apply_filters]
    FILT --> KEPT[Kept leads]
    FILT -.->|FilterStats| SUM[Summary]
    KEPT --> SORT[Sort by total_reviews desc]
    SORT --> LIMIT[Optional --limit]
    LIMIT --> ROWS[place_to_row]
    ROWS --> CSV[write_csv]
    CSV --> SUM
```

## Key design decisions

### Short-circuit filtering with reason tracking
`apply_filters` applies predicates in order and stops at the **first** failure for a given place. `FilterStats` therefore reports the *primary* reason a place was excluded, not every reason. This is intentional: it keeps counts meaningful (they always sum to total rejected) and the order encodes our priority — a website-having business is rejected as "has website" even if it's also closed.

### Retry strategy
`tenacity` retries with exponential backoff (2s → 30s, capped at 5 attempts) on:
- `RateLimitError` (HTTP 429)
- Connection errors and timeouts
- Server-side errors (HTTP 5xx, surfaced as `RateLimitError` for retry eligibility)

Non-retryable errors (400, 401, 403, 404) fail fast and are logged at `ERROR`. The CLI wraps per-city search in a broad `except Exception` so one bad city never aborts the run.

### No cross-run state
Previous iterations tracked "seen" place IDs across runs. That was removed: the tool now treats each invocation as a self-contained query. Reproducibility > convenience. If you want to avoid duplicates across runs, diff the CSVs yourself.

### Field mask discipline
The Places API (New) bills by the fields you request. We ask only for what the CSV needs plus the two fields used for filtering (`websiteUri`, `businessStatus`). Changing the CSV schema requires updating `DEFAULT_FIELD_MASK` — a deliberate coupling.

### Sorting & limiting happens **after** filtering
`--limit N` returns the top N *qualified* leads, not the top N raw results. This means a run with `--limit 5` may still search all 6 cities and 3 pages each — the limit shapes the output, not the API cost.

## Extending

- **New region**: pass `--region "Ontario" --cities "Toronto,Ottawa"`. No code change needed.
- **New filter**: add a predicate to `filters.py`, plug it into `apply_filters`, add a counter to `FilterStats`, and bump the summary printer in `cli.py`.
- **New output format**: the CSV layer is self-contained — mirror `exporter.py` as `json_exporter.py` and branch on a flag in `cli.py`.

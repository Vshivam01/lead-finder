# lead-finder

![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Tests](https://img.shields.io/badge/tests-32%20passing-brightgreen.svg)
![Status](https://img.shields.io/badge/status-portfolio-orange.svg)

> A small CLI that finds local businesses with no website on Google, ranks them by how established they look, and exports a clean CSV of qualified leads for cold-call outreach.

Built for small web-dev freelancers who sell websites to local businesses and need a reproducible way to surface prospects.

> ⚠️ **Portfolio project** — showcased for code review. To run it yourself, you'll need your own Google Cloud API key (free tier is plenty).

---

## Why I built this

I kept finding great local businesses in Manitoba — plumbers with 300 five-star reviews, family bakeries running for 30 years — that didn't have a website. They show up on Google Maps but not on Google search, so a customer searching at 11pm never finds them. That's real, quantifiable lost business.

Scraping Google Maps by hand works for 10 leads and breaks down at 100. `lead-finder` is my answer: one command, six cities, one CSV, ready to call.

---

## Features

- Searches the **Google Places API (New)** across any list of cities in one run.
- **Filters out noise**: businesses that already have a website, permanently closed listings, dead listings with fewer than 5 reviews, and 1-2 star "avoid" businesses.
- **Ranks by total reviews**, descending — most established prospects first.
- **Deduplicates** by `place_id` when a business appears under multiple cities.
- **Resilient**: exponential-backoff retries on rate limits and transient failures; a single city failure never crashes the run.
- **Verbose logging** (`-v`, `-vv`) and a progress bar so long searches don't look frozen.
- **`--dry-run`** to preview the lead count and filter breakdown without writing the CSV.
- **Unit tested** (pure business logic) with `pytest` — 32 tests, zero network calls.

---

## Sample run

Searching 2 Manitoba cities for plumbers without websites:

```
$ lead-finder --category "plumber" --cities "Winnipeg,Brandon" --limit 20

INFO lead_finder: Searching 'plumber' across 2 cities
Cities: 100%|████████████████████████| 2/2 [00:13<00:00,  6.71s/city]

==================================================
Summary
==================================================
  Total places fetched      : 82
  Unique after dedupe       : 81
  Filtered out (has website): 64
  Filtered out (<min reviews): 8
  Kept                      : 9
```

**Result:** 9 qualified leads from 82 searched (~11% conversion). 64 already had websites and were correctly filtered out.

---

## CSV output

```
business_name, category, city, address, phone, google_maps_url,
rating, total_reviews, hours_today, place_id, status, notes
```

`status` defaults to `not_called` and `notes` is empty — fill them in as you work the list.

![CSV preview](docs/screenshot-csv.png)

---

## Install (Windows, beginner-friendly)

### 1. Install Python 3.10+

Download from https://www.python.org/downloads/windows/. On the first install screen, **tick "Add python.exe to PATH"** before clicking Install. Verify in a fresh PowerShell:

```powershell
python --version
```

### 2. Clone / open the project folder

```powershell
git clone https://github.com/<your-username>/lead-finder.git
cd lead-finder
```

### 3. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, run this once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Your prompt should now start with `(.venv)`.

### 4. Install the package (editable mode, so the `lead-finder` command is wired up)

```powershell
pip install -e .
```

That reads `pyproject.toml`, installs the dependencies, and registers `lead-finder` as a command on your PATH (inside the venv).

### 5. Configure your API key

```powershell
copy .env.example .env
notepad .env
```

Paste in your key after `GOOGLE_PLACES_API_KEY=`. Get one from https://console.cloud.google.com/ → create a project → enable **Places API (New)** → Credentials → API Key. Billing must be enabled; free-tier credits cover a few hundred searches per day.

---

## Usage

### Quick test — 5 leads, no file written

```powershell
lead-finder --category "plumber" --cities "Winnipeg,Brandon" --limit 5 --dry-run -v
```

### Real run — default MB cities, write to leads.csv

```powershell
lead-finder --category "landscaping" --limit 30
```

### All flags

| Flag | Required | Default | Purpose |
|---|---|---|---|
| `--category` | yes | — | Business type to search, e.g. `"plumber"`. |
| `--cities` | no | 6 MB cities | Comma-separated city list. |
| `--region` | no | `Manitoba` | Province/region appended to each query. |
| `--limit` | no | none | Cap on qualified leads kept. |
| `--min-reviews` | no | `5` | Minimum review count to qualify. |
| `--min-rating` | no | `3.0` | Minimum star rating to qualify. |
| `--max-pages` | no | `3` | Pages fetched per city (~20 results/page). |
| `--output` | no | `leads.csv` | Output CSV path. |
| `--dry-run` | no | off | Run without writing the CSV. |
| `-v` / `-vv` | no | off | INFO / DEBUG logging. |

### Example: expand to Saskatchewan

```powershell
lead-finder --category "bakery" --region "Saskatchewan" --cities "Regina,Saskatoon,Moose Jaw" --limit 50
```

---

## Configuration

| Env var | Required | Description |
|---|---|---|
| `GOOGLE_PLACES_API_KEY` | yes | Google Cloud API key with **Places API (New)** enabled. Loaded from `.env` or process env. |

---

## Architecture

High-level data flow:

```mermaid
flowchart LR
    A[CLI args] --> B[Config<br/>.env validation]
    B --> C[PlacesClient]
    C -->|per city + pagination| D[(Google Places API)]
    D --> C
    C --> E[Raw places]
    E --> F[Dedupe by place_id]
    F --> G[apply_filters]
    G --> H[Sort by review count<br/>+ optional limit]
    H --> I[place_to_row]
    I --> J[CSV export]
    G -.-> K[FilterStats]
    J --> L[Summary]
    K --> L
```

For a deeper module-level writeup, see [docs/architecture.md](docs/architecture.md).

---

## Project structure

```
lead-finder/
├── src/lead_finder/
│   ├── cli.py              # argparse entry point
│   ├── config.py           # env loading + validation
│   ├── places_client.py    # Google Places API wrapper with retry
│   ├── filters.py          # lead qualification rules
│   └── exporter.py         # CSV writing
├── tests/
│   ├── test_filters.py     # 24 tests
│   └── test_exporter.py    # 8 tests
├── docs/
│   └── architecture.md
├── pyproject.toml
├── requirements.txt
└── .env.example
```

---

## Running the tests

```powershell
pip install -e ".[dev]"
pytest
```

Tests are hermetic — no network calls. They cover the filtering rules and CSV exporter against fixture data.

---

## Limitations & future work

- **No email addresses.** The Places API doesn't return business emails by design. Phone + Google Maps URL is what you get; plan your outreach around that.
- **No cross-run dedupe.** Each invocation is stateless. Run the same command twice and you get the same CSV twice.
- **Single category per run.** Want three categories? Three commands.
- **Text Search recall ceiling.** Google caps Text Search at ~60 results per query (3 pages × 20). Dense cities may have more businesses than this surfaces.
- **Future**: JSON output mode; concurrent per-city requests; a web UI for non-technical users; cross-run diff tool to surface *new* leads since last run.

---

## License

MIT — see [LICENSE](LICENSE).
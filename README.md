# lead-finder

> A small CLI that finds local businesses with no website on Google, ranks them by how established they look, and exports a clean CSV of qualified leads for cold-call outreach.

Built for small web-dev freelancers who sell websites to local businesses and need a reproducible way to surface prospects.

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
- **Unit tested** (pure business logic) with `pytest`.

---

## CSV output

```
business_name, category, city, address, phone, google_maps_url,
rating, total_reviews, hours_today, place_id, status, notes
```

`status` defaults to `not_called` and `notes` is empty — fill them in as you work the list.

*[screenshot placeholder — drop a screenshot of `leads.csv` opened in Excel here]*

---

## Install (Windows, beginner-friendly)

### 1. Install Python 3.10+

Download from https://www.python.org/downloads/windows/. On the first install screen, **tick "Add python.exe to PATH"** before clicking Install. Verify in a fresh PowerShell:

```powershell
python --version
```

### 2. Clone / open the project folder

```powershell
cd C:\Users\User\Desktop\lead-finder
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

## Running the tests

```powershell
pip install -e ".[dev]"
pytest
```

Tests are hermetic — no network calls. They cover the filtering rules and CSV exporter.

---

## Limitations & future work

- **No email addresses.** The Places API doesn't return business emails. Phone + Google Maps URL is what you get; plan your outreach around that.
- **No cross-run dedupe.** Each invocation is stateless. Run the same command twice and you get the same CSV twice.
- **Single category per run.** Want three categories? Three commands.
- **Text Search recall ceiling.** Google caps Text Search at ~60 results per query (3 pages × 20). Dense cities may have more businesses than this surfaces.
- **Future**: JSON output mode; concurrent per-city requests; a web UI for non-technical users; cross-run diff tool to surface *new* leads since last run.

---

## License

MIT — see [LICENSE](LICENSE).

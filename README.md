# Quorum Legislative Data Challenge

## Project Structure

```
quorum-home-test/
├── app/
│   ├── data_processor.py   # CSV loading + vote counting logic
│   ├── main.py             # FastAPI routes and lifespan
│   └── models.py           # Pydantic response models
├── input/                  # Place your four input CSVs here
│   ├── bills.csv
│   ├── legislators.csv
│   ├── vote_results.csv
│   └── votes.csv
├── output/                 # Generated automatically on startup
├── pyproject.toml
├── uv.lock
└── README.md
```

---

## Prerequisites

This project is managed with [uv](https://docs.astral.sh/uv/) by Astral.
Install it once if you haven't already:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Verify the installation:

```bash
uv --version
```

---

## How to Run

### 1. Clone the repository and install dependencies

`uv sync` reads `pyproject.toml` and `uv.lock` to create an isolated
virtual environment and install all pinned dependencies in one step —
no manual `pip install` or `venv` activation required.

```bash
git clone <repo-url>
cd quorum-home-test
uv sync
```

### 2. Place your input CSV files

Put the four required files inside the `input/` directory:

```
input/
├── bills.csv
├── legislators.csv
├── vote_results.csv
└── votes.csv
```

### 3. Start the API server

```bash
uv run uvicorn app.main:app --reload --port 8000
```

`uv run` executes the command inside the project's virtual environment
without needing to activate it first.

On startup the server automatically:
- Loads all four input CSV files
- Computes support/oppose counts
- Writes both output CSV files to `output/`

### 4. Use the API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/legislators` | JSON: legislator support/oppose counts |
| GET | `/bills` | JSON: bill supporter/opposer counts + sponsor |
| POST | `/generate` | Regenerate the output CSV files |
| GET | `/download/legislators` | Download `legislators-support-oppose-count.csv` |
| GET | `/download/bills` | Download `bills-support-oppose-count.csv` |

Interactive docs (Swagger UI): http://localhost:8000/docs

---

## Common uv Commands

| Command | Description |
|---------|-------------|
| `uv sync` | Install / update all dependencies from `uv.lock` |
| `uv add <package>` | Add a new dependency and update `uv.lock` |
| `uv remove <package>` | Remove a dependency |
| `uv run <command>` | Run a command inside the project environment |
| `uv lock` | Regenerate `uv.lock` from `pyproject.toml` |
| `uv python install 3.12` | Install a specific Python version via uv |

---

## Write-up

### 1. Time Complexity and Tradeoffs

The solution is **O(L + B + V + VR)** — linear in the total number of rows
across all four files — where:
- L = number of legislators
- B = number of bills
- V = number of votes
- VR = number of vote results

**Load phase:**
Each of the four CSV files is read exactly once. Legislators, bills, and
votes are stored in hash maps (Python `dict`), so lookups are O(1).

**Count phase:**
`vote_results.csv` is read in a single pass. For each row we:
1. Look up `vote_id → bill_id` in the votes dict — O(1)
2. Increment the appropriate counter — O(1)

`defaultdict(int)` eliminates the need to check for key existence before
incrementing, keeping the inner loop clean and constant-time.

**Output phase:**
We iterate once over legislators and once over bills to build the response
objects and write the CSV rows — O(L + B).

**Tradeoffs:**
- Everything is held in memory. For datasets that don't fit in RAM, a
  database (even SQLite) would be more appropriate.
- We do not sort output rows. If ordering matters (e.g. by legislator name),
  an `O(n log n)` sort step could be added to `get_legislator_stats()` and
  `get_bill_stats()` with minimal impact.
- We read all four files eagerly on startup (via the FastAPI `lifespan` handler).
  Lazy loading on first request would reduce startup latency if the files
  are large, at the cost of a slower first response.

---

### 2. Adding New Columns (e.g. "Bill Voted On Date", "Co-Sponsors")

The data layer and API layer are separated, so adding a new column is a
two-step change in two focused places:

**Step 1 — Extend the Pydantic model** (`models.py`):
```python
class BillResponse(BaseModel):
    id: int
    title: str
    supporter_count: int
    opposer_count: int
    primary_sponsor: str
    voted_on_date: str          # new field
    co_sponsors: list[str]      # new field
```

**Step 2 — Populate the field** (`data_processor.py`):
- For `voted_on_date`: store the date from `votes.csv` in `self._votes`
  (currently only `bill_id` is stored) and surface it in `get_bill_stats()`.
- For `co_sponsors`: add a `co_sponsors.csv` file, load it into a
  `dict[bill_id, list[legislator_id]]`, resolve names in `get_bill_stats()`.

No changes to routing or the FastAPI endpoints are needed — the updated
model flows through automatically.

---

### 3. Receiving a Filtered List Instead of Full CSVs

If the input changes from "full CSV files" to "a list of specific
legislator IDs or bill IDs to generate a report for", the processor
logic stays the same — only the **input step** changes:

```python
# Instead of reading from CSV:
def load_legislators_from_list(self, legislator_ids: list[int]) -> None:
    # Query an API, database, or in-memory list
    self._legislators = fetch_legislators_by_ids(legislator_ids)
```

The counting and output methods are completely unchanged because they
only depend on `self._legislators` and `self._bills` being populated —
they don't care how those dicts were built.

In a FastAPI context this maps naturally to a request body:
```python
@app.post("/generate-for-legislators")
def generate_for_legislators(ids: list[int]):
    processor.load_legislators_from_list(ids)
    ...
```

---

### 4. Time Spent

Approximately **2 hours**:
- 20 min: reading the spec and planning the data model
- 60 min: writing `data_processor.py`, `models.py`, and `main.py`
- 20 min: writing tests and verifying output
- 20 min: writing this README
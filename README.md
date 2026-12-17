# Furnishka CRM Lifecycle ETL: Meta Lead Fetcher

An idempotent Meta Lead Ads ETL pipeline with a system design document, interactive Jupyter notebook, containerized PostgreSQL database, and `pytest` test suite managed with `uv`.

## Project Structure
- **Part A**: [DESIGN.md](DESIGN.md) — Architecture, data flow, schema, and design decisions.
- **Part B**: [lead_fetcher.ipynb](lead_fetcher.ipynb) & `src/` — ETL implementation (supports Live Meta Graph API and Offline Mode via `data/meta_leads_sample.json`).
- **Part C**: [docker-compose.yml](docker-compose.yml) & [db/init.sql](db/init.sql) — Containerized PostgreSQL 16 database (mapped to host port `5433`).
- **Part D**: [tests/test_lead_fetcher.py](tests/test_lead_fetcher.py) — `pytest` unit tests.

## Setup

1. Create the virtual environment and install dependencies with `uv`:
   ```bash
   uv sync
   ```

2. Configure environment variables (optional for Offline Mode):
   ```bash
   cp .env.sample .env
   ```

## Database Commands (Part C)

Start the PostgreSQL container in the background and wait until healthy:
```bash
docker compose up -d --wait
```

Check container status and logs:
```bash
docker compose ps
docker compose logs -f leads-db
```

Inspect `seen_leads` in PostgreSQL:
```bash
docker exec -it furnishka-leads-db psql -U furnishka -d leads_db
```
Inside `psql`:
```sql
\dt
SELECT * FROM seen_leads;
\q
```

Stop the container:
```bash
docker compose down
```

### Reset to a Clean Database State
Clear only the `seen_leads` table and generated output files:
```bash
docker exec furnishka-leads-db psql -U furnishka -d leads_db -c "TRUNCATE TABLE seen_leads;"
rm -f new_leads.json new_leads.csv
```

Or perform a full reset (destroys container and volume, then recreates from `db/init.sql`):
```bash
docker compose down -v
docker compose up -d --wait
rm -f new_leads.json new_leads.csv
```

## Running the Pipeline (Part B)

Open the notebook in the browser:
```bash
uv run jupyter notebook lead_fetcher.ipynb
```

Or execute the notebook headlessly from the terminal:
```bash
uv run jupyter nbconvert --to notebook --execute --inplace lead_fetcher.ipynb
```

Run via the CLI:
```bash
uv run python -m src.lead_fetcher --output json
uv run python -m src.lead_fetcher --output csv
```

## Running Tests (Part D)
```bash
uv run pytest -v
```

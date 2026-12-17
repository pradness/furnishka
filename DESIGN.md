# Part A: Meta Lead Fetcher ETL Design

## 1. Overview
This project implements an idempotent ETL pipeline that extracts Lead Ads data from Meta's Graph API (or an offline JSON sample when no live token is configured), normalizes the nested payload into a flat CRM-ready schema, filters out leads without contact information, deduplicates against a PostgreSQL database, and exports newly discovered leads to JSON or CSV.

## 2. Architecture & Data Flow

```mermaid
flowchart LR
    A["Meta Graph API v16.0\n(or data/meta_leads_sample.json)"] --> B["Extract\n(Pagination + 5xx Retry)"]
    B --> C["Transform\n(Flatten field_data)"]
    C --> D{"Has email or phone?"}
    D -- "No" --> E["Log & Skip"]
    D -- "Yes" --> F{"Seen in PostgreSQL?"}
    F -- "Yes" --> G["Skip Duplicate"]
    F -- "No" --> H["Insert into seen_leads"]
    H --> I["Export new_leads.json / .csv"]
```

## 3. Normalized Lead Schema
Meta returns each lead with a nested `field_data` array of `{name, values}` objects. Normalization flattens this into:

| Field | Type | Description |
| :--- | :--- | :--- |
| `lead_id` | `TEXT` (PK) | Unique Meta Lead ID |
| `created_time` | `TIMESTAMPTZ` | Lead submission timestamp |
| `full_name` | `TEXT` | Lead's full name (optional) |
| `email` | `TEXT` | Lead's email address (optional if phone present) |
| `phone` | `TEXT` | Lead's phone number (optional if email present) |

## 4. Database Schema (PostgreSQL)
A single `seen_leads` table tracks all processed leads and stores their normalized attributes:

```sql
CREATE TABLE IF NOT EXISTS seen_leads (
    lead_id TEXT PRIMARY KEY,
    created_time TIMESTAMPTZ,
    full_name TEXT,
    email TEXT,
    phone TEXT,
    fetched_at TIMESTAMPTZ DEFAULT NOW()
);
```

## 5. Key Design Decisions
- **Idempotency**: Before exporting a lead, `seen_leads` is checked by `lead_id`. Inserts use `ON CONFLICT (lead_id) DO NOTHING` so re-running the pipeline never produces duplicate records.
- **Pagination**: The extractor follows `paging.next` cursors until all pages from Meta's Graph API are retrieved.
- **Error Handling & Retries**: Transient `5xx` responses from Meta's API trigger a brief wait and retry once before raising an HTTP error.
- **Data Quality Validation**: Leads missing both `email` and `phone` are logged as warnings/errors and skipped so incomplete records do not enter the CRM export.
- **Live vs. Offline Mode**: If `META_ACCESS_TOKEN` and `LEAD_FORM_ID` are missing or still set to placeholder values, the pipeline falls back to `data/meta_leads_sample.json` for local testing.

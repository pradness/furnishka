import argparse
import csv
import json
import logging
import os
import time
import requests
from dotenv import load_dotenv
from src.db import LeadDatabase


DEFAULT_DATABASE_URL = "postgresql://furnishka:furnishka@localhost:5433/leads_db"


def load_configuration():
    load_dotenv()
    return {
        "access_token": os.getenv("META_ACCESS_TOKEN", ""),
        "form_id": os.getenv("LEAD_FORM_ID", ""),
        "database_url": os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL),
    }


def has_live_credentials(config):
    token = config.get("access_token", "")
    form_id = config.get("form_id", "")
    if not token or token == "your_access_token_here":
        return False
    if not form_id or form_id == "your_lead_form_id_here":
        return False
    return True


def fetch_leads_from_api(access_token, form_id, since=None):
    url = f"https://graph.facebook.com/v16.0/{form_id}/leads"
    params = {"access_token": access_token, "fields": "field_data,created_time,id"}
    if since:
        params["since"] = since

    all_leads = []
    while url:
        response = requests.get(url, params=params, timeout=30)
        if response.status_code >= 500:
            logging.warning("Server error %s, retrying once", response.status_code)
            time.sleep(1)
            response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        payload = response.json()
        all_leads.extend(payload.get("data", []))
        url = payload.get("paging", {}).get("next")
        params = None
    return all_leads


def load_leads_from_sample_file(file_path="data/meta_leads_sample.json"):
    with open(file_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload.get("data", [])


def normalize_raw_lead(raw_lead):
    normalized = {
        "lead_id": raw_lead.get("id"),
        "created_time": raw_lead.get("created_time"),
    }
    for field in raw_lead.get("field_data", []):
        name = field.get("name")
        values = field.get("values") or []
        if name:
            normalized[name] = values[0] if values else None
    return normalized


def has_contact_information(lead):
    return bool(lead.get("email") or lead.get("phone"))


def filter_and_store_new_leads(raw_leads, database):
    new_leads = []
    for raw_lead in raw_leads:
        lead = normalize_raw_lead(raw_lead)
        if not has_contact_information(lead):
            logging.error("Skipping lead %s missing contact info", lead.get("lead_id"))
            continue
        if database.is_lead_seen(lead["lead_id"]):
            continue
        database.mark_lead_seen(lead)
        new_leads.append(lead)
    return new_leads


def export_leads_to_json(leads, output_path="new_leads.json"):
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(leads, handle, indent=2)


def export_leads_to_csv(leads, output_path="new_leads.csv"):
    if not leads:
        return
    fieldnames = list(leads[0].keys())
    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(leads)


def run_lead_pipeline(since=None, output_format="json", sample_file="data/meta_leads_sample.json"):
    logging.basicConfig(level=logging.INFO)
    config = load_configuration()
    database = LeadDatabase(config["database_url"])

    try:
        if has_live_credentials(config):
            raw_leads = fetch_leads_from_api(config["access_token"], config["form_id"], since)
        else:
            logging.info("Using offline sample leads from %s", sample_file)
            raw_leads = load_leads_from_sample_file(sample_file)

        new_leads = filter_and_store_new_leads(raw_leads, database)
        if new_leads:
            if output_format == "json":
                export_leads_to_json(new_leads)
            else:
                export_leads_to_csv(new_leads)
        return raw_leads, new_leads
    finally:
        database.close()


def main():
    parser = argparse.ArgumentParser(description="Fetch Meta leads from a Lead Ads form")
    parser.add_argument("--since", help="ISO timestamp to fetch leads since")
    parser.add_argument("--output", choices=["json", "csv"], default="json")
    args = parser.parse_args()

    raw_leads, new_leads = run_lead_pipeline(since=args.since, output_format=args.output)
    print(f"Fetched {len(raw_leads)} leads, {len(new_leads)} new")


if __name__ == "__main__":
    main()

import csv
import json
from unittest.mock import MagicMock, patch
import pytest
from src.lead_fetcher import (
    export_leads_to_csv,
    export_leads_to_json,
    fetch_leads_from_api,
    filter_and_store_new_leads,
    has_contact_information,
    has_live_credentials,
    normalize_raw_lead,
)


class InMemoryLeadDatabase:
    def __init__(self):
        self.seen_ids = set()
        self.stored_leads = []

    def is_lead_seen(self, lead_id):
        return lead_id in self.seen_ids

    def mark_lead_seen(self, lead):
        self.seen_ids.add(lead["lead_id"])
        self.stored_leads.append(lead)


def test_normalize_raw_lead_flattens_fields():
    raw_lead = {
        "id": "1001",
        "created_time": "2025-07-24T12:34:56+0000",
        "field_data": [
            {"name": "full_name", "values": ["Alice Singh"]},
            {"name": "email", "values": ["alice@example.com"]},
            {"name": "phone", "values": ["+918123456789"]},
        ],
    }

    normalized = normalize_raw_lead(raw_lead)

    assert normalized == {
        "lead_id": "1001",
        "created_time": "2025-07-24T12:34:56+0000",
        "full_name": "Alice Singh",
        "email": "alice@example.com",
        "phone": "+918123456789",
    }


def test_has_contact_information_requires_email_or_phone():
    assert has_contact_information({"email": "a@b.com"}) is True
    assert has_contact_information({"phone": "+911234567890"}) is True
    assert has_contact_information({"full_name": "Bob Kumar"}) is False


def test_has_live_credentials_rejects_placeholders():
    assert has_live_credentials({"access_token": "your_access_token_here", "form_id": "123"}) is False
    assert has_live_credentials({"access_token": "real_token", "form_id": "your_lead_form_id_here"}) is False
    assert has_live_credentials({"access_token": "real_token", "form_id": "123"}) is True


def test_fetch_leads_from_api_handles_pagination():
    first_page = MagicMock(status_code=200)
    first_page.json.return_value = {
        "data": [{"id": "1"}],
        "paging": {"next": "https://graph.facebook.com/v16.0/next_page"},
    }
    second_page = MagicMock(status_code=200)
    second_page.json.return_value = {
        "data": [{"id": "2"}],
        "paging": {},
    }

    with patch("src.lead_fetcher.requests.get", side_effect=[first_page, second_page]) as mock_get:
        leads = fetch_leads_from_api("token", "form_1")

    assert leads == [{"id": "1"}, {"id": "2"}]
    assert mock_get.call_count == 2


def test_fetch_leads_from_api_retries_once_on_server_error():
    error_response = MagicMock(status_code=503)
    ok_response = MagicMock(status_code=200)
    ok_response.json.return_value = {"data": [{"id": "10"}], "paging": {}}

    with patch("src.lead_fetcher.requests.get", side_effect=[error_response, ok_response]):
        with patch("src.lead_fetcher.time.sleep"):
            leads = fetch_leads_from_api("token", "form_1")

    assert leads == [{"id": "10"}]


def test_filter_and_store_new_leads_is_idempotent():
    database = InMemoryLeadDatabase()
    raw_leads = [
        {
            "id": "1001",
            "created_time": "2025-07-24T12:34:56+0000",
            "field_data": [
                {"name": "full_name", "values": ["Alice Singh"]},
                {"name": "email", "values": ["alice@example.com"]},
            ],
        },
        {
            "id": "1002",
            "created_time": "2025-07-24T13:00:00+0000",
            "field_data": [{"name": "full_name", "values": ["Bob Kumar"]}],
        },
    ]

    first_run = filter_and_store_new_leads(raw_leads, database)
    second_run = filter_and_store_new_leads(raw_leads, database)

    assert len(first_run) == 1
    assert first_run[0]["lead_id"] == "1001"
    assert second_run == []


def test_export_leads_to_json_and_csv(tmp_path):
    leads = [
        {
            "lead_id": "1001",
            "created_time": "2025-07-24T12:34:56+0000",
            "full_name": "Alice Singh",
            "email": "alice@example.com",
            "phone": "+918123456789",
        }
    ]
    json_path = tmp_path / "out.json"
    csv_path = tmp_path / "out.csv"

    export_leads_to_json(leads, json_path)
    export_leads_to_csv(leads, csv_path)

    with open(json_path, "r", encoding="utf-8") as handle:
        assert json.load(handle) == leads

    with open(csv_path, "r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
        assert len(rows) == 1
        assert rows[0]["lead_id"] == "1001"
        assert rows[0]["email"] == "alice@example.com"

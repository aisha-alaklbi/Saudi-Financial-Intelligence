"""Load the reviewed, bundled statements without fetching or parsing PDFs."""
import json
import logging
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from finance import Record, complete, validate

OFFICIAL = "Saudi Banks – Official Financial Data"
DEMO = "Synthetic demo"
UPLOAD = "Uploaded disclosures"
BANKS = {
    "Al Rajhi Bank": {"alrajhibank.com.sa"},
    "Saudi National Bank": {"alahli.com"},
    "Bank Albilad": {"bankalbilad.com"},
}
BUNDLE = Path(__file__).parent / "data" / "official-financial-data.json"


def decode_bundle(payload):
    if payload["version"] != 1:
        raise ValueError("Unsupported official library version")
    docs = {}
    for doc in payload["documents"]:
        company, year = doc["company"], doc["year"]
        site = urlsplit(doc["url"])
        host = (site.hostname or "").removeprefix("www.")
        if (company not in BANKS or year not in (2024,2025) or doc["language"] not in ("ar","en")
                or host not in BANKS[company] | {"saudiexchange.sa"}
                or site.scheme != "https" or site.username or site.password
                or not doc["filename"].lower().endswith(".pdf") or doc["id"] in docs):
            raise ValueError("Invalid publication metadata")
        if date.fromisoformat(doc["publication_date"]).year <= year:
            raise ValueError("Publication date must follow fiscal year end")
        docs[doc["id"]] = doc
    required = {(company, year) for company in BANKS for year in (2024,2025)}
    if {(d["company"],d["year"]) for d in docs.values()} != required:
        raise ValueError("The collection must cover all six issuer-years")
    records = tuple(Record(**row) for row in payload["records"])
    if len({r.id for r in records}) != len(records):
        raise ValueError("Duplicate record identifiers")
    for r in records:
        d = docs[r.document_id]
        if ((r.company,r.url,r.document) != (d["company"],d["url"],d["filename"])
                or r.sector != "Banking" or r.scope != "Consolidated"
                or r.page < 1 or not r.evidence.strip()
                or (r.value is not None and not Decimal(r.value).is_finite())
                or r.period not in (f'{d["year"]}-FY',f'{d["year"]-1}-FY')
                or (r.reviewed and not complete(r))):
            raise ValueError("Financial record is missing source or review information")
    checked = validate(records)
    verified = [r for r in checked if r.status == "Verified against source" and r.period in ("2024-FY","2025-FY")]
    if len({(r.company,r.period,r.indicator) for r in verified}) < 30:
        raise ValueError("At least 30 distinct source-reviewed records are required")
    if {(r.company,int(r.period[:4])) for r in verified
        if int(r.period[:4]) == docs[r.document_id]["year"]} != required:
        raise ValueError("Source verification must cover all six current-year statements")
    return records, docs


@st.cache_data
def official_bundle():
    if not BUNDLE.is_file():
        return (), {}
    try:
        return decode_bundle(json.loads(BUNDLE.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError):
        logging.exception("Official library did not pass publication checks")
        return (), {}

"""Synthetic publication-gate tests. These records never ship as bank data."""
from dataclasses import asdict, replace
import unittest

from finance_demo import demo_records
from official_library import BANKS, decode_bundle


def synthetic_bundle():
    sources = [r for r in demo_records()
               if r.company == "Illustrative Bank A" and r.period == "2025-FY"][:5]
    payload = {"version":1,"documents":[],"records":[]}
    for company,hosts in BANKS.items():
        for year in (2024,2025):
            doc = dict(id=f"{company}-{year}",company=company,year=year,language="en",
                       filename=f"fixture-{year}.pdf",publication_date=f"{year+1}-03-01",
                       url=f"https://{next(iter(hosts))}/fixture-{year}.pdf")
            payload["documents"].append(doc)
            for item in sources:
                payload["records"].append(asdict(replace(item,id=f'{doc["id"]}-{item.id}',
                    company=company,document_id=doc["id"],period=f"{year}-FY",
                    document=doc["filename"],url=doc["url"],reviewed=True)))
    return payload


class OfficialLibraryTests(unittest.TestCase):
    def test_accepts_full_reviewed_collection(self):
        records, docs = decode_bundle(synthetic_bundle())
        self.assertEqual((len(records),len(docs)),(30,6))

    def test_rejects_under_review_threshold(self):
        payload = synthetic_bundle()
        payload["records"][0]["reviewed"] = False
        with self.assertRaisesRegex(ValueError,"30 distinct"):
            decode_bundle(payload)

    def test_rejects_unofficial_source(self):
        payload = synthetic_bundle()
        payload["documents"][0]["url"] = "https://bankalbilad.com.example.org/report.pdf"
        with self.assertRaisesRegex(ValueError,"publication metadata"):
            decode_bundle(payload)

    def test_reviewed_bundle_is_default_and_keeps_upload_separate(self):
        from pathlib import Path
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        from official_library import OFFICIAL

        bundle = decode_bundle(synthetic_bundle())
        with (patch("official_library.official_bundle", return_value=bundle),
              patch("finance_dashboard.official_bundle", return_value=bundle)):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                    default_timeout=25).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["dataset"], OFFICIAL)
            app.radio(key="overview-official-period").set_value("2024-FY").run()
            app.radio(key="page").set_value("Document Center").run()
            self.assertFalse(app.get("file_uploader"))
            app.radio(key="dataset_choice").set_value("Uploaded disclosures").run()
            self.assertTrue(app.get("file_uploader"))
            app.radio(key="dataset_choice").set_value("Synthetic demo").run()
            app.radio(key="page").set_value("Overview").run()
            self.assertEqual(app.radio(key="overview-period").value,"2025-FY")

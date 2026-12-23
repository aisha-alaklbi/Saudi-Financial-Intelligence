import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from finance_demo import demo_records
from research_finance import recorded_amounts, restrict_passages

ROOT = Path(__file__).resolve().parents[1]


class FinalQA(unittest.TestCase):
    def test_demo_upload_visibility_and_dataset_lifecycle(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
        app.radio(key="page").set_value("Document Center").run()
        self.assertFalse(app.get("file_uploader"))
        self.assertTrue(app.button(key="document-demo"))
        app.radio(key="dataset_choice").set_value("Uploaded disclosures").run()
        self.assertTrue(app.get("file_uploader"))
        app.radio(key="locale").set_value("ar").run()
        self.assertEqual(app.session_state["dataset"],"Uploaded disclosures")
        self.assertTrue(app.get("file_uploader"))
        app.radio(key="dataset_choice").set_value("Synthetic demo").run()
        self.assertFalse(app.get("file_uploader"))
        app.button(key="document-demo").click().run()
        self.assertEqual(app.radio(key="page").value,"Overview")
        self.assertEqual(app.session_state["dataset"],"Synthetic demo")
        self.assertTrue(any("12,480" in block.value for block in app.markdown))

    def test_recorded_answer_matches_source_and_abstains(self):
        records = demo_records()
        for prompt in (
            "What was net profit for Illustrative Bank A in 2025?",
            "كم بلغ صافي الربح للمصرف الافتراضي أ في ٢٠٢٥؟",
        ):
            found = recorded_amounts(prompt,records)
            self.assertEqual([(r.value,r.period,r.page) for r in found],
                             [("4910000000","2025-FY",1)])
        self.assertFalse(recorded_amounts("What was revenue for Apple in 2025?",records))
        self.assertFalse(recorded_amounts("What was net profit for Illustrative Bank A in 2028?",records))
        self.assertFalse(recorded_amounts("What was net profit in 2025?",records))
        self.assertIsNone(recorded_amounts("What risks were mentioned?",records))

    def test_passage_retrieval_excludes_unknown_year(self):
        rows=[{"text":"Revenue rose","period":"2025-FY"},
              {"text":"Revenue fell","period":""}]
        self.assertEqual(restrict_passages(rows,"Revenue in ٢٠٢٥?"),rows[:1])
        self.assertEqual(restrict_passages(rows,"Revenue in 2026?"),[])

    def test_rejects_over_page_limit_before_extraction(self):
        from io import BytesIO
        from pypdf import PdfWriter
        from documents import ingest

        writer = PdfWriter()
        for _ in range(301):
            writer.add_blank_page(width=120, height=120)
        pdf = BytesIO()
        writer.write(pdf)
        with self.assertRaisesRegex(ValueError, "at most 300 pages"):
            ingest("oversized.pdf",pdf.getvalue())

    def test_all_six_demo_formula_outputs(self):
        from decimal import Decimal
        from finance import calculations, canonical, validate

        bank_a = [r for r in canonical(validate(demo_records())) if r.document_id=="fixture-1"]
        current = {r.indicator:r for r in bank_a if r.period=="2025-FY"}
        prior = {r.indicator:r for r in bank_a if r.period=="2024-FY"}
        expected = {
            "Bank operating income growth": Decimal(124000)/Decimal(11240),
            "Net profit growth": Decimal(57000)/Decimal(4340),
            "Net profit margin": Decimal(491000)/Decimal(12480),
            "Liabilities-to-assets": Decimal(13500000)/Decimal(160500),
            "Return on assets": Decimal(491000)/Decimal(152750),
            "Return on equity": Decimal(491000)/Decimal(24000),
        }
        actual = calculations(current,prior)
        self.assertEqual({name:value for name,value,_,_ in actual},expected)
        for _,_,formula,inputs in actual:
            self.assertTrue(formula)
            self.assertTrue(all(r.page>0 and r.evidence for r in inputs))

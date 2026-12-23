import unittest
from io import BytesIO
from pathlib import Path

from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas
from streamlit.testing.v1 import AppTest

from documents import ingest
from research import grounded_excerpt, lexical_search


class DocumentsTest(unittest.TestCase):
    def test_page_provenance(self):
        stream = BytesIO()
        canvas = Canvas(stream)
        canvas.drawString(30, 100, "First page")
        canvas.showPage()
        canvas.drawString(30, 100, "Net profit was discussed here.")
        canvas.save()
        doc = ingest("report.pdf", stream.getvalue())
        self.assertEqual(doc["pages"], 2)
        self.assertEqual(doc["passages"][1]["page"], 2)
        self.assertEqual(doc["id"], ingest("duplicate.pdf", stream.getvalue())["id"])

    def test_invalid_and_encrypted(self):
        with self.assertRaises(ValueError):
            ingest("broken.pdf", b"%PDF- trash")
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.encrypt("password")
        output = BytesIO()
        writer.write(output)
        with self.assertRaisesRegex(ValueError, "encrypted"):
            ingest("locked.pdf", output.getvalue())

    def test_retrieval_and_citation(self):
        rows = [{"text":"Net profit increased during the period.", "page":2}]
        self.assertEqual(lexical_search(rows, "net profit")[0]["page"], 2)
        self.assertFalse(lexical_search(rows, "commodity risk"))
        self.assertIsNone(grounded_excerpt("profit", rows, lambda *a, **k: [{"generated_text":"[1] Invented financial data goes here."}]))
        self.assertIn("[1]", grounded_excerpt("profit", rows, lambda *a, **k: [{"generated_text":"[1] Net profit increased during the period."}]))


class DashboardTest(unittest.TestCase):
    def test_navigation(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
        for page in ["Document Center", "Sentiment Analysis", "Financial Indicators", "AI Research Assistant", "About"]:
            app.radio(key="page").set_value(page).run()
            self.assertFalse(app.exception, page)
            self.assertEqual(app.title[0].value, page)

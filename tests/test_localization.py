import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from indicators import topics
from localization import LOCALES, browser_locale, csv_bytes
from research import lexical_search, sentiment

ROOT = Path(__file__).resolve().parents[1]


class LocalizationTest(unittest.TestCase):
    def test_catalog_and_browser_preferences(self):
        self.assertEqual(LOCALES["en"].keys(), LOCALES["ar"].keys())
        self.assertEqual(browser_locale("ar-SA,en;q=0.8"), "ar")
        self.assertEqual(browser_locale("fr,en;q=0.9,ar;q=0.2"), "en")
        self.assertEqual(browser_locale("fr"), "en")

    def test_indicators_and_cross_language_fallback(self):
        self.assertIn("Net profit", topics("ازداد صافِي الرِّبح خلال الفترة"))
        self.assertIn("Revenue", topics("إِيرَادَات الشركة"))
        self.assertIn("Cash flow", topics("Cash flows rose."))
        rows = [{"text": "Revenue rose by SAR 10 million.", "page": 3},
                {"text": "ارتفع صافي الربح خلال الفترة.", "page": 7}]
        self.assertEqual(lexical_search(rows, "ماذا عن الإيرادات؟")[0]["page"], 3)
        self.assertEqual(lexical_search(rows, "What was net profit?")[0]["page"], 7)

    def test_csv_retains_arabic_and_original_values(self):
        frame = pd.DataFrame([{"text": "صافي الربح ١٠ ملايين ريال", "score": .9}])
        data = csv_bytes(frame, {"text": "المقطع", "score": "الثقة"})
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(data.decode("utf-8-sig").splitlines(),
                         ["المقطع,الثقة", "صافي الربح ١٠ ملايين ريال,0.9"])

    def test_sentiment_model_resources_use_language_cache(self):
        pipeline = Mock(side_effect=lambda *args, **kwargs: object())
        sentiment.clear()
        try:
            with patch.dict("sys.modules", {"transformers": SimpleNamespace(pipeline=pipeline)}):
                english = sentiment(False)
                arabic = sentiment(True)
                self.assertIs(sentiment(False), english)
                self.assertIs(sentiment(True), arabic)
                self.assertNotEqual(english, arabic)
                self.assertEqual(pipeline.call_count, 2)
        finally:
            sentiment.clear()

    def test_pages_and_state(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        app.radio(key="page").set_value("Document Center").run()
        app.radio(key="dataset_choice").set_value("Uploaded disclosures").run()
        app.session_state["docs"] = {"test": {
            "id": "test", "name": "sample.pdf", "company": "شركة الاختبار",
            "period": "2025", "url": "", "published": "", "size": 120,
            "pages": 1, "truncated": False,
            "passages": [{"page": 1, "text": "إيرادات الشركة بلغت ١٠ ملايين ريال."}]
        }}
        app.session_state["ratings"] = {"Uploaded disclosures": pd.DataFrame([{
            "company": "شركة الاختبار", "source": "sample.pdf", "period": "2025",
            "label": "positive", "score": .9, "text": "إيرادات الشركة",
            "document_id": "test", "page": 1,
        }])}
        app.session_state["chats"] = {"Uploaded disclosures": [
            ("ماذا عن الإيرادات؟", "إيرادات الشركة", [], "Semantic cosine similarity")
        ]}
        app.radio(key="page").set_value("Sentiment Analysis").run()
        app.multiselect(key="sent-labels").set_value(["positive"]).run()
        app.text_input(key="sent-query").set_value("إيرادات").run()
        app.radio(key="locale").set_value("ar").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.multiselect(key="sent-labels").value, ["positive"])
        self.assertEqual(app.text_input(key="sent-query").value, "إيرادات")
        self.assertEqual(app.session_state["dataset"], "Uploaded disclosures")
        self.assertIn("test", app.session_state["docs"])
        self.assertIn("Uploaded disclosures", app.session_state["ratings"])
        self.assertEqual(len(app.session_state["chats"]["Uploaded disclosures"]), 1)
        for page in ("Document Center", "Sentiment Analysis", "Financial Indicators", "AI Research Assistant", "About"):
            app.radio(key="page").set_value(page).run()
            self.assertFalse(app.exception, page)
            self.assertEqual(app.title[0].value, LOCALES["ar"][page])
        app.radio(key="page").set_value("Overview").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("الذكاء المالي السعودي" in block.value for block in app.markdown))


if __name__ == "__main__":
    unittest.main()

import unittest
import csv
from dataclasses import replace
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
from streamlit.testing.v1 import AppTest

from evaluate_finance import evaluate
from finance import (calculations, canonical, decimal_value, extract_financial,
                     parse_table, period_of, position_check, validate)
from finance_demo import demo_records
from finance_store import read, remove, save

META = {"id":"test","company":"Illustration","name":"test.pdf"}


class ExtractionTest(unittest.TestCase):
    def test_english_ruled_pdf(self):
        stream = BytesIO()
        pdf = Canvas(stream)
        pdf.drawString(45,760,"Consolidated Income Statement - Annual - SAR millions")
        table = Table([["Indicator","2025 Current","2024 Comparative"],
                       ["Revenue","12,400","11,200"],["Net profit","(4,900)","4,300"]])
        table.setStyle(TableStyle([("GRID",(0,0),(-1,-1),1,colors.black)]))
        table.wrapOn(pdf,500,100)
        table.drawOn(pdf,45,650)
        pdf.save()
        records = extract_financial(stream.getvalue(),META)
        actual = {(r.indicator,r.period): r for r in records}
        self.assertEqual(len(actual),4)
        net = actual["Net profit","2025-FY"]
        self.assertEqual((net.value,net.currency,net.unit,net.page,net.method),
                         ("-4900000000","SAR","millions",1,"PDF table"))
        self.assertIn("(4,900)",net.evidence)

    def test_reference_fixtures(self):
        root = Path(__file__).resolve().parents[1] / "docs" / "analytics"
        with (root / "fixture-reference.csv").open(encoding="utf-8", newline="") as stream:
            expected = list(csv.DictReader(stream))
        for locale in ("en","ar"):
            with self.subTest(locale=locale):
                records = extract_financial((root / f"fixture-{locale}.pdf").read_bytes(), META)
                result = evaluate(records, expected)
                self.assertEqual(result["covered_records"], 4)
                self.assertEqual(result["extracted_records"], 4)
                self.assertEqual(set(result["matches"].values()), {4})

    def test_arabic_reporting_and_restated_values(self):
        records = parse_table([
            ["المؤشر","٢٠٢٥ الحالي","٢٠٢٤ المقارنة معاد عرضه"],
            ["صافي الربح","(١٬٢٣٤٫٥)","٣٠٠"],
        ],"قائمة الدخل الموحدة السنوية · مليون ريال سعودي",META,2,"PDF table")
        self.assertEqual([(r.period,r.value,r.currency,r.column,r.restated) for r in records],
                         [("2025-FY","-1234500000.0","SAR","Current",False),
                          ("2024-FY","300000000","SAR","Comparative",True)])
        self.assertEqual(decimal_value("۱۲۳٫۴"),Decimal("123.4"))
        self.assertIsNone(decimal_value("12 34"))
        self.assertEqual(period_of("Q2 2025",""),"2025-Q2")
        self.assertEqual(period_of("2025","Interim six months ended"),"")

    def test_no_assumed_units_period_or_scope(self):
        records = parse_table([["Indicator","2025"],["Revenue","120"]],
                              "Income Statement",META,1,"PDF table")
        self.assertIsNone(records[0].value)
        self.assertEqual(records[0].period,"")
        self.assertEqual(records[0].scope,"")
        self.assertFalse(canonical(validate(records)))

    def test_sessions_do_not_share_storage(self):
        a,b = {},{}
        records = demo_records()
        save(a,records)
        self.assertEqual(len(read(a)),36)
        self.assertEqual(read(b),[])
        remove(a,"fixture-1")
        self.assertEqual(len(read(a)),18)


class ValidationTest(unittest.TestCase):
    def test_duplicates_conflicts_and_accounting(self):
        rows = demo_records()
        duplicate = replace(rows[0],id="copy")
        result = validate(rows+[duplicate])
        self.assertEqual(sum(r.status=="Duplicate evidence" for r in result),1)
        conflict = replace(duplicate,value="10")
        self.assertEqual(sum(r.status=="Conflicting" for r in validate(rows+[conflict])),2)
        self.assertEqual(sum(r.status=="Passed consistency checks" for r in result),12)
        self.assertFalse(any(r.status=="Verified against source" for r in result))
        current = self.group(result,"2025-FY")
        check = position_check(current)
        self.assertEqual(check[0],0)
        current["Total equity"] = replace(current["Total equity"],value="1")
        self.assertGreater(abs(position_check(current)[0]),position_check(current)[1])

    def group(self, rows, period):
        return {r.indicator:r for r in canonical(rows) if r.document_id=="fixture-1" and r.period==period}

    def test_ratios_and_compatibility(self):
        rows = validate(demo_records())
        current, previous = self.group(rows,"2025-FY"), self.group(rows,"2024-FY")
        values = {k:v for k,v,_,_ in calculations(current,previous)}
        self.assertEqual(values["Return on equity"],100*Decimal(4910)/Decimal(24000))
        self.assertEqual(values["Bank operating income growth"],100*Decimal(1240)/Decimal(11240))
        previous["Net profit"] = replace(previous["Net profit"],value="-1")
        previous["Total assets"] = replace(previous["Total assets"],currency="USD")
        names={k for k,_,_,_ in calculations(current,previous)}
        self.assertNotIn("Net profit growth",names)
        self.assertNotIn("Return on assets",names)


class DashboardTest(unittest.TestCase):
    def test_locale_filters_exports_and_peers(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=20).run()
        self.assertFalse(app.exception)
        app.selectbox(key="overview-company").set_value("Illustrative Bank B").run()
        app.radio(key="locale").set_value("ar").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="overview-company").value,"Illustrative Bank B")
        self.assertTrue(any("9,400" in block.value for block in app.markdown))
        self.assertTrue(any("مقارنة الشركات" in str(tab.label) for tab in app.tabs))
        self.assertTrue(app.get("download_button"))

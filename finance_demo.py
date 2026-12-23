"""Illustrative fixtures. No real issuer or real financial amounts."""
from finance import parse_table

COMPANIES = ("Illustrative Bank A", "Illustrative Bank B")
TITLES = ("Income statement", "Financial position", "Cash flow statement")
HEADINGS = {
    TITLES[0]: "Consolidated Income Statement",
    TITLES[1]: "Consolidated Statement of Financial Position",
    TITLES[2]: "Consolidated Statement of Cash Flows",
}
FIXTURE = {
    TITLES[0]: [
        ("Total operating income", "12,480", "11,240"),
        ("Net profit", "4,910", "4,340"),
        ("Earnings per share", "2.45", "2.17"),
    ],
    TITLES[1]: [
        ("Total assets", "160,500", "145,000"),
        ("Total liabilities", "135,000", "122,500"),
        ("Total equity", "25,500", "22,500"),
    ],
    TITLES[2]: [
        ("Net cash from operating activities", "6,100", "5,280"),
        ("Net cash used in investing activities", "(4,200)", "(3,220)"),
        ("Net cash from financing activities", "700", "540"),
    ],
}
FIXTURE_B = {
    TITLES[0]: [
        ("Total operating income", "9,400", "8,730"), ("Net profit", "3,440", "3,010"),
        ("Earnings per share", "2.11", "1.85"),
    ],
    TITLES[1]: [("Total assets", "99,600", "93,400"), ("Total liabilities", "84,500", "80,800"),
                ("Total equity", "15,100", "12,600")],
    TITLES[2]: [("Net cash from operating activities", "4,760", "3,280"),
                ("Net cash used in investing activities", "(2,500)", "(2,220)"),
                ("Net cash from financing activities", "340", "720")],
}
HEADER = ("Annual statement · SAR millions (EPS in SAR per share)", "2025 Current", "2024 Comparative")


def demo_records():
    records = []
    for idx, (company, fixture) in enumerate(zip(COMPANIES,(FIXTURE,FIXTURE_B)), 1):
        for page, (statement, rows) in enumerate(fixture.items(),1):
            records.extend(parse_table([HEADER,*rows],HEADINGS[statement],
                {"id":f"fixture-{idx}","name":f"Illustrative statements {idx}",
                 "company":company,"sector":"Banking"},page,"Illustrative table fixture"))
    return records

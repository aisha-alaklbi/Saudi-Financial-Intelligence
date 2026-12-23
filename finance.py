"""Conservative PDF statement extraction and deterministic financial calculations."""
from dataclasses import asdict, dataclass, replace
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
from itertools import groupby
import re

from indicators import normalize

# Anchored labels exclude notes, subtotals with different meanings, and prose.
LABELS = {
    "Revenue": r"revenues?|sales revenue|total revenue|الايرادات|اجمالي الايرادات",
    "Bank operating income": r"total operating income|total income from operations|اجمالي دخل العمليات|اجمالي الدخل من العمليات|اجمالي الدخل التشغيلي",
    "Net profit": r"net (?:profit|income|loss)(?: for the (?:year|period|quarter))?|صافي (?:الربح|الدخل|الخسارة)(?: (?:للسنة|للفترة|للربع))?",
    "Operating profit": r"operating (?:profit|loss)|profit from operations|الربح التشغيلي|ربح العمليات",
    "Total assets": r"total assets|اجمالي (?:الاصول|الموجودات)",
    "Total liabilities": r"total liabilities|اجمالي (?:الالتزامات|المطلوبات|الخصوم)",
    "Total equity": r"total (?:shareholders[’']? )?equity|اجمالي حقوق (?:الملكية|المساهمين)",
    "Operating cash flow": r"net cash (?:flows? )?(?:from|used in|generated from) operating activities|net cash (?:from|used in) operating activities|صافي (?:النقد|التدفقات النقدية) (?:من|المستخدمة في) الانشطة التشغيلية",
    "Investing cash flow": r"net cash (?:flows? )?(?:from|used in|generated from) investing activities|صافي (?:النقد|التدفقات النقدية) (?:من|المستخدمة في) الانشطة الاستثمارية",
    "Financing cash flow": r"net cash (?:flows? )?(?:from|used in|generated from) financing activities|صافي (?:النقد|التدفقات النقدية) (?:من|المستخدمة في) الانشطة التمويلية",
    "Earnings per share": r"basic earnings per share|earnings per share|ربحية السهم(?: الاساسية)?|ربح السهم",
}
POSITION = {"Total assets", "Total liabilities", "Total equity"}
CASH = {"Operating cash flow", "Investing cash flow", "Financing cash flow"}
CODES = {
    "SAR": r"\bsar\b|saudi riyals?|ريال سعودي|ريالات سعودية",
    "USD": r"\busd\b|u\.?s\.? dollars?|دولار امريكي",
    "EUR": r"\beur\b|\beuros?\b|يورو",
    "AED": r"\baed\b|uae dirhams?|درهم اماراتي",
    "GBP": r"\bgbp\b|pounds sterling|جنيه استرليني",
    "KWD": r"\bkwd\b|kuwaiti dinars?|دينار كويتي",
}
SCALES = {
    "units": (1, r"\b(?:in|amounts in) (?:sar|usd|eur|aed|gbp|kwd)\b|currency units|وحدات نقدية"),
    "thousands": (1000, r"\bthousands?\b|['’]000s?\b|\b000s\b|بالالاف|الف|الاف"),
    "millions": (1000000, r"\bmillions?\b|بالملايين|مليون|ملايين"),
    "billions": (1000000000, r"\bbillions?\b|بالمليارات|مليار|مليارات"),
}
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬−", "01234567890123456789.,-")


@dataclass(frozen=True)
class Record:
    id: str
    document_id: str
    document: str
    company: str
    sector: str
    url: str
    indicator: str
    label: str
    original: str
    value: str | None
    currency: str
    unit: str
    period: str
    statement: str
    scope: str
    column: str
    restated: bool
    page: int
    evidence: str
    method: str
    status: str
    reviewed: bool = False
    correction: str = ""
    original_unit: str = ""


def decimal_value(text):
    raw = re.sub(r"[\u200e\u200f\u061c]", "", text.translate(DIGITS)).strip()
    split_parentheses = re.fullmatch(r"\(\s*\)\s+([\d,.]+)", raw)
    if split_parentheses:
        raw = f"({split_parentheses[1]})"
    if raw.startswith("(") and raw.endswith(")"):
        raw = "-" + raw[1:-1].strip()
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", raw):
        return None
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


def unique_match(text, patterns):
    found = [key for key, pattern in patterns.items() if re.search(pattern, text)]
    return found[0] if len(found) == 1 else ""


def period_of(header, context):
    text = normalize(header).translate(DIGITS)
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", text))
    if len(years) != 1:
        return ""
    year = next(iter(years))
    quarter = re.search(r"\bq([1-4])\b|\b([1-4])q\b|الربع\s*([1-4])", text)
    if quarter:
        return f"{year}-Q{next(g for g in quarter.groups() if g)}"
    for word, n in (("الاول",1),("الثاني",2),("الثالث",3),("الرابع",4)):
        if f"الربع {word}" in text:
            return f"{year}-Q{n}"
    quarter_context = re.search(r"\bq([1-4])\b|\b([1-4])q\b|الربع\s*([1-4])", context)
    if quarter_context:
        return f"{year}-Q{next(g for g in quarter_context.groups() if g)}"
    for word, n in (("الاول",1),("الثاني",2),("الثالث",3),("الرابع",4)):
        if f"الربع {word}" in context:
            return f"{year}-Q{n}"
    if re.search(r"\b(?:interim|quarter|months?)\b|اشهر|شهور|مرحلية|الربع", text + " " + context):
        return ""
    if re.search(r"\bannual\b|\bfy\b|year ended|السنة المنتهية|السنوية|للسنة المالية", text + " " + context):
        return f"{year}-FY"
    return ""


def statement_of(text):
    return unique_match(text, {
        "Income statement": r"income statements?|statements? of (?:profit|income)|قائمة الدخل|قائمة الربح",
        "Financial position": r"balance sheets?|statements? of financial position|قائمة المركز المالي",
        "Cash flow statement": r"statements? of cash flows?|قائمة التدفقات النقدية",
    })


def logical_arabic(text):
    """Read visual-order Arabic runs from pdfplumber while keeping digit order."""
    return re.sub(r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]+(?: +[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]+)*",
                  lambda match: match[0][::-1], text)


def parse_table(cells, page_text, meta, page, method):
    clean = [[" ".join(str(cell or "").split()) for cell in row] for row in cells]
    labels = {i: slot for i, row in enumerate(clean)
              if (slot := next(((j, name) for j, cell in enumerate(row) for name, pattern in LABELS.items()
                                if re.fullmatch(pattern, normalize(cell)) or re.fullmatch(pattern, normalize(logical_arabic(cell)))), None)) is not None}
    if not labels:
        return []
    first = min(labels)
    heading = "\n".join(cell for row in clean[:first] for cell in row if cell)
    # Metadata from the same page only. Conflicting declarations stay blank.
    # Table headings take precedence over page headings when present.
    context = "\n".join(page_text.splitlines()[:18])
    head = normalize(heading)
    ctx = normalize(context)
    currency = unique_match(head + "\n" + ctx, CODES)
    scale_patterns = {key: pattern for key, (_, pattern) in SCALES.items()}
    def find_unit(text):
        scaled = {key: pattern for key, pattern in scale_patterns.items() if key != "units"}
        if any(re.search(pattern, text) for pattern in scaled.values()):
            return True, unique_match(text, scaled)
        return bool(re.search(scale_patterns["units"], text)), unique_match(text, {"units": scale_patterns["units"]})
    unit_found, unit = find_unit(head)
    if not unit_found:
        _, unit = find_unit(ctx)
    scope = unique_match(head + "\n" + ctx, {
        "Consolidated": r"\bconsolidated\b|(?<!غير )الموحدة",
        "Standalone": r"\b(?:standalone|separate|unconsolidated)\b|المنفصلة|غير الموحدة",
    })
    statement = statement_of(head + "\n" + ctx)
    records = []
    for i, (label_index, indicator) in labels.items():
        row = clean[i]
        amounts = [(j, value) for j, value in enumerate(row)
                   if j != label_index and (decimal_value(value) is not None or value in {"—","–","-"})]
        # An explicit notes header excludes the note reference.
        amounts = [(j, value) for j, value in amounts if not any(
            j < len(r) and re.fullmatch(r"notes?|ايضاح(?:ات)?", normalize(r[j])) for r in clean[:first])]
        headers = {j: " ".join(r[j] for r in clean[:first] if j < len(r) and r[j]) for j, _ in amounts}
        periods = {j: period_of(h, ctx + "\n" + normalize(" ".join(row[0] for row in clean[:first] if row and row[0]))) for j, h in headers.items()}
        for j, original in amounts:
            header = normalize(headers[j]) + " " + normalize(logical_arabic(headers[j]))
            column = unique_match(header, {"Current":r"\bcurrent\b|الحالي", "Comparative":r"\bcomparative\b|المقارنة"})
            period = periods[j]
            if column and period and len(amounts) > 1 and all(periods.values()):
                expected = "Current" if period == max(periods.values()) else "Comparative"
                if column != expected or len(set(periods.values())) != len(amounts):
                    period = ""
            if not column and len(amounts) > 1 and all(periods.values()) and len(set(periods.values())) == len(amounts):
                column = "Current" if period == max(periods.values()) else "Comparative"
            value = decimal_value(original)
            eps_unit = indicator == "Earnings per share" and currency and bool(re.search(
                r"(?:sar|usd|eur|aed|gbp|kwd) per share|ريال سعودي لكل سهم", head + " " + ctx))
            selected_unit = "per share" if eps_unit else unit if indicator != "Earnings per share" else ""
            scaled = value * SCALES.get(selected_unit, (1, ""))[0] if value is not None and selected_unit else None
            evidence = f"{context}\n\n{heading}\n{' | '.join(row)}"
            records.append(Record(
                id=sha256(f"{meta['id']}:{page}:{evidence}:{j}".encode()).hexdigest()[:24],
                document_id=meta["id"], document=meta["name"], company=meta["company"],
                sector=meta.get("sector","Unspecified"), url=meta.get("url",""), indicator=indicator,
                label=row[label_index], original=original, value=str(scaled) if scaled is not None else None,
                currency=currency, unit=selected_unit, period=period, statement=statement, scope=scope,
                column=column, restated=bool(re.search(r"restated|معاد عرض", header)),
                page=page, evidence=evidence, method=method,
                status="Requires review" if value is not None else "Unavailable",
                original_unit=next((match.group() for text in (heading, context) for match in
                                    [re.search(scale_patterns.get(selected_unit, r"(?!)"), text, re.I)] if match),
                                   row[label_index] if eps_unit else ""),
            ))
    return records


def extract_financial(data, meta):
    """Extract ruled tables first; use strict, aligned text only as a fallback."""
    import pymupdf
    import pdfplumber

    records = []
    with pymupdf.open(stream=data, filetype="pdf") as document, pdfplumber.open(BytesIO(data)) as tables:
        for index, page in enumerate(document):
            context = page.get_text()
            if not statement_of(normalize(context[:1500])):
                continue
            structured = []
            table_page = tables.pages[index]
            try:
                for table in table_page.extract_tables():
                    structured.extend(parse_table(table, context, meta, index + 1, "PDF table"))
            finally:
                table_page.close()
            if not structured:
                # PyMuPDF retains layout spacing; only accept tables with explicit aligned headers.
                blocks = [re.split(r"\s{2,}", line.strip()) for line in page.get_text(sort=True).splitlines() if line.strip()]
                structured = parse_table(blocks, context, meta, index + 1, "Aligned PDF text")
            records.extend(structured)
    return list({r.id:r for r in records}.values())


def key(record):
    return (record.company, record.sector, record.currency, record.scope, record.period)


def complete(r):
    expected = "Financial position" if r.indicator in POSITION else "Cash flow statement" if r.indicator in CASH else "Income statement"
    return bool(r.value is not None and r.currency and r.unit and r.period and
                r.statement == expected and r.scope and r.column and
                ((r.unit == "per share") == (r.indicator == "Earnings per share")))


def validate(records):
    """Keep every evidence row, distinguish duplicate values and conflicts."""
    output = []
    groups = sorted(records, key=lambda r: (*key(r), r.indicator))
    for _, group in groupby(groups, key=lambda r: (*key(r), r.indicator)):
        alternatives = list(group)
        values = {Decimal(r.value) for r in alternatives if complete(r)}
        preferred = min((r for r in alternatives if complete(r)),
                        key=lambda r:(not r.reviewed,r.column!="Current",r.id), default=None)
        for r in alternatives:
            status = ("Unavailable" if r.status == "Unavailable" and r.value is None else
                      "Requires review" if not complete(r) else "Conflicting" if len(values) > 1 else
                      "Duplicate evidence" if preferred is not None and preferred.id != r.id else
                      "Verified against source" if r.reviewed else "Requires review")
            output.append(replace(r, status=status))
    candidates = canonical(output)
    passed = set()
    for _, records_in_period in groupby(sorted(candidates, key=key), key=key):
        check = position_check({r.indicator:r for r in records_in_period})
        if check and abs(check[0]) <= check[1]:
            passed.update(r.id for r in check[2])
    return [replace(r, status="Passed consistency checks") if r.id in passed and not r.reviewed else r for r in output]


def position_check(records):
    inputs = [records.get(name) for name in ("Total assets","Total liabilities","Total equity")]
    if any(r is None or not complete(r) for r in inputs):
        return None
    if len({key(r) for r in inputs}) != 1 or len({r.unit for r in inputs}) != 1:
        return None
    a,l,e = (Decimal(r.value) for r in inputs)
    # Half a displayed increment for each independently rounded reported amount.
    tolerance = sum(Decimal(10) ** min(Decimal(r.value).as_tuple().exponent, 0) *
                    SCALES[r.unit][0] for r in inputs) / 2
    return a-l-e, tolerance, inputs


def canonical(records):
    eligible = (r for r in records if complete(r) and r.status not in {"Conflicting","Duplicate evidence"})
    ordered = sorted(eligible, key=lambda r: (*key(r),r.indicator,not r.reviewed,r.column != "Current",r.id))
    return [next(group) for _, group in groupby(ordered, key=lambda r: (*key(r),r.indicator))]


def prior_period(period):
    year, basis = period.split("-", 1)
    return f"{int(year)-1}-{basis}"


def calculations(current, previous):
    """Return named ratios, transparent inputs and exact Decimal results."""
    if not current:
        return []
    anchor = next(iter(current.values()))
    current = {name:r for name,r in current.items() if complete(r) and key(r) == key(anchor)
               and r.status != "Conflicting"}
    previous = {name:r for name,r in previous.items() if complete(r) and
                key(r) == (*key(anchor)[:-1],prior_period(anchor.period)) and r.status != "Conflicting"}
    rows = []
    def ratio(name, inputs, formula, numerator, denominator, positive=True):
        if any(r is None for r in inputs):
            return
        values = [Decimal(r.value) for r in inputs]
        denominator = denominator(values)
        if denominator == 0 or (positive and denominator < 0):
            return
        rows.append((name, 100 * numerator(values) / denominator, formula, inputs))
    for label in ("Revenue","Bank operating income","Net profit"):
        ratio(f"{label} growth", [current.get(label), previous.get(label)],
              "100 × (A − B) ÷ B", lambda v:v[0]-v[1], lambda v:v[1])
    income = "Bank operating income" if anchor.sector == "Banking" else "Revenue"
    ratio("Net profit margin",[current.get("Net profit"),current.get(income)],
          "100 × A ÷ B",lambda v:v[0],lambda v:v[1])
    ratio("Liabilities-to-assets",[current.get("Total liabilities"), current.get("Total assets")],
          "100 × A ÷ B", lambda v:v[0],lambda v:v[1])
    if anchor.period.endswith("-FY"):
        for name, balance in (("Return on assets","Total assets"),("Return on equity","Total equity")):
            ratio(name,[current.get("Net profit"),previous.get(balance),current.get(balance)],
                  "100 × A ÷ ((B + C) ÷ 2)", lambda v:v[0],lambda v:(v[1]+v[2])/2 if v[1]>0 and v[2]>0 else Decimal(0))
    return rows


def record_dict(record):
    return asdict(record)

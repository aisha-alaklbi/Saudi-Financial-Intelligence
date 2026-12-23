"""Source-constrained lookup for direct questions about recorded amounts."""
from finance import DIGITS, LABELS, canonical, validate
from indicators import INDICATORS, normalize
import re

ALIASES = {
    "Illustrative Bank A": ("المصرف الافتراضي ا","للمصرف الافتراضي ا"),
    "Illustrative Bank B": ("المصرف الافتراضي ب","للمصرف الافتراضي ب"),
}
GRAMMAR = set("""what was were is are the of for in how much did report reported amount value total
    company bank annual fiscal year fy sar usd and please show tell me
    ما كم بلغ بلغت هو هي قيمة في عام سنة لسنة لعام السنة المالية عن لدى للمصرف لشركة لبنك شركة مصرف بنك
    صافي الربح الدخل اجمالي الايرادات الاصول حقوق الملكية المطلوبات الالتزامات دخل العمليات
    المصرفية التدفق النقدي التشغيلي التدفقات النقدية الانشطة ريال سعودي
    revenue revenues net income profit loss equity assets liabilities operating cash flow
    interest earnings per share eps
""".split())


def recorded_amounts(question, records, companies=(), documents=()):
    """Return None for narrative questions and [] for unsupported numerical requests."""
    query = normalize(question).translate(DIGITS)
    if not re.search(r"\b(?:how much|what (?:was|were|is|are)|amount|value)\b|كم|ما (?:قيمة|اجمالي|صافي|الايرادات)", query):
        return None
    narrative = r"\b(?:risks?|why|drivers?|performance|growth|change|margin|ratio|impact)\b|مخاطر|النمو|هامش|نسبة|لماذا|تغير"
    company_match = set()
    stripped = query
    for company in {r.company for r in records}:
        for name in (normalize(company), *ALIASES.get(company, ())):
            if re.search(rf"(?<!\w)(?:ل)?{re.escape(name)}(?!\w)", stripped):
                company_match.add(company)
                stripped = re.sub(rf"(?<!\w)(?:ل)?{re.escape(name)}(?!\w)", " ", stripped)
    patterns = {
        "Bank operating income": r"\b(?:bank )?operating income\b|(?:اجمالي )?دخل العمليات(?: المصرفية)?",
        "Total equity": r"\b(?:total )?equity\b|(?:اجمالي )?حقوق الملكية",
        "Operating cash flow": r"\boperating cash flow\b|التدفق النقدي التشغيلي",
        "Investing cash flow": r"\binvesting cash flow\b|التدفق النقدي الاستثماري",
        "Financing cash flow": r"\bfinancing cash flow\b|التدفق النقدي التمويلي",
        "Total liabilities": INDICATORS["Liabilities"].pattern,
    }
    for indicator in LABELS.keys() & INDICATORS.keys():
        patterns.setdefault(indicator, INDICATORS[indicator].pattern)
    if "Bank operating income" in patterns and re.search(patterns["Bank operating income"], stripped):
        patterns.pop("Operating profit", None)
    requested = [name for name, pattern in patterns.items() if re.search(pattern,stripped)]
    if not requested or re.search(narrative, stripped):
        return None
    years = set(re.findall(r"\b(?:19|20)\d{2}\b",stripped))
    if len(requested) != 1 or len(years) > 1:
        return []
    for pattern in patterns.values():
        stripped = re.sub(pattern," ",stripped)
    quarter = re.search(r"\bq([1-4])\b|الربع\s*([1-4])",stripped)
    if quarter:
        stripped = stripped.replace(quarter[0]," ")
    leftovers = set(re.findall(r"[^\W\d_]+",stripped)) - GRAMMAR
    if leftovers:
        return []
    # Validate across the workspace before restricting source documents.
    candidates = canonical(validate(records))
    candidates = [r for r in candidates if r.indicator == requested[0] and
                  (not company_match or r.company in company_match) and
                  (not companies or r.company in companies) and
                  (not documents or r.document in documents) and
                  (not years or r.period[:4] in years)]
    if quarter:
        candidates = [r for r in candidates if r.period.endswith("-Q" + (quarter[1] or quarter[2]))]
    return candidates if len(candidates) == 1 else []


def restrict_passages(rows, question):
    """Avoid citing another reporting year when the question names a year."""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b",question.translate(DIGITS)))
    if not years:
        return rows
    return [row for row in rows if years <= set(re.findall(r"\b(?:19|20)\d{2}\b",
            row.get("period","").translate(DIGITS)))]

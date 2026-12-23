"""Bilingual financial terminology shared by indicator search and retrieval."""
import re
import unicodedata

ARABIC = re.compile(r"[\u0620-\u064a\u066e-\u06d3]")
MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
ALEF = str.maketrans("أإآٱى", "ااااي")

PATTERNS = {
    "Revenue": r"\brevenues?\b|(?:الايرادات|ايرادات|الايراد|المبيعات)",
    "Net profit": r"\bnet (?:profit|income|loss)\b|صافي (?:الربح|الارباح|الدخل|الخساره|الخسارة)",
    "Operating profit": r"\boperating (?:profit|income|loss)\b|(?:الربح التشغيلي|ارباح التشغيل|ربح التشغيل|الدخل التشغيلي)",
    "Total assets": r"\btotal assets\b|اجمالي (?:الاصول|الموجودات)",
    "Liabilities": r"\bliabilities\b|الالتزامات|المطلوبات|الخصوم",
    "Earnings per share": r"\b(?:earnings per share|eps)\b|ربحية السهم|ربح السهم|نصيب السهم",
    "Cash flow": r"\bcash flows?\b|التدفقات النقدية|التدفق النقدي",
    "Financial risks": r"\brisks?\b|المخاطر|مخاطر",
}
INDICATORS = {topic: re.compile(pattern) for topic, pattern in PATTERNS.items()}


def normalize(text):
    """Normalize matching input without modifying the displayed source."""
    return MARKS.sub("", unicodedata.normalize("NFKC", text)).translate(ALEF).casefold()


def has_arabic(text):
    return bool(ARABIC.search(normalize(text)))


def topics(text):
    normalized = normalize(text)
    return {topic for topic, pattern in INDICATORS.items() if pattern.search(normalized)}

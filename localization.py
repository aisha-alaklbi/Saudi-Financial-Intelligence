"""Shared locale selection, display strings and formatters."""
import json
from functools import partial
from pathlib import Path

LOCALES = {
    code: json.loads((Path(__file__).parent / "locales" / f"{code}.json").read_text(encoding="utf-8"))
    for code in ("en", "ar")
}


def browser_locale(header):
    candidates = []
    for preference in header.split(","):
        language, _, quality = preference.strip().partition(";")
        try:
            score = float(quality.strip()[2:]) if quality.strip().startswith("q=") else 1.0
        except ValueError:
            continue
        code = language.lower().split("-")[0]
        if code in LOCALES and 0 < score <= 1:
            candidates.append((score, code))
    return max(candidates, key=lambda item: item[0], default=(0, "en"))[1]


def translate(locale, message, **values):
    label = LOCALES[locale].get(message, message)
    return label.format(**values) if values else label


def translator(locale):
    return partial(translate, locale)


def csv_bytes(frame, headers):
    """Use a UTF-8 BOM so spreadsheet applications recognize Arabic text."""
    return frame.rename(columns=headers).to_csv(index=False).encode("utf-8-sig")

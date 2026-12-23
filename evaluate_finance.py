"""Compare document extraction with independently transcribed reference rows."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path

from finance import extract_financial


def evaluate(records, references):
    fields = ("value","currency","unit","period","page")
    matched = {field:0 for field in fields}
    missing = ambiguous = 0
    for ref in references:
        # Row and column are stable identifiers independent of scored metadata.
        candidates = [r for r in records if r.indicator == ref["indicator"] and r.column == ref["column"]]
        if not candidates:
            missing += 1
            continue
        if len(candidates) != 1:
            ambiguous += 1
            continue
        record = candidates[0]
        for field in fields:
            actual = getattr(record,field)
            expected = ref[field]
            if field == "value":
                agrees = actual is not None and Decimal(actual) == Decimal(expected)
            else:
                agrees = str(actual) == expected
            matched[field] += int(agrees)
    return {"reference_records":len(references),"extracted_records":len(records),
            "covered_records":len(references)-missing-ambiguous,
            "missing_records":missing,"ambiguous_records":ambiguous,"matches":matched}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("reference",type=Path,help="CSV columns: indicator,column,value,currency,unit,period,page")
    args = parser.parse_args()
    report = extract_financial(args.pdf.read_bytes(),{"id":"evaluation","name":args.pdf.name,"company":"Evaluation"})
    with args.reference.open(encoding="utf-8-sig",newline="") as stream:
        refs = list(csv.DictReader(stream))
    print(json.dumps(evaluate(report,refs),indent=2))


if __name__ == "__main__":
    main()

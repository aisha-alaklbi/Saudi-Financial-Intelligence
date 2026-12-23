# Financial analytics

## Workflow

In Document Center, upload a text-based PDF, enter issuer metadata, and select Uploaded disclosures. Overview and Financial Indicators use the same extraction and calculation engine. Filter by issuer, fiscal year, period, document, statement, currency and scope. The Data and evidence tab shows the candidate record and its PDF page. Source verification requires checking the PDF and explicitly marking the record reviewed. Corrections require an explanation and retain the raw value and original evidence.

The synthetic dataset shows two fictional banks across two annual periods. It is generated from labeled table fixtures and runs without model downloads. The two small PDFs in this folder are also synthetic and separate from the populated dashboard fixture.

## Extraction and storage

PyMuPDF reads the title and page context, and its aligned text is a fallback when the page yields no ruled table. pdfplumber associates numeric cells with their bilingual row labels and column headers. The parser normalizes Arabic and Persian digits, negative parentheses and explicit scale declarations. Operating income for banks has its own indicator. Record-level comparative and restated tags come from table columns. Document-level reporting metadata is for display and does not fill an uncertain record period.

SQLite uses one in-memory connection per operation. Its serialized database lives in Streamlit session state, so it is isolated between sessions and is lost when a session is reset or the host restarts. The financial_records table stores id (primary key), document_id (indexed), indicator, period and a JSON payload. The payload contains company, sector, currency, measurement scale, normalized Decimal string, original label and amount, statement, consolidation scope, column role, restatement flag, PDF filename, page, extracted table text, method, source URL, verification flag and correction note.

## Validation

Required metadata includes currency, unit, period, scope, statement and current or comparative role. Same-company duplicates with the same sector, period, currency, scope and indicator retain their evidence and count once in analytics. Different normalized values within that key are conflicting and excluded from calculations, including divergent restatements. Balance-sheet consistency checks require matching units and test assets minus liabilities and equity against half a displayed increment per input. Source verification remains separate, and the Financial position tab reports any available reconciliation residual.

Values requiring review can appear when their required metadata is present. The dashboard flags them and excludes missing and conflicting inputs. It does not translate or silently alter source amounts. Layout extraction can recover visual-order Arabic labels while retaining the PDF text as extracted evidence. There is no OCR, automatic FX conversion, date conversion, or automatic merge across reporting bases. Currency and scope ambiguities require review. Fiscal-year labels and quarter labels are supported when explicitly stated. Unlabeled interim and year-to-date columns are held for review. Verify fiscal-year ends manually when comparing issuers. The implementation does not yet disambiguate every table with multiple overlapping period groups.

## Formulas

| Metric | Calculation |
|---|---|
| Revenue, bank operating income or net profit growth | 100 × (current − prior) / prior, only with a strictly positive prior value |
| Net profit margin | 100 × net profit / revenue, using total operating income instead for designated banks |
| Return on assets or equity | 100 × annual net profit / mean of prior and current annual balances, with both balances positive |
| Liabilities to assets | 100 × total liabilities / total assets, with positive total assets |
| Cash-flow trends | Recorded operating, investing and financing flows by compatible reporting period |

Comparatives require the same company, sector, currency, scope and period basis. The denominator for an annual return is the average of the prior annual closing balance and the current closing balance. No annualization is assumed for interim periods. Calculations use Decimal arithmetic and the UI rounds only for display. Growth deltas use neutral styling.

## Evaluation

Run `python evaluate_finance.py docs/analytics/fixture-en.pdf docs/analytics/fixture-reference.csv` and repeat with `fixture-ar.pdf`. The reference CSV records expected values independently of parser output. Each fixture had four reference values. The two runs matched all eight values, currencies, units, periods and source page numbers. All eight reference positions had exactly one extracted match. This is a synthetic fixture result. Unit tests cover formula outputs, balance tolerance, missing values, duplicate/conflicting records, SQLite isolation, and dashboard locale and filter behavior. Executive summaries print the same structured records and source references that power the KPIs. They contain no model-generated numerical statements.

### Manual issuer evaluation

1. Obtain official FY2024 and FY2025 annual statements for Al Rajhi Bank, Saudi National Bank, and Bank Albilad from their investor relations sites or Saudi Exchange. If the issuer presents FY2024 as a comparative, check and note restatements.
2. Enter the official URL and set the sector to Banking. Check the consolidation scope, year-end dates, currency, and stated units before sharing comparisons.
3. Transcribe a reference CSV per statement or PDF. Include the columns in the bundled sample. When repeated label/column combinations occur, evaluate individual statements separately and record ambiguous extraction.
4. Run the evaluator, compare each source page and each reported amount, then verify ratio inputs, coverage, bank operating income classification and summary citations.

Access to the issuer sites was blocked by the cloud proxy. No issuer reports were bundled or evaluated. The official report downloads for the three named banks remain to be supplied.

## Deployment

Run `streamlit run app.py` from the repository. The app requires Python 3.11 with SQLite serialize/deserialize support. For production, open the existing Streamlit application after the deployment completes, check that the financial dashboard loads in both languages, upload either synthetic fixture, choose Uploaded disclosures, and compare its four values with the fixture reference CSV. Confirm the extraction method and original page in Data and evidence and that both languages export valid CSV files. Review Streamlit logs if startup or extraction fails.

The populated dashboards were reviewed at desktop, tablet and mobile Chromium viewport sizes in Arabic and English. Browser checks exercised Arabic PDF upload, source inspection, correction persistence after a locale switch, company comparison and localized CSV downloads. The local Streamlit process used approximately 255 MiB of resident memory during the screenshot run with no AI model weights loaded. Native iPad Safari and production resource consumption were not measured.

# Official financial data

No official statements could be downloaded in this workspace. No financial rows have been published here and the application continues to default to the fictional demo.

## Required files

Obtain the standalone **audited consolidated financial statements for the year ended 31 December 2024** and **for the year ended 31 December 2025** for each issuer. Supply the English and Arabic PDFs where published. The filenames below are requested upload labels, not claimed publisher filenames.

| Issuer | Requested English filenames | Requested Arabic filenames | Official discovery site |
|---|---|---|---|
| Al Rajhi Bank | `al-rajhi-fy2024-en.pdf`, `al-rajhi-fy2025-en.pdf` | `al-rajhi-fy2024-ar.pdf`, `al-rajhi-fy2025-ar.pdf` | [Bank site](https://www.alrajhibank.com.sa/) |
| Saudi National Bank | `snb-fy2024-en.pdf`, `snb-fy2025-en.pdf` | `snb-fy2024-ar.pdf`, `snb-fy2025-ar.pdf` | [Investor relations](https://www.alahli.com/en/pages/about-us/investor-relations) |
| Bank Albilad | `albilad-fy2024-en.pdf`, `albilad-fy2025-en.pdf` | `albilad-fy2024-ar.pdf`, `albilad-fy2025-ar.pdf` | [Bank site](https://www.bankalbilad.com/) |

Also checked [Saudi Exchange](https://www.saudiexchange.sa/) and its `/Resources/fsPdf/` route. The cloud proxy returned HTTP 403, including after an escalated read-only attempt. Exact publisher PDF URLs, filenames, publication dates and available languages could not be verified. Keep the direct official URL and publication date with each supplied PDF.

## Publication contract

The application loads `official-financial-data.json` only if it passes the release checks in `official_library.py`. The version-1 object has `documents` and `records` arrays. Documents have `id`, `company`, `year`, `language`, `filename`, `url` and ISO `publication_date`. Rows use the existing `finance.Record` fields. Never mark a row reviewed until an independent check of the official page. Preserve reviewed references and extraction misses separately so evaluation coverage is measurable.

Run the [financial evaluator](../docs/analytics/README.md) and report results against at least 30 independently transcribed references. Compare current and comparative columns, preserve restatement flags and check calculations against independent arithmetic. Resolve or disclose conflicts before release. The loader requires a reviewed current-year record for every issuer-year and at least 30 distinct verified bank/period/indicator keys. It neither validates the contents of remote PDFs nor replaces a human source review. PDFs are not needed or loaded at runtime.

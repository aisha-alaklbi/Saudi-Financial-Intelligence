# Final QA review

Baseline: `56ea67e`. The pre-QA release is backed up on `backup-pre-final-qa`. The production application keeps its existing Streamlit URL.

## Findings and fixes

| Finding | Cause and fix |
| --- | --- |
| Demo Document Center showed a PDF uploader in a fresh Arabic tablet session | The upload form was rendered for every dataset. It now renders only for Uploaded disclosures. Analyze Demo Data is available from Overview and Document Center. It selects the demo and opens the populated overview. |
| Demo research and sentiment caches were cleared after managing uploaded files | The shared invalidation routine cleared both datasets. Changes to uploaded files now invalidate only that dataset's derived state. |
| Direct amount questions could surface loose excerpts even when the number, issuer or period was unavailable | A source-constrained lookup uses structured records and abstains if no unique record matches. Explicit passage years must match the selected report period. Narrative retrieval still uses source excerpts, and a failed encoder download triggers a short retry cooldown. |
| Reporting-period dropdown interaction and export were inconsistent in browser runs | Short period lists now use visible radio controls. The download is tied to the active filter selection and no longer reruns the app when clicked. |
| Arabic tablet headings took up excess vertical space | Reduced heading sizes and weight, gave Arabic glyphs additional line height, and tightened the top and hero spacing. The language controls stay in the main content when navigation is collapsed. |

## Verification matrix

| Area | Status | Evidence |
| --- | --- | --- |
| Existing and new automated checks | Passed | 22 unit and Streamlit AppTest suites cover demo visibility, locale and dataset state, numerical citations, unsupported years, PDF page-limit validation, extraction, validation, formulas, storage, and CSV encoding. |
| Synthetic extraction and source citations | Passed | Two generated PDFs with four references each. All eight matched the exact value, currency, unit, reporting period, and page. Eight of eight reference positions had exactly one match. These results apply only to the fixtures. |
| Financial calculations | Passed on fixtures | Six demo formula outputs matched independent expected calculations. Other checks cover growth, net margin, ROA, ROE, leverage, accounting tolerance, negative denominators, currency mismatch and missing inputs. Dashboard values, charts and executive statements consume the structured records. |
| End-to-end demo and upload | Passed in local Chromium | Fresh English desktop and Arabic tablet sessions exercised demo, period filters, peer comparison, source details, CSV, research, two uploads, duplicate detection and language and dataset switches. A separate browser run verified correction persistence. |
| Browser layout | Passed in local Chromium | Desktop 1440 × 1000, tablet 820 × 1180 and mobile 390 × 844 in both languages. Sentiment screenshots show the pre-analysis state. |
| Live inference and actual issuer evaluation | Blocked | Model and issuer endpoints are inaccessible through the cloud network. The research run uses explicit offline mode and verifies recorded amounts and keyword fallback. |
| Playwright WebKit | Blocked | Browser downloads returned `HTTP 403 Domain forbidden` from Playwright's CDN and Microsoft mirror. |
| Native iPad Safari | Not tested | The tablet runs use a Chromium viewport. |
| Production rollout | Blocked | GitHub can be updated, but cloud requests to the production URL are denied by the HTTP proxy. |

### Real reports still needed

Supply the consolidated financial statements for the years ended **31 December 2024** and **31 December 2025** for **Al Rajhi Bank**, **Saudi National Bank**, and **Bank Albilad**. The required sections are the consolidated statement of financial position, income statement and cash flow statement, with the headings, scale declaration and page numbers intact. Official websites were contacted, but their report files and direct download URLs could not be verified in this environment. No issuer records were scored.

### Screenshots

- [Baseline Arabic tablet Document Center](../screenshots/final-qa/before-ar-tablet-document-center.png)
- [Updated Arabic tablet Document Center](../screenshots/final-qa/ar-tablet-document-center.png)
- [All interface captures](../screenshots/final-qa)

### Recheck production

1. Open the existing Streamlit URL in a private window on iPad Safari. In both languages, select the demo in Document Center and use Analyze Demo Data. Confirm the dashboard has fictional totals and no upload field appears in demo mode.
2. In Uploaded disclosures, upload the bundled Arabic or English QA fixture. Choose Financial Indicators and confirm current revenue of **12,400 SAR millions**, comparative revenue of **11,200 SAR millions**, and a page 1 citation. Change the period, export the CSV, and confirm the current rows match the selected period.
3. Switch languages and datasets twice. Confirm the uploaded PDF is still present and its results are isolated from the demo.

For rollback, revert the QA merge commit on `main` and allow the existing Streamlit app to redeploy. The backup branch remains available as a reference for the exact pre-QA source.

## Repeat the local checks

Run `python -m unittest discover -s tests -v`. For the offline browser run, start with `HF_HUB_OFFLINE=1 streamlit run app.py`. Install Playwright in the development environment and run `python tests/browser_qa.py` with Chromium available at `/usr/bin/chromium`. Set `QA_URL` if the server uses another port. Use `QA_CAPTURE=1 QA_LANG=ar QA_SIZE=tablet` to repeat the Arabic tablet captures.

Local timing samples included a 7.50 s first English render and 3.58–3.97 s in fresh browser sessions with the server already warm. Demo activation took about 0.95–2.23 s and processing two PDFs via the upload form took roughly 1.03–1.21 s. CSV download took 0.07–0.08 s. Process RSS was about 645 MiB after the offline retrieval run loaded ML libraries without loading model weights. These are environment-specific observations, not production benchmarks.

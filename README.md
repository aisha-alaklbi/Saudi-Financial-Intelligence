# Saudi Financial Intelligence

A research workspace for exploring Saudi corporate disclosures, comparing the tone of financial language, and tracing evidence back to PDF pages.

[Production application](https://saudi-financial-intelligence.streamlit.app)

![Overview dashboard](docs/screenshots/desktop-overview.png)

Desktop, tablet, and mobile captures for each workspace are in [the screenshots directory](docs/screenshots).

## Workspaces

- **Overview** shows the active dataset, its documents, and sentiment coverage.
- **Document Center** imports multiple text-based PDFs, detects duplicate content, and records issuer, period, publication date, and source URL.
- **Sentiment Analysis** scores English with FinBERT and Arabic or mixed passages with a multilingual general sentiment model. Filter results and export CSV.
- **Financial Indicators** groups source passages by financial topic.
- **AI Research Assistant** ranks evidence, maintains session history, and cites the original page. Optional FLAN-T5 selects excerpts, which must match the cited passage verbatim.
- **About** explains the architecture and limitations.

## Run locally

Python 3.11 is recommended.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

On Streamlit Community Cloud, use the existing app with `app.py` as the entry point. Models are loaded lazily and require Hugging Face connectivity. The first inference can take longer than later calls.

## Try it

The synthetic dataset is selected on first launch. Under **Financial Indicators**, select Revenue to view original fictional excerpts. In the assistant, ask “What commodity risks are mentioned?” Expand source [1] to check the citation.

For actual disclosures, download a text-based PDF from its issuer or the Saudi Exchange. Document Center links to publisher report libraries. Import it, enter the official URL and reporting period, then switch the active dataset to Uploaded disclosures. Complete reports are not bundled.

## Architecture

```mermaid
flowchart LR
    PDF[Disclosure PDF] --> P[Page-aware text passages]
    P --> S[LangChain sentiment pipeline]
    S --> C[Pandas and Plotly]
    P --> K[Indicator keywords]
    P --> E[Sentence Transformers embeddings]
    E --> F[FAISS index]
    F --> Q[Cited evidence]
    P --> L[Keyword fallback]
    L --> Q
```

## Testing

```sh
python -m pip install reportlab
python -m unittest discover -s tests -v
```

Local tests cover page provenance, content identity, corrupted and encrypted PDFs, keyword retrieval, citation validation and the six page entry points. The cloud network returned HTTP 403 for Hugging Face and publisher access, so model inference and real-disclosure evaluation remain unverified.

Text-based PDFs are capped at 25 MB, 300 pages and 300 extracted passages each. OCR and numerical validation are outside scope. Model confidence and retrieval scores do not measure factual accuracy. Session documents and history are temporary. For research and education only.

## Rollback

The original production source is preserved on `backup-main-aca42a2`. To roll back a deployment after merge, revert the redesign commit on main and let the existing Streamlit app redeploy. Confirm the dashboard loads at the production URL.

Developed by [Aeshah Alaklbi](https://github.com/aisha-alaklbi).

## Redesign validation

Chromium rendered all six pages at 1440 × 1000, 820 × 1180 and 390 × 844 with a dark browser preference and the configured light app theme. Browser checks passed for multiple PDF selection, duplicate detection, indicator evidence, navigation persistence and removal using generated PDF fixtures. FAISS ranked the expected page with fixed test vectors. The running app used approximately 241 MiB of resident memory after UI testing, with AI model weights unloaded. This is a point measurement from the cloud development instance.

Native iPad Safari, real-disclosure processing, live model inference, scored CSV export and production deployment still require validation. The optional generator is limited to selecting source excerpts.

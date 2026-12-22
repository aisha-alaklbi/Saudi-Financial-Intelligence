# Saudi Financial Intelligence Assistant

A portfolio prototype for exploring Saudi corporate disclosures using NLP, semantic retrieval and a Streamlit dashboard.

## Features
- Upload public text-based PDF disclosures, with page-level provenance.
- English financial sentiment using FinBERT; Arabic/mixed text uses multilingual general sentiment.
- LangChain runnable pipeline, Pandas analytics and SQLite aggregation.
- Multilingual semantic search using sentence-transformers and FAISS.
- Optional experimental English RAG answer using FLAN-T5, with retrieved evidence shown separately.
- Financial indicator passage discovery and CSV export.

## Quick start
Python 3.11 recommended.
```bash
pip install -r requirements.txt
streamlit run app.py
```
For Streamlit Community Cloud, upload these files to a public GitHub repository and select `app.py` as the entry point. Model downloads require internet and sufficient memory; free hosting may run out of RAM, particularly with optional generation. Local execution is an alternative.

## Data and limitations
The built-in demo is synthetic, not actual Saudi company data. Upload public disclosures from [Saudi Exchange](https://www.saudiexchange.sa/) or issuer investor-relations sites. The app does not scrape live market data. PDF OCR, verified numeric extraction and financial forecasting are outside scope. Sentiment confidence is not measured accuracy. Generated answers can hallucinate. Verify source passages. Arabic semantic retrieval is supported; generated answers are experimental and intended for English. No paid API key is required.

## Architecture
PDF → page-aware chunks → LangChain sentiment pipeline → SQLite/Pandas → dashboard. Question → multilingual embeddings → FAISS retrieval → source passages → optional FLAN-T5 answer.

## Author
Aeshah Alaklbi

# Saudi Financial Intelligence Assistant
Aeshah Alaklbi | Portfolio research prototype

A Streamlit workspace for exploring Saudi corporate disclosures through financial sentiment analysis, multilingual semantic retrieval and page-level evidence.

## Run locally
Python 3.11 recommended.
```bash
pip install -r requirements.txt
streamlit run app.py
```
Streamlit Community Cloud: select `app.py` as entry point. Model downloads require internet and sufficient RAM.

## Workflow
1. Select the explicitly synthetic demo or upload public text-based PDF disclosures from Saudi Exchange or issuer investor relations.
2. Analyze passages, filter sentiment by company label and export CSV.
3. Explore financial indicator keyword matches.
4. Ask a question and inspect ranked evidence with page references. Optional experimental English generation uses FLAN-T5.

## Architecture
PDF extraction → overlapping page-aware chunks → LangChain runnable + FinBERT (English) or multilingual general sentiment (Arabic/mixed) → Pandas/SQLite dashboard. Multilingual MiniLM embeddings → session-local FAISS index → evidence retrieval → optional FLAN-T5 generation.

## Limitations
Synthetic demo is not market data. Uploaded filenames are company labels. No live market feed, OCR, verified numeric extraction or forecasting. Analysis is capped at 300 passages. Model confidence is not accuracy. Similarity is not proof of relevance. Generated answers may hallucinate. Models can exceed free hosting memory. No paid API key required. Do not upload confidential documents. No investment advice.

## Validation status
Python syntax checked for this package. Full model inference, real-report evaluation, browser layout and cloud deployment require further testing. No measured accuracy claims are made.

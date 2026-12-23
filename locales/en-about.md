### Research workflow
Disclosure PDFs are parsed by page with pypdf and split into overlapping passages.
LangChain runs sentiment analysis, Pandas and Plotly summarize results, and
Sentence Transformers and FAISS rank source passages for evidence-backed research.
When semantic retrieval is unavailable, the assistant reports keyword matches.

### Data and limitations
Use official issuer or Saudi Exchange PDFs. The built-in demo is fictional.
Scanned PDFs require OCR before import. Indicator search identifies passages;
figures should be verified against the original disclosure. Model scores
depend on the language and context of each passage.

### Developer
[Aeshah Alaklbi](https://github.com/aisha-alaklbi) · AI engineering, data science, and software development.

For research and education only. This application does not provide investment advice.

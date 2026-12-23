"""Streamlit entry point for Saudi Financial Intelligence."""
from hashlib import sha256
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from documents import ingest
from engine import analyze, build_index, search
from research import encoder, generator, grounded_excerpt, lexical_search, sentiment
from sources import DEMO, PUBLISHERS

st.set_page_config(page_title="Saudi Financial Intelligence", layout="wide")
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {max-width:1280px;padding-top:4.5rem}
[data-testid="stSidebar"] {border-right:1px solid #dbe5e1;background:#fff}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:.55rem .65rem;border-radius:8px;width:100%}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#e4f3ed;font-weight:700}
[data-testid="stAppDeployButton"] {display:none}
[data-testid="stMetric"], [data-testid="stVerticalBlockBorderWrapper"] {
  background:#fff;border-radius:12px;
}
[data-testid="stMetric"] {border:1px solid #dbe5e1;padding:1rem}
.hero {background:#102A43;color:white;border-radius:16px;padding:clamp(1.25rem,4vw,2.75rem);
  margin-bottom:1.25rem}
.hero h1 {font-size:clamp(1.8rem,4vw,2.7rem);color:white;margin:.25rem 0}
.hero p {color:#dce7ed;max-width:58ch}
.eyebrow {color:#a7e9d8;letter-spacing:.12em;font-size:.75rem;font-weight:700}
.brand {display:flex;align-items:center;gap:.65rem;font-weight:700;line-height:1.25}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding-inline:1rem}}
</style>
""", unsafe_allow_html=True)
s = st.session_state
for key, default in dict(docs={}, dataset="Synthetic demo", ratings={}, chats={},
                         indexes={}, upload_epoch=0, rejected={}).items():
    s.setdefault(key, default)

def invalidate():
    s.ratings.clear()
    s.chats.clear()
    s.indexes.clear()

with st.sidebar:
    st.markdown("""<div class="brand"><svg width="36" height="36" viewBox="0 0 36 36"
    aria-hidden="true"><rect width="36" height="36" rx="9" fill="#087F68"/>
    <path d="M8 26h20M11 22v-5m7 5V12m7 10V8" stroke="white"
    stroke-width="2.4" stroke-linecap="round"/></svg><span>Saudi Financial<br>Intelligence</span></div>""",
                unsafe_allow_html=True)
    st.divider()
    page = st.radio("Workspace navigation", ["Overview", "Document Center", "Sentiment Analysis",
                    "Financial Indicators", "AI Research Assistant", "About"],
                    label_visibility="collapsed", key="page")
    st.divider()
    st.caption("Saudi capital markets research")
    st.caption("Aeshah Alaklbi")

def navigate(target):
    s.page = target

def workspace_rows():
    if s.dataset == "Synthetic demo":
        return [dict(row, document_id=row["company"], period="", url="", published="") for row in DEMO]
    return [dict(row, company=d["company"], period=d["period"], source=d["name"],
                 document_id=d["id"], url=d["url"], published=d["published"])
            for d in s.docs.values() for row in d["passages"]]

def heading(title, description):
    st.title(title)
    st.write(description)

def breakdown(frame, group, key):
    counts = frame.groupby([group, "label"], dropna=False).size().reset_index(name="Passages")
    figure = px.bar(counts, x=group, y="Passages", color="label",
                    color_discrete_map={"positive":"#16A34A", "negative":"#DC2626", "neutral":"#94A3B8"},
                    category_orders={"label":["positive","neutral","negative"]},
                    labels={"label":"Sentiment","company":"Company","source":"Document","period":"Period"})
    figure.update_layout(height=320, margin=dict(l=10,r=10,t=15,b=10), legend_orientation="h")
    st.plotly_chart(figure, key=key)

rows = workspace_rows()
rated = s.ratings.get(s.dataset)
if s.dataset == "Synthetic demo" and page != "About":
    st.caption("SYNTHETIC DEMO · Fictional companies and disclosures")

if page == "Overview":
    st.markdown("""<section class="hero"><span class="eyebrow">DISCLOSURE RESEARCH</span>
    <h1>Saudi Financial Intelligence</h1><p>Read corporate disclosures, compare financial
    sentiment, and trace research findings back to the source page.</p></section>""",
                unsafe_allow_html=True)
    left, right = st.columns(2)
    left.button("Open Document Center", on_click=navigate, args=("Document Center",), type="primary")
    right.button("Ask the research assistant", on_click=navigate, args=("AI Research Assistant",))
    st.subheader("Dataset overview")
    st.caption(f"{s.dataset} · {len(rows):,} source passages")
    cols = st.columns(3)
    cols[0].metric("Documents indexed", len({r["document_id"] for r in rows}))
    cols[1].metric("Companies represented", len({r["company"] for r in rows}))
    cols[2].metric("Passages sentiment-scored", len(rated) if rated is not None else 0)
    if rated is not None:
        st.subheader("Sentiment across companies")
        breakdown(rated, "company", "overview-chart")
    else:
        st.info("Open Sentiment Analysis to score the current dataset. Evidence search is available immediately.")
    st.subheader("Documents in this dataset")
    if rows:
        st.dataframe(pd.DataFrame(rows)[["company","source","period"]].drop_duplicates(),
                     hide_index=True, column_config={"source":"Document","company":"Company","period":"Period"})
    else:
        st.info("Upload a disclosure in Document Center to populate this workspace.")

elif page == "Document Center":
    heading("Document Center", "Import PDF disclosures and manage the dataset used across the workspace.")
    st.radio("Active dataset", ["Synthetic demo","Uploaded disclosures"], horizontal=True, key="dataset")
    with st.expander("Find official Saudi disclosures"):
        for name, url in PUBLISHERS.items():
            st.markdown(f"- [{name}]({url})")
        st.caption("Download a text-based report from its publisher, then import it here with its source URL.")
    with st.form("upload"):
        files = st.file_uploader("Disclosure PDFs · 25 MB each", type=["pdf"],
                                 accept_multiple_files=True, key=f"upload-{s.upload_epoch}")
        uploaded = st.form_submit_button("Process PDFs", type="primary")
    if uploaded:
        if not files:
            st.warning("Select at least one PDF.")
        else:
            progress = st.progress(0)
            for i, file in enumerate(files, 1):
                data = file.getvalue()
                digest = sha256(data).hexdigest()
                if digest in s.docs:
                    s.rejected[file.name] = "Duplicate PDF already in this workspace."
                else:
                    try:
                        doc = ingest(file.name, data)
                        if sum(len(d["passages"]) for d in s.docs.values()) + len(doc["passages"]) > 1500:
                            raise ValueError("The workspace holds up to 1,500 passages. Remove a document before adding this one.")
                        s.docs[digest] = dict(doc, company=file.name.rsplit(".",1)[0], period="", url="", published="")
                        s.rejected.pop(file.name, None)
                        invalidate()
                    except ValueError as exc:
                        s.rejected[file.name] = str(exc)
                progress.progress(i / len(files))
    for filename, message in s.rejected.items():
        st.warning(f"{filename} · {message}")
    for doc in list(s.docs.values()):
        ident = doc["id"]
        with st.container(border=True):
            st.subheader(doc["name"])
            status = "Passage limit reached" if doc["truncated"] else "Ready"
            st.caption(f'{doc["size"]/1024:,.1f} KB · {doc["pages"]} pages · {len(doc["passages"])} passages · {status}')
            with st.form(f"metadata-{ident}"):
                c1, c2 = st.columns(2)
                company = c1.text_input("Company", doc["company"])
                period = c2.text_input("Reporting period", doc["period"])
                url = c1.text_input("Official source URL", doc["url"])
                published = c2.text_input("Publication date, if known", doc["published"])
                if st.form_submit_button("Save metadata"):
                    if not company.strip() or (url and not re.fullmatch(r"https?://[^\s]+", url)):
                        st.error("Enter a company and use an HTTP or HTTPS source URL.")
                    else:
                        doc.update(company=company.strip(), period=period.strip(), url=url, published=published)
                        invalidate()
                        st.rerun()
            if st.button("Remove document", key=f"remove-{ident}"):
                del s.docs[ident]
                s.upload_epoch += 1
                invalidate()
                st.rerun()
    if (s.docs or s.rejected or s.ratings or s.chats) and st.checkbox("Confirm workspace reset") and st.button("Reset workspace"):
        s.docs.clear()
        s.rejected.clear()
        s.upload_epoch += 1
        invalidate()
        st.rerun()

elif page == "Sentiment Analysis":
    heading("Sentiment Analysis", "Compare the language used across companies, reports, and reporting periods.")
    st.caption("English uses financial FinBERT. Passages containing Arabic use a general multilingual model. Confidence is the model score and should not be interpreted as measured accuracy or a stock forecast.")
    if not rows:
        st.info("Import a document before running sentiment analysis.")
    elif rated is None and st.button("Analyze dataset", type="primary"):
        try:
            with st.spinner("Loading sentiment models and scoring passages…"):
                rated = analyze(rows, lambda text, **kw: sentiment(bool(re.search(r"[\u0600-\u06ff]", text)))(text, **kw))
                rated["label"] = rated["label"].str.lower()
                s.ratings[s.dataset] = rated
        except Exception:
            st.error("Sentiment scoring could not finish. Check model download access and available memory, then retry.")
    if rows and rated is None:
        st.info("Run the analysis to see sentiment trends and filter individual passages.")
    if rated is not None:
        a, b, c = st.columns(3)
        companies = a.multiselect("Companies", sorted(rated.company.unique()))
        docs = b.multiselect("Documents", sorted(rated.source.unique()))
        labels = c.multiselect("Sentiment", ["positive","neutral","negative"])
        view = rated
        for field, values in [("company",companies),("source",docs),("label",labels)]:
            if values:
                view = view[view[field].isin(values)]
        query = st.text_input("Search passages")
        if query:
            view = view[view.text.str.contains(query, case=False, regex=False)]
        if view.empty:
            st.info("No passages match these filters.")
        else:
            for column in ["company","source","period"]:
                sample = view if column != "period" else view[view.period.ne("")]
                if not sample.empty:
                    breakdown(sample, column, f"sentiment-{column}")
            st.dataframe(view[["company","source","period","page","text","label","score"]], hide_index=True,
                         column_config={"score":st.column_config.ProgressColumn("Model confidence", min_value=0,max_value=1)})
            st.download_button("Export filtered CSV", view.drop(columns=["document_id"]).to_csv(index=False).encode("utf-8-sig"),
                               file_name="sentiment.csv", mime="text/csv")

elif page == "Financial Indicators":
    heading("Financial Indicators", "Find original disclosure passages about financial performance and risk.")
    indicators = {
        "Revenue": r"\brevenues?\b|الإيرادات",
        "Net profit": r"\bnet (profit|income|loss)\b|صافي الربح",
        "Operating profit": r"\boperating (profit|income|loss)\b|الربح التشغيلي",
        "Total assets": r"\btotal assets\b|إجمالي الأصول",
        "Liabilities": r"\bliabilities\b|المطلوبات|الالتزامات",
        "Earnings per share": r"\b(earnings per share|eps)\b|ربحية السهم",
        "Cash flow": r"\bcash flows?\b|التدفقات النقدية",
        "Financial risks": r"\brisks?\b|المخاطر"
    }
    topic = st.selectbox("Indicator", list(indicators))
    st.caption("Keyword matches are source evidence. Figures, currency, and units should be verified in the original report.")
    matches = [r for r in rows if re.search(indicators[topic],r["text"],re.I)]
    if not matches:
        st.info("No passages match this indicator in the active dataset.")
    for r in matches:
        with st.container(border=True):
            st.markdown(f'**{r["company"]}**')
            st.caption(f'{r["source"]} · Page {r["page"]}' + (f' · {r["period"]}' if r["period"] else ""))
            st.text(r["text"])
            if r["url"]:
                st.link_button("Original disclosure", r["url"])

elif page == "AI Research Assistant":
    heading("AI Research Assistant", "Ask the active dataset a question and inspect the passages behind the response.")
    if not rows:
        st.info("Import disclosures or select the synthetic demo in Document Center.")
    else:
        history = s.chats.setdefault(s.dataset, [])
        left, right = st.columns([3, 2])
        with left:
            companies = st.multiselect("Companies", sorted({r["company"] for r in rows}))
            docs = st.multiselect("Documents", sorted({r["source"] for r in rows}))
            if st.button("Reset conversation"):
                history.clear()
                st.rerun()
            if len(history) == 0:
                st.info("Try: What commodity risks are mentioned? Or: What does the report say about revenue?")
            for q, answer, _, _ in history:
                with st.chat_message("user"):
                    st.text(q)
                with st.chat_message("assistant"):
                    st.text(answer)
            use_model = st.checkbox("Use experimental English excerpt selection", help="Downloads FLAN-T5 on first use. Falls back to retrieved passages when unavailable.")
            question = st.chat_input("Ask about the disclosures", max_chars=500)
            if question and question.strip():
                selected = [r for r in rows if (not companies or r["company"] in companies)
                            and (not docs or r["source"] in docs)]
                mode = "Semantic cosine similarity"
                hits = []
                with st.spinner("Looking for supporting passages…"):
                    if selected:
                        try:
                            model = encoder()
                            key = (s.dataset, tuple(companies), tuple(docs))
                            if key not in s.indexes:
                                if len(s.indexes) >= 4:
                                    s.indexes.pop(next(iter(s.indexes)))
                                s.indexes[key] = build_index(selected, model)
                            hits = [r for r in search(selected, question, model, index=s.indexes[key])
                                    if r["similarity"] >= .35]
                        except Exception:
                            mode = "Keyword overlap · semantic model unavailable"
                            hits = lexical_search(selected, question)
                if hits:
                    answer = "\n\n".join(f'[{i}] {r["text"]}' for i,r in enumerate(hits[:2],1))
                    if use_model:
                        try:
                            with st.spinner("Selecting a cited excerpt…"):
                                excerpt = grounded_excerpt(question, hits, generator())
                            if excerpt:
                                answer = excerpt
                        except Exception:
                            answer = "Excerpt model unavailable. Retrieved passages follow.\n\n" + answer
                else:
                    answer = "Insufficient evidence in the selected disclosures. Try a more specific question or broaden the filters."
                history.append((question, answer, hits, mode))
                del history[:-20]
                st.rerun()
        with right:
            st.subheader("Source evidence")
            if not history:
                st.info("Ask a question to see supporting passages and page references here.")
            if history:
                turn = st.selectbox("Question", range(len(history)), index=len(history)-1,
                                    format_func=lambda i: f"{i+1}. {history[i][0]}")
                _, _, hits, mode = history[turn]
                st.caption(f"{mode}. Scores rank retrieved passages and do not measure factual accuracy.")
                for i,r in enumerate(hits,1):
                    with st.expander(f'[{i}] {r["company"]} · Page {r["page"]} · {r["similarity"]:.2f}', expanded=i==1):
                        st.caption(r["source"])
                        st.text(r["text"])
                        if r["url"]:
                            st.link_button("Original disclosure",r["url"])
                if not hits:
                    st.info("No supporting passages found.")

else:
    heading("About", "Financial document intelligence for Saudi capital markets research.")
    st.markdown("""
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
    """)

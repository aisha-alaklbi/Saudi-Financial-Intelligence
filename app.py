"""Streamlit entry point for Saudi Financial Intelligence."""
from hashlib import sha256
from html import escape
from pathlib import Path
import re
import logging

import pandas as pd
import plotly.express as px
import streamlit as st

from documents import ingest
from finance import extract_financial
from finance_dashboard import dashboard
import finance_store
from localization import browser_locale, csv_bytes, translator
from indicators import INDICATORS, normalize, has_arabic
from engine import analyze, build_index, search
from research import encoder, generator, grounded_excerpt, lexical_search, sentiment
from sources import DEMO, PUBLISHERS
from finance_demo import demo_records
from official_library import OFFICIAL, DEMO as DEMO_DATASET, UPLOAD, official_bundle
from research_finance import recorded_amounts, restrict_passages
from time import monotonic

st.set_page_config(page_title="Saudi Financial Intelligence", layout="wide")
s = st.session_state
s.setdefault("locale", browser_locale(st.context.headers.get("Accept-Language", "")))
t = translator(s.locale)
arabic = s.locale == "ar"
locale_dir = Path(__file__).parent / "locales"
direction = (locale_dir / ("rtl.html" if arabic else "ltr.html")).read_text(encoding="utf-8")
native_labels = (locale_dir / "native-controls.js").read_text(encoding="utf-8")
st.html(f"{direction}<script>{native_labels}</script>", unsafe_allow_javascript=True)

st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {max-width:1280px;padding-top:3.5rem}
[data-testid="stSidebar"] {border-right:1px solid #dbe5e1;background:#fff}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:.55rem .65rem;border-radius:8px;width:100%}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#e4f3ed;font-weight:700}
[data-testid="stAppDeployButton"], footer {display:none}
[data-testid="stMetric"], [data-testid="stVerticalBlockBorderWrapper"] {
  background:#fff;border-radius:12px;
}
[data-testid="stMetric"] {border:1px solid #dbe5e1;padding:1rem}
.hero {background:#102A43;color:white;border-radius:16px;padding:clamp(1rem,3vw,2rem);
  margin-bottom:.55rem}
.hero h1 {font-size:clamp(1.8rem,4vw,2.7rem);color:white;margin:.25rem 0}
.hero p {color:#dce7ed;max-width:58ch}
.eyebrow {color:#a7e9d8;letter-spacing:.12em;font-size:.75rem;font-weight:700}
.source-text {white-space:pre-wrap;overflow-wrap:anywhere;text-align:start}
.brand {display:flex;align-items:center;gap:.65rem;font-weight:700;line-height:1.25}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding-inline:1rem}}
</style>
""", unsafe_allow_html=True)
official_records, official_documents = official_bundle()
options = [OFFICIAL, DEMO_DATASET, UPLOAD] if official_records else [DEMO_DATASET, UPLOAD]
for key, default in dict(docs={}, dataset=options[0], ratings={}, chats={},
                         indexes={}, upload_epoch=0, rejected={}).items():
    s.setdefault(key, default)
if s.dataset not in options:
    s.dataset = options[0]

def invalidate():
    s.ratings.pop("Uploaded disclosures", None)
    s.chats.pop("Uploaded disclosures", None)
    for key in list(s.indexes):
        if key[0] == "Uploaded disclosures":
            del s.indexes[key]

with st.sidebar:
    st.markdown(f"""<div class="brand"><svg width="36" height="36" viewBox="0 0 36 36"
    aria-hidden="true"><rect width="36" height="36" rx="9" fill="#087F68"/>
    <path d="M8 26h20M11 22v-5m7 5V12m7 10V8" stroke="white"
    stroke-width="2.4" stroke-linecap="round"/></svg><span>{t("Saudi Financial Intelligence")}</span></div>""",
                unsafe_allow_html=True)
    st.divider()
    page = st.radio(t("Workspace navigation"), ["Overview", "Document Center", "Sentiment Analysis",
                    "Financial Indicators", "AI Research Assistant", "About"],
                    label_visibility="collapsed", key="page", format_func=t)
    st.divider()
    st.caption(t("Saudi capital markets research"))
    st.caption(t("Aeshah Alaklbi"))

st.radio(t("Language"), ["en", "ar"], format_func={"en": "English", "ar": "العربية"}.__getitem__,
         horizontal=True, key="locale", label_visibility="collapsed")


def set_dataset():
    s.dataset = s.dataset_choice


def analyze_demo():
    s.dataset = "Synthetic demo"
    s.dataset_choice = "Synthetic demo"
    s.page = "Overview"


def navigate(target):
    s.page = target

def workspace_rows():
    if s.dataset == OFFICIAL:
        return [dict(company=r.company, source=r.document, page=r.page, text=r.evidence,
                     period=r.period, url=r.url, document_id=r.document_id,
                     published=official_documents[r.document_id]["publication_date"])
                for r in official_records]
    if s.dataset == "Synthetic demo":
        return [dict(row, document_id=row["company"], period="", url="", published="") for row in DEMO]
    return [dict(row, company=d["company"], period=d["period"], source=d["name"],
                 document_id=d["id"], url=d["url"], published=d["published"])
            for d in s.docs.values() for row in d["passages"]]

def heading(title, description):
    st.title(title, anchor=False)
    st.write(description)

def source_text(value):
    st.markdown(f'<div class="source-text" dir="auto">{escape(value)}</div>', unsafe_allow_html=True)


def demo_name(value):
    return t(value) if s.dataset == "Synthetic demo" else value


def display_frame(frame):
    result = frame.copy()
    if s.dataset == "Synthetic demo":
        for col in ("company", "source"):
            if col in result:
                result[col] = result[col].map(demo_name)
    if "label" in result:
        result["label"] = result["label"].map(t)
    return result


HEADERS = {key: t(label) for key, label in {
    "company": "Company", "source": "Document", "period": "Period",
    "page": "Page", "text": "Passage", "label": "Sentiment",
    "score": "Model confidence", "published": "Publication date, if known",
    "url": "Official source URL",
}.items()}


def breakdown(frame, group, key):
    counts = display_frame(frame).groupby([group, "label"], dropna=False).size().reset_index(name="Passages")
    figure = px.bar(counts, x=group, y="Passages", color="label",
                    color_discrete_map={t("positive"):"#16A34A", t("negative"):"#DC2626", t("neutral"):"#94A3B8"},
                    category_orders={"label":[t("positive"),t("neutral"),t("negative")]},
                    labels={**HEADERS, "Passages": t("Passages")})
    figure.update_layout(height=320, margin=dict(l=10,r=10,t=15,b=10), legend_orientation="h")
    if arabic:
        figure.update_layout(font_family="Noto Sans Arabic, sans-serif",
                             legend=dict(x=1, xanchor="right"), yaxis=dict(side="right"))
    st.plotly_chart(figure, key=key)

rows = workspace_rows()
rated = s.ratings.get(s.dataset)
if s.dataset == "Synthetic demo" and page != "About":
    st.caption(t("SYNTHETIC DEMO · Fictional companies and disclosures"))

if page == "Overview":
    st.markdown(f"""<section class="hero"><span class="eyebrow">{t("DISCLOSURE RESEARCH")}</span>
    <h1>{t("Saudi Financial Intelligence")}</h1>
    <p>{t("Read corporate disclosures, compare financial sentiment, and trace research findings back to the source page.")}</p></section>""",
                unsafe_allow_html=True)
    demo_action, left, right = st.columns(3)
    demo_action.button(t("Analyze Demo Data"), on_click=analyze_demo, type="primary", key="overview-demo")
    left.button(t("Open Document Center"), on_click=navigate, args=("Document Center",))
    right.button(t("Ask the research assistant"), on_click=navigate, args=("AI Research Assistant",))
    dashboard(s, t, "overview", overview=True)
    st.subheader(t("Dataset overview"))
    st.caption(f'{t(s.dataset)} · {t("{count:,} source passages", count=len(rows))}')
    cols = st.columns(3)
    cols[0].metric(t("Documents indexed"), len({r["document_id"] for r in rows}))
    cols[1].metric(t("Companies represented"), len({r["company"] for r in rows}))
    cols[2].metric(t("Passages sentiment-scored"), len(rated) if rated is not None else 0)
    if rated is not None:
        st.subheader(t("Sentiment across companies"))
        breakdown(rated, "company", "overview-chart")
    else:
        st.info(t("Open Sentiment Analysis to score the current dataset. Evidence search is available immediately."))
    st.subheader(t("Documents in this dataset"))
    if rows:
        st.dataframe(display_frame(pd.DataFrame(rows)[["company","source","period"]].drop_duplicates()),
                     hide_index=True, width="stretch", column_config=HEADERS)
    else:
        st.info(t("Upload a disclosure in Document Center to populate this workspace."))

elif page == "Document Center":
    heading(t("Document Center"), t("Import PDF disclosures and manage the dataset used across the workspace."))
    s.setdefault("dataset_choice", s.dataset)
    st.radio(t("Active dataset"), options,
             horizontal=True, key="dataset_choice", on_change=set_dataset, format_func=t)
    if s.dataset == OFFICIAL:
        for doc in official_documents.values():
            st.link_button(f'{doc["company"]} · FY{doc["year"]} · {doc["language"].upper()} · {doc["publication_date"]}', doc["url"])
    elif s.dataset == "Synthetic demo":
        st.info(t("Explore the fictional companies and financial statements. No PDF is needed."))
        st.button(t("Analyze Demo Data"), on_click=analyze_demo, type="primary", key="document-demo")
        if s.docs:
            st.caption(t("Your uploaded documents are kept when you switch datasets."))
    else:
        with st.expander(t("Find official Saudi disclosures")):
            for name, url in PUBLISHERS.items():
                st.markdown(f"- [{t(name)}]({url})")
            st.caption(t("Download a text-based report from its publisher, then import it here with its source URL."))
        with st.form("upload"):
            files = st.file_uploader(t("Disclosure PDFs · 25 MB each"), type=["pdf"],
                                     accept_multiple_files=True, key=f"upload-{s.upload_epoch}")
            uploaded = st.form_submit_button(t("Process PDFs"), type="primary")
        if uploaded:
            if not files:
                st.warning(t("Select at least one PDF."))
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
                            s.docs[digest] = dict(doc, company=file.name.rsplit(".",1)[0], period="", url="", published="", sector="Unspecified")
                            try:
                                finance_store.save(s, extract_financial(data, s.docs[digest]))
                            except Exception:
                                logging.exception("Financial statement extraction could not complete")
                                s.docs[digest]["financial_error"] = True
                            s.rejected.pop(file.name, None)
                            invalidate()
                        except ValueError as exc:
                            s.rejected[file.name] = str(exc)
                    progress.progress(i / len(files))
        for filename, message in s.rejected.items():
            st.warning(f"{filename} · {t(message)}")
        for doc in list(s.docs.values()):
            ident = doc["id"]
            with st.container(border=True):
                st.subheader(doc["name"])
                status = "Passage limit reached" if doc["truncated"] else "Ready"
                st.caption(t("{size:,.1f} KB · {pages:,} pages · {passages:,} passages · {status}",
                             size=doc["size"]/1024, pages=doc["pages"],
                             passages=len(doc["passages"]), status=t(status)))
                if doc.get("financial_error"):
                    st.warning(t("Financial extraction failed. The document remains available for passage research."))
                with st.form(f"metadata-{ident}"):
                    c1, c2 = st.columns(2)
                    company = c1.text_input(t("Company"), doc["company"])
                    period = c2.text_input(t("Reporting period"), doc["period"])
                    url = c1.text_input(t("Official source URL"), doc["url"])
                    published = c2.text_input(t("Publication date, if known"), doc["published"])
                    sectors = ["Unspecified", "Banking", "Energy", "Telecommunications", "Industrial", "Retail"]
                    sector = c1.selectbox(t("Sector"), sectors, index=sectors.index(doc.get("sector","Unspecified")),
                                          format_func=t, key=f"sector-{ident}")
                    if st.form_submit_button(t("Save metadata")):
                        if not company.strip() or (url and not re.fullmatch(r"https?://[^\s]+", url)):
                            st.error(t("Enter a company and use an HTTP or HTTPS source URL."))
                        else:
                            doc.update(company=company.strip(), period=period.strip(), url=url, published=published, sector=sector)
                            finance_store.refresh_document(s,doc)
                            invalidate()
                            st.rerun()
                if st.button(t("Remove document"), key=f"remove-{ident}"):
                    finance_store.remove(s, ident)
                    del s.docs[ident]
                    s.upload_epoch += 1
                    invalidate()
                    st.rerun()
        if (s.docs or s.rejected or s.ratings or s.chats) and st.checkbox(t("Confirm workspace reset")) and st.button(t("Reset workspace")):
            s.docs.clear()
            s.pop("finance_database", None)
            s.rejected.clear()
            s.upload_epoch += 1
            invalidate()
            st.rerun()

elif page == "Sentiment Analysis":
    heading(t("Sentiment Analysis"), t("Compare the language used across companies, reports, and reporting periods."))
    st.caption(t("English uses financial FinBERT. Passages containing Arabic use a general multilingual model. Confidence is the model score and should not be interpreted as measured accuracy or a stock forecast."))
    if not rows:
        st.info(t("Import a document before running sentiment analysis."))
    elif rated is None and st.button(t("Analyze dataset"), type="primary"):
        try:
            with st.spinner(t("Loading sentiment models and scoring passages…")):
                rated = analyze(rows, lambda text, **kw: sentiment(has_arabic(text))(text, **kw))
                rated["label"] = rated["label"].str.lower()
                s.ratings[s.dataset] = rated
        except Exception:
            st.error(t("Sentiment scoring could not finish. Check model download access and available memory, then retry."))
    if rows and rated is None:
        st.info(t("Run the analysis to see sentiment trends and filter individual passages."))
    if rated is not None:
        a, b, c = st.columns(3)
        companies = a.multiselect(t("Companies"), sorted(rated.company.unique()), format_func=demo_name, placeholder=t("Choose options"), key="sent-companies")
        docs = b.multiselect(t("Documents"), sorted(rated.source.unique()), format_func=demo_name, placeholder=t("Choose options"), key="sent-docs")
        labels = c.multiselect(t("Sentiment"), ["positive","neutral","negative"], format_func=t, placeholder=t("Choose options"), key="sent-labels")
        view = rated
        for field, values in [("company",companies),("source",docs),("label",labels)]:
            if values:
                view = view[view[field].isin(values)]
        query = st.text_input(t("Search passages"), key="sent-query")
        if query:
            view = view[view.text.str.contains(query, case=False, regex=False)]
        if view.empty:
            st.info(t("No passages match these filters."))
        else:
            for column in ["company","source","period"]:
                sample = view if column != "period" else view[view.period.ne("")]
                if not sample.empty:
                    breakdown(sample, column, f"sentiment-{column}")
            st.dataframe(display_frame(view[["company","source","period","page","text","label","score"]]), hide_index=True, width="stretch",
                         column_config={**HEADERS, "score":st.column_config.ProgressColumn(t("Model confidence"), min_value=0,max_value=1)})
            st.download_button(t("Export filtered CSV"), csv_bytes(display_frame(view.drop(columns=["document_id"])), HEADERS),
                               file_name="sentiment.csv", mime="text/csv")

elif page == "Financial Indicators":
    heading(t("Financial Indicators"), t("Find original disclosure passages about financial performance and risk."))
    dashboard(s, t, "indicators")
    with st.expander(t("Search original passages by keyword")):
        topic = st.selectbox(t("Indicator"), list(INDICATORS), format_func=t, key="indicator")
        st.caption(t("Keyword matches are source evidence. Figures, currency, and units should be verified in the original report."))
        matches = [r for r in rows if INDICATORS[topic].search(normalize(r["text"]))]
        if not matches:
            st.info(t("No passages match this indicator in the active dataset."))
        for r in matches:
            with st.container(border=True):
                st.subheader(demo_name(r["company"]))
                st.caption(f'{demo_name(r["source"])} · {t("Page")} {r["page"]}' + (f' · {r["period"]}' if r["period"] else ""))
                source_text(r["text"])
                if r["url"]:
                    st.link_button(t("Original disclosure"), r["url"])

elif page == "AI Research Assistant":
    heading(t("AI Research Assistant"), t("Ask the active dataset a question and inspect the passages behind the response."))
    if not rows:
        st.info(t("Import disclosures or select the synthetic demo in Document Center."))
    else:
        history = s.chats.setdefault(s.dataset, [])
        left, right = st.columns([3, 2])
        with left:
            companies = st.multiselect(t("Companies"), sorted({r["company"] for r in rows}), format_func=demo_name, placeholder=t("Choose options"), key="chat-companies")
            docs = st.multiselect(t("Documents"), sorted({r["source"] for r in rows}), format_func=demo_name, placeholder=t("Choose options"), key="chat-docs")
            if history and st.button(t("Reset conversation")):
                history.clear()
                st.rerun()
            if len(history) == 0:
                st.info(t("Try: What commodity risks are mentioned? Or: What does the report say about revenue?"))
            for turn_data in history:
                q, answer, evidence, _ = turn_data[:4]
                notice = turn_data[4] if len(turn_data) == 5 else None
                with st.chat_message("user"):
                    source_text(q)
                with st.chat_message("assistant"):
                    if notice:
                        st.caption(t(notice))
                    if evidence:
                        st.caption(t("Source evidence") if turn_data[3] == "Structured financial record" else t("Original-language excerpts are shown below."))
                    source_text(t(answer))
            use_model = st.checkbox(
                t("Use experimental English excerpt selection"),
                help=t("Downloads FLAN-T5 on first use. Falls back to retrieved passages when unavailable."),
                key="excerpt-model", disabled=arabic,
            )
            question = st.chat_input(t("Ask about the disclosures"), max_chars=500)
            if question and question.strip():
                selected = [r for r in rows if (not companies or r["company"] in companies)
                            and (not docs or r["source"] in docs)]
                records = (official_records if s.dataset == OFFICIAL else
                           demo_records() if s.dataset == "Synthetic demo" else finance_store.read(s))
                numeric = recorded_amounts(question, records, companies, docs)
                # The fictional financial statements and the narrative demo use different companies.
                if numeric is not None or (s.dataset == "Synthetic demo" and
                                           ("illustrative bank" in question.casefold() or "المصرف الافتراضي" in question)):
                    mode = "Structured financial record"
                    notice = None
                    hits = []
                    if numeric:
                        record = numeric[0]
                        hits = [dict(company=record.company, source=record.document, url=record.url,
                                     page=record.page, text=record.evidence)]
                        answer = (f"[1] {t(record.company)} · {record.period} · {t(record.indicator)}\n"
                                  f"{record.value} {record.currency} · {t(record.status)}")
                    else:
                        answer = "No unique matching financial record. Specify one company, indicator and reporting period."
                else:
                    mode = "Semantic cosine similarity"
                    hits = []
                    notice = None
                    selected = restrict_passages(selected, question)
                    with st.spinner(t("Looking for supporting passages…")):
                        if selected:
                            try:
                                if s.get("encoder_retry_at",0) > monotonic():
                                    raise RuntimeError("Encoder temporarily unavailable")
                                model = encoder()
                                key = (s.dataset, tuple(companies), tuple(docs), tuple(r["period"] for r in selected))
                                if key not in s.indexes:
                                    if len(s.indexes) >= 4:
                                        s.indexes.pop(next(iter(s.indexes)))
                                    s.indexes[key] = build_index(selected, model)
                                hits = [r for r in search(selected, question, model, index=s.indexes[key])
                                        if r["similarity"] >= .35]
                            except Exception:
                                if s.get("encoder_retry_at",0) <= monotonic():
                                    s.encoder_retry_at = monotonic()+60
                                mode = "Keyword overlap · semantic model unavailable"
                                hits = lexical_search(selected, question)
                    if hits:
                        answer = "\n\n".join(f'[{i}] {r["text"]}' for i,r in enumerate(hits[:2],1))
                        if use_model and not arabic and not has_arabic(question):
                            try:
                                with st.spinner(t("Selecting a cited excerpt…")):
                                    excerpt = grounded_excerpt(question, hits, generator())
                                if excerpt:
                                    answer = excerpt
                            except Exception:
                                notice = "Excerpt model unavailable. Retrieved passages follow."
                    else:
                        answer = "Insufficient evidence in the selected disclosures. Try a more specific question or broaden the filters."
                history.append((question, answer, hits, mode, notice))
                del history[:-20]
                st.rerun()
        with right:
            st.subheader(t("Source evidence"))
            if not history:
                st.info(t("Ask a question to see supporting passages and page references here."))
            if history:
                turn = st.selectbox(t("Question"), range(len(history)), index=len(history)-1,
                                    format_func=lambda i: f"{i+1}. {history[i][0]}")
                _, _, hits, mode = history[turn][:4]
                st.caption(t(mode) if mode == "Structured financial record" else
                           f'{t(mode)} · {t("Scores rank retrieved passages and do not measure factual accuracy.")}')
                for i,r in enumerate(hits,1):
                    score = f' · {r["similarity"]:.2f}' if "similarity" in r else ""
                    with st.expander(f'[{i}] {demo_name(r["company"])} · {t("Page")} {r["page"]}{score}', expanded=i==1):
                        st.caption(demo_name(r["source"]))
                        source_text(r["text"])
                        if r["url"]:
                            st.link_button(t("Original disclosure"),r["url"])
                if not hits:
                    st.info(t("No supporting passages found."))

else:
    heading(t("About"), t("Financial document intelligence for Saudi capital markets research."))
    st.markdown((Path(__file__).parent / "locales" / f"{s.locale}-about.md").read_text(encoding="utf-8"))

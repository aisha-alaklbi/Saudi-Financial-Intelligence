import hashlib
import re
import pandas as pd
import streamlit as st
from engine import extract_pdf, analyze, search, summarize, metrics, store, build_index

st.set_page_config(page_title='Saudi Financial Intelligence',page_icon='📊',layout='wide')
st.markdown('''<style>
.block-container{max-width:1280px;padding-top:2rem} [data-testid="stMetric"]{background:#fff;border:1px solid #dce5e8;border-radius:12px;padding:16px} [data-testid="stMetricValue"]{color:#08695d} .hero{background:#102f3d;color:#fff;padding:28px;border-radius:16px;margin-bottom:20px}.hero h1{color:white;font-size:2rem;margin:8px 0}.hero p{color:#c6d9df;margin:0}.eyebrow{font-size:.75rem;letter-spacing:.13em;color:#8ed9c5} </style>''',unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="eyebrow">RESEARCH WORKSPACE · SAUDI CAPITAL MARKETS</div><h1>Saudi Financial Intelligence</h1><p>Explore corporate disclosures, financial language and source-backed evidence.</p></div>',unsafe_allow_html=True)

@st.cache_resource(max_entries=2)
def sentiment_model(arabic=False):
    from transformers import pipeline
    model='cardiffnlp/twitter-xlm-roberta-base-sentiment' if arabic else 'ProsusAI/finbert'
    return pipeline('sentiment-analysis',model=model,tokenizer=model,device=-1)

@st.cache_resource
def encoder_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')

@st.cache_resource
def answer_model():
    from transformers import pipeline
    return pipeline('text2text-generation',model='google/flan-t5-base',device=-1)

DEMO=[dict(company=c,source='Synthetic demonstration',page=1,text=t) for c,t in [
('Demo Energy','Revenue increased due to higher sales volumes. Net profit improved compared with the prior year.'),('Demo Energy','Operating costs increased and management identified commodity price volatility as a key risk.'),('Demo Bank','Net income rose as financing demand increased and credit losses declined.'),('Demo Bank','The board scheduled its next ordinary meeting. No financial guidance was issued.'),('Demo Telecom','Revenue declined as competition intensified. Management noted pressure on margins.'),('Demo Telecom','The company expanded its network and reported improved customer retention.')]]
with st.sidebar:
    st.title('Research workspace')
    mode=st.radio('Data source',['Synthetic demo','Upload disclosures'])
    files=st.file_uploader('Text-based PDF reports',type='pdf',accept_multiple_files=True) if mode=='Upload disclosures' else []
    st.caption('Public disclosures only. Scanned PDFs require OCR. Up to 300 passages per analysis.')
    st.link_button('Saudi Exchange disclosures','https://www.saudiexchange.sa/')
    run=st.button('Analyze documents',type='primary',use_container_width=True)
    if st.button('Clear workspace',use_container_width=True):
        for key in ['result','index','hits','answer','question_result']: st.session_state.pop(key,None)
        st.rerun()
    st.caption('Models download on first use. CPU inference may take several minutes.')
key=(mode,tuple((f.name,hashlib.sha256(f.getvalue()).hexdigest()) for f in files))
if run:
    for k in ['result','index','hits','answer','question_result']: st.session_state.pop(k,None)
    try:
        rows=DEMO if mode=='Synthetic demo' else []
        if mode!='Synthetic demo':
            for f in files:
                try:
                    f.seek(0); extracted=extract_pdf(f,f.name.rsplit('.',1)[0]); rows.extend(extracted)
                    if not extracted: st.warning(f'No readable text in {f.name}')
                except Exception: st.warning(f'Could not read {f.name}. Check that it is a valid, unencrypted PDF.')
        if not rows: st.warning('No readable documents. Select a demo or upload a text-based PDF.'); st.stop()
        total=len(rows); rows=rows[:300]
        with st.spinner('Analyzing financial language…'):
            def classify(text,**kwargs): return sentiment_model(bool(re.search(r'[\u0600-\u06ff]',text)))(text,**kwargs)
            df=analyze(rows,classify); df['label']=df['label'].str.lower()
            st.session_state.result=(key,rows,df,total)
    except Exception as exc:
        st.error('Analysis failed. Try a smaller document or restart the app.'); print(repr(exc))
if 'result' not in st.session_state or st.session_state.result[0]!=key:
    st.subheader('Start your research')
    a,b,c=st.columns(3)
    with a: st.markdown('**01 · Documents**'); st.write('Upload public PDF disclosures or explore the clearly labeled synthetic demo.')
    with b: st.markdown('**02 · Analytics**'); st.write('Compare sentiment and find passages mentioning financial indicators.')
    with c: st.markdown('**03 · Evidence**'); st.write('Ask a question and inspect relevant passages with page references.')
    st.info('Choose a data source in the sidebar and select Analyze documents. No market results are shown until analysis completes.')
    st.stop()
_,rows,df,total=st.session_state.result
if mode=='Synthetic demo': st.warning('SYNTHETIC DEMO · Fictional companies and statements; not actual market data.')
if total>len(rows): st.warning(f'Analyzed {len(rows)} of {total} passages. Results are partial.')
a,b,c,d=st.columns(4)
a.metric('Source documents',df.source.nunique()); b.metric('Company labels',df.company.nunique()); c.metric('Passages',len(df)); d.metric('Mean confidence',f'{df.score.mean():.1%}')
st.caption('Confidence is not measured accuracy. Uploaded filenames are used as company labels; Arabic sentiment is general-purpose.')
t1,t2,t3=st.tabs(['Overview & sentiment','Financial indicators','AI evidence assistant'])
with t1:
    selected=st.multiselect('Filter company labels',sorted(df.company.unique()),default=sorted(df.company.unique()))
    view=df[df.company.isin(selected)]
    if view.empty: st.info('Select at least one company label.')
    else:
        st.subheader('Sentiment distribution'); st.bar_chart(pd.crosstab(view.company,view.label))
        st.dataframe(store(view),hide_index=True,use_container_width=True)
        st.subheader('Source passages'); st.dataframe(view[['company','source','page','label','score','text']],hide_index=True,use_container_width=True)
        st.download_button('Export filtered CSV',view.to_csv(index=False).encode('utf-8-sig'),'analysis.csv','text/csv')
with t2:
    st.subheader('Financial indicator evidence'); st.caption('Keyword matches only; amounts and accounting periods are not normalized or verified.')
    found=metrics(rows)
    if found.empty: st.info('No supported indicator keywords found.')
    else: st.dataframe(found[['company','source','page','indicator','text']],hide_index=True,use_container_width=True)
with t3:
    st.subheader('Ask the reports'); st.caption('Multilingual semantic retrieval with page-level evidence. Optional English generation is experimental.')
    with st.form('research_question'):
        question=st.text_input('Research question',placeholder='What risks are mentioned in the reports?',max_chars=500)
        generate=st.checkbox('Generate experimental English answer (additional model download)')
        submit=st.form_submit_button('Find evidence',type='primary')
    if submit and question.strip():
        for k in ['hits','answer','question_result']: st.session_state.pop(k,None)
        try:
            with st.spinner('Retrieving evidence…'):
                encoder=encoder_model()
                if 'index' not in st.session_state: st.session_state.index=build_index(rows,encoder)
                hits=search(rows,question,encoder,index=st.session_state.index)
                st.session_state.hits=hits; st.session_state.question_result=question
                if generate and hits: st.session_state.answer=summarize(question,hits,answer_model())
        except Exception as exc: st.error('Search or generation failed. Try evidence-only search.'); print(repr(exc))
    if 'hits' in st.session_state:
        st.markdown('**Question:**'); st.write(st.session_state.question_result)
        if 'answer' in st.session_state:
            st.info(st.session_state.answer); st.caption('Generated text may be incorrect. Verify every claim against the evidence.')
        for i,r in enumerate(st.session_state.hits,1):
            with st.expander(f'[{i}] {r["company"]} · page {r["page"]} · similarity {r["similarity"]:.2f}',expanded=True):
                st.write(r['text']); st.caption(r['source'])
        st.caption('Similarity ranks passages; it does not establish factual correctness or answerability.')
st.divider(); st.caption('Aeshah Alaklbi · Portfolio prototype · Research and education only; not investment advice.')

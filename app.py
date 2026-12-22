import streamlit as st
import pandas as pd
from engine import extract_pdf, analyze, search, summarize, metrics, store

st.set_page_config(page_title='Saudi Financial Intelligence', page_icon='📊', layout='wide')
st.markdown('''<style>.stApp {background:#f5f7fa;color:#14283d} [data-testid="stMetric"] {background:white;border:1px solid #dce5ec;padding:18px;border-radius:12px} h1,h2,h3 {color:#123b43}</style>''', unsafe_allow_html=True)
st.caption('RESEARCH WORKSPACE  /  SAUDI CAPITAL MARKETS')
st.title('Saudi Financial Intelligence')
st.write('Explore disclosures, compare financial language and retrieve evidence from source documents.')

@st.cache_resource
def sentiment_model(arabic=False):
    from transformers import pipeline
    model = 'cardiffnlp/twitter-xlm-roberta-base-sentiment' if arabic else 'ProsusAI/finbert'
    return pipeline('sentiment-analysis', model=model, tokenizer=model, device=-1)

@st.cache_resource
def encoder_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')

@st.cache_resource
def answer_model():
    from transformers import pipeline
    return pipeline('text2text-generation', model='google/flan-t5-base')

DEMO = [dict(company=c, source='Synthetic demonstration', page=1, text=t) for c,t in [
('Demo Energy','Revenue increased due to higher sales volumes. Net profit improved compared with the prior year.'),
('Demo Energy','Operating costs increased and management identified commodity price volatility as a key risk.'),
('Demo Bank','Net income rose as financing demand increased and credit losses declined.'),
('Demo Bank','The board scheduled its next ordinary meeting. No financial guidance was issued.'),
('Demo Telecom','Revenue declined as competition intensified. Management noted pressure on margins.'),
('Demo Telecom','The company expanded its network and reported improved customer retention.')]]
with st.sidebar:
    st.header('Document workspace')
    mode=st.radio('Data source',['Synthetic demo','Upload disclosures'])
    files=st.file_uploader('Text-based PDF reports',type='pdf',accept_multiple_files=True) if mode=='Upload disclosures' else []
    st.caption('Use public reports from Saudi Exchange or issuer investor-relations pages. Files are processed in the app session.')
    st.link_button('Saudi Exchange','https://www.saudiexchange.sa/')
    run=st.button('Analyze documents',type='primary')
    st.caption('First run downloads open models. CPU inference may take several minutes.')
if run:
    try:
        rows=DEMO if mode=='Synthetic demo' else [r for f in files for r in extract_pdf(f,f.name.rsplit('.',1)[0])]
        if not rows: st.warning('No readable text. Upload a text-based PDF; scanned reports require OCR.'); st.stop()
        if len(rows)>300: st.warning('Only the first 300 passages are analyzed in this prototype.'); rows=rows[:300]
        with st.spinner('Loading models and analyzing passages…'):
            import re
            def classify(text,**kwargs):
                return sentiment_model(bool(re.search(r'[\u0600-\u06ff]',text)))(text,**kwargs)
            df=analyze(rows,classify)
            df['label']=df['label'].str.lower()
            st.session_state['result']=(rows,df,mode)
    except Exception as e:
        import traceback
        traceback.print_exc()
        st.error(f'Analysis failed: {e}')
        st.exception(e)
if 'result' not in st.session_state:
    st.info('Select the synthetic demo or upload reports, then choose Analyze documents.')
    st.stop()
rows,df,used_mode=st.session_state['result']
if used_mode=='Synthetic demo': st.warning('DEMO DATA — fictional companies and statements, not real market information.')
a,b,c=st.columns(3)
a.metric('Documents / companies',df.company.nunique()); b.metric('Passages analyzed',len(df)); c.metric('Mean model confidence',f'{df.score.mean():.1%}')
t1,t2,t3=st.tabs(['Market language','Financial indicators','Ask the reports'])
with t1:
    st.subheader('Sentiment by company')
    st.bar_chart(pd.crosstab(df.company,df.label))
    st.dataframe(store(df),hide_index=True,use_container_width=True)
    st.dataframe(df[['company','page','label','score','text']],hide_index=True,use_container_width=True)
    st.download_button('Export analysis CSV',df.to_csv(index=False).encode('utf-8-sig'),'analysis.csv','text/csv')
    st.caption('Confidence is not accuracy or a forecast. Arabic uses a general multilingual sentiment model, not financial FinBERT.')
with t2:
    st.subheader('Evidence containing financial indicators')
    st.write('Keyword-based retrieval of relevant passages; figures are not automatically normalized or verified.')
    st.dataframe(metrics(rows),hide_index=True,use_container_width=True)
with t3:
    question=st.text_input('Ask a question / اطرح سؤالاً',placeholder='What risks are mentioned in the reports?')
    generate=st.checkbox('Generate an experimental English answer (downloads an additional model)')
    if st.button('Find evidence') and question.strip():
        try:
            with st.spinner('Searching documents…'):
                hits=search(rows,question,encoder_model())
                if generate: st.write(summarize(question,hits,answer_model())); st.caption('Generated answer may be incorrect; verify against the passages below.')
            for i,r in enumerate(hits,1):
                with st.expander(f"[{i}] {r['company']} · page {r['page']} · similarity {r['similarity']:.2f}",expanded=True):
                    st.write(r['text']); st.caption(r['source'])
        except Exception as e: st.error(f'Search failed: {e}')
st.divider(); st.caption('Aeshah Alaklbi • Portfolio prototype • Research and education only; not investment advice.')

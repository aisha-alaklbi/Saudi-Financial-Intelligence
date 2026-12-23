import re
import sqlite3
import pandas as pd
from pypdf import PdfReader
from langchain_core.runnables import RunnableLambda


def extract_pdf(file, company):
    rows=[]
    for page,obj in enumerate(PdfReader(file).pages,1):
        words=(obj.extract_text() or '').split()
        for start in range(0,len(words),160):
            chunk=' '.join(words[start:start+200])
            if chunk: rows.append(dict(company=company,source=file.name,page=page,text=chunk))
            if start+200>=len(words): break
    return rows


def analyze(rows,classifier):
    chain=RunnableLambda(lambda row:{**row,**classifier(row['text'],truncation=True)[0]})
    return pd.DataFrame(chain.batch(rows,config={'max_concurrency':1}))


def build_index(rows,encoder):
    import faiss
    vectors=encoder.encode([r['text'] for r in rows],normalize_embeddings=True,convert_to_numpy=True).astype('float32')
    index=faiss.IndexFlatIP(vectors.shape[1]); index.add(vectors)
    return index


def search(rows,question,encoder,k=4,index=None):
    if not rows or not question.strip(): return []
    if index is None: index=build_index(rows,encoder)
    query=encoder.encode([question],normalize_embeddings=True,convert_to_numpy=True).astype('float32')
    scores,ids=index.search(query,min(k,len(rows)))
    return [{**rows[int(i)],'similarity':float(s)} for i,s in zip(ids[0],scores[0]) if i>=0]


def summarize(question,evidence,generator):
    context='\n'.join(f'[{i+1}] {r["text"][:450]}' for i,r in enumerate(evidence[:2]))
    prompt=f'Answer using only evidence. If insufficient, say insufficient evidence. Cite evidence numbers.\nQuestion: {question}\nEvidence:\n{context}\nAnswer:'
    return generator(prompt,max_new_tokens=120,do_sample=False,truncation=True)[0]['generated_text']


def metrics(rows):
    pattern=re.compile(r'(?i)(revenue|net profit|net income|operating profit|total assets|الإيرادات|صافي الربح|إجمالي الأصول)')
    return pd.DataFrame([{**r,'indicator':', '.join(dict.fromkeys(pattern.findall(r['text'])))} for r in rows if pattern.search(r['text'])])


def store(df):
    with sqlite3.connect(':memory:') as db:
        df.to_sql('disclosures',db,index=False,if_exists='replace')
        return pd.read_sql_query('SELECT company,label,COUNT(*) AS passages,AVG(score) AS mean_confidence FROM disclosures GROUP BY company,label',db)

"""Model loading and evidence-only fallback for unavailable model hosting."""
import re
from collections import Counter
import streamlit as st

from indicators import normalize, topics

STOP = set("what which how does did do the a an are is in of about were was and for mentioned reported reports ما ماذا هل كيف عن في من ذكر ذكرت التقرير التقارير".split())


@st.cache_resource
def sentiment(arabic):
    from transformers import pipeline
    model = "cardiffnlp/twitter-xlm-roberta-base-sentiment" if arabic else "ProsusAI/finbert"
    return pipeline("sentiment-analysis", model=model, device=-1)


@st.cache_resource
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu")


def terms(text):
    return Counter(token for token in re.findall(r"[^\W_]+", normalize(text)) if token not in STOP)


def lexical_search(rows, question):
    query = terms(question)
    query_topics = topics(question)
    if not query and not query_topics:
        return []
    matches = []
    for row in rows:
        overlap = sum((query & terms(row["text"])).values())
        concept_overlap = len(query_topics & topics(row["text"]))
        denominator = sum(query.values()) + len(query_topics)
        if overlap or concept_overlap:
            matches.append({**row, "similarity": (overlap + concept_overlap) / denominator})
    return sorted(matches, key=lambda row: row["similarity"], reverse=True)[:4]


@st.cache_resource
def generator():
    from transformers import pipeline
    return pipeline("text2text-generation", model="google/flan-t5-base", device=-1)


def grounded_excerpt(question, hits, generate):
    """Accept a generated selection only if it is verbatim in the cited source."""
    evidence = "\n".join(f"[{i}] {r['text'][:450]}" for i, r in enumerate(hits[:2], 1))
    prompt = (
        "Select a complete sentence copied verbatim from the evidence that answers the question. "
        "Return only the sentence with its bracketed source number first. "
        f"If insufficient, return NONE.\nQuestion: {question}\nEvidence:\n{evidence}"
    )
    output = generate(prompt, max_new_tokens=100, do_sample=False, truncation=True)[0]["generated_text"]
    match = re.fullmatch(r"\[([12])\]\s+(.+)", output.strip())
    if match:
        number = int(match[1])
        quote = match[2].strip()
        if number <= len(hits) and len(quote.split()) >= 5 and quote in hits[number-1]["text"][:450]:
            return f"[{number}] {quote}"
    return None

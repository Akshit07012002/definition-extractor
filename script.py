# requirements: pip install pdfplumber spacy pandas thefuzz python-Levenshtein
# also: python -m spacy download en_core_web_sm

import re
import os
import pdfplumber
import pandas as pd
import spacy
from thefuzz import fuzz

nlp = spacy.load("en_core_web_sm")

# Get the directory where this script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_PATH = os.path.join(SCRIPT_DIR, "CSR_module.pdf")
OUTPUT_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_candidates.csv")

# Verify PDF file exists
if not os.path.exists(PDF_PATH):
    raise FileNotFoundError(f"PDF file not found at: {PDF_PATH}")
print(f"PDF file found at: {PDF_PATH}")

# 1) patterns for explicit definitions
PATTERNS = [
    r"['\"“](?P<term>[^'\"“»]+?)['\"“]\s+(?:means|refers to|shall mean|shall refer to|is defined as|is hereby defined as)\s+(?P<def>.+?)(?:[.;\n])",
    r"(?P<term>[A-Z][A-Za-z0-9 &\-\(\)\/]{1,60})\s*:\s*(?P<def>.+?)(?:[;\n])",  # Term: Definition
    r"(?P<term>[A-Z][A-Za-z0-9 &\-\(\)\/]{1,60})\s+means\s+(?P<def>.+?)(?:[.;\n])",
    r"\b(?P<term>[A-Za-z][A-Za-z0-9 \-']{1,60})\b\s+(?:is|are)\s+(?:hereinafter\s+referred\s+to\s+as|defined\s+as)\s+(?P<def>.+?)(?:[.;\n])",
    r"(?P<term>['\"“][^'\"“]+['\"“])\s+means\s+(?P<def>.+?)(?:[.;\n])"
]

def extract_text_by_page(pdf_path):
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            pages.append((i, text))
    return pages

def sentence_candidates_from_text(text):
    # simple split; optionally use spaCy sentence detection for robustness
    doc = nlp(text)
    return [(sent.text.strip(), sent.start_char, sent.end_char) for sent in doc.sents]

def match_patterns(sentence):
    results = []
    for pat in PATTERNS:
        for m in re.finditer(pat, sentence, flags=re.IGNORECASE|re.DOTALL):
            term = m.group("term").strip()
            definition = m.group("def").strip()
            results.append((term, definition, pat))
    return results

def heuristic_nlp_extract(sentence):
    # returns (term, def) if sentence looks definitional by dependency parsing
    doc = nlp(sentence)
    # find a quoted or capitalized noun phrase at start followed by 'means' or 'is'
    for token in doc:
        if token.lower_ in ("means","is","refers","includes","shall"):
            # look left for candidate term (proper nouns or quoted)
            left = doc[:token.i]
            if left:
                # pick last NP or token with capitals/quotes
                candidate = None
                for chunk in list(left.noun_chunks)[::-1]:
                    candidate = chunk.text.strip()
                    break
                if not candidate:
                    candidate = left.text.strip()
                # definition is remainder
                definition = doc[token.i+1:].text.strip()
                # simple filter
                if len(candidate) > 0 and len(definition) > 5:
                    return candidate, definition
    return None

def normalize_term(t):
    t = t.strip()
    t = t.strip('"\'“”‘’')
    t = re.sub(r'\s+', ' ', t)
    return t

pages = extract_text_by_page(PDF_PATH)
print(f"Processing {len(pages)} pages...")
candidates = []
for page_no, text in pages:
    if page_no % 50 == 0 or page_no == 1:
        print(f"Processing page {page_no}/{len(pages)}...")
    if not text: continue
    sents = sentence_candidates_from_text(text)
    for sent, _, _ in sents:
        # try regex patterns first
        matches = match_patterns(sent)
        if matches:
            for term, definition, pat in matches:
                candidates.append({
                    "term_raw": term,
                    "term": normalize_term(term),
                    "definition": definition,
                    "page": page_no,
                    "method": "regex",
                    "source_sentence": sent,
                    "confidence": 0.9
                })
            continue
        # then try NLP heuristic
        h = heuristic_nlp_extract(sent)
        if h:
            term, definition = h
            candidates.append({
                "term_raw": term,
                "term": normalize_term(term),
                "definition": definition,
                "page": page_no,
                "method": "nlp",
                "source_sentence": sent,
                "confidence": 0.6
            })

# Convert to DataFrame
df = pd.DataFrame(candidates)

# Simple de-dup: merge same term on exact lowercase
if not df.empty:
    df['term_key'] = df['term'].str.lower()
    df = df.sort_values(['term_key','confidence'], ascending=[True, False])
    df = df.drop_duplicates(['term_key','definition'], keep='first')
    # Add fuzzy grouping to identify near-duplicates (optional)
    # Save CSV for manual review
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\nSUCCESS: Wrote {len(df)} candidates to {OUTPUT_CSV}")
else:
    print("No candidates found. Try expanding patterns.")

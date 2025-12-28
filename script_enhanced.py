# Enhanced Definition Extraction Script for CSR & Social Governance PDF
# Requirements: pip install pdfplumber spacy pandas thefuzz python-Levenshtein openpyxl
# Also: python -m spacy download en_core_web_sm

import re
import os
import pdfplumber
import pandas as pd
import spacy
from thefuzz import fuzz
from collections import defaultdict

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("ERROR: spaCy model 'en_core_web_sm' not found.")
    print("Please run: python -m spacy download en_core_web_sm")
    exit(1)

# Configuration
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_PATH = os.path.join(SCRIPT_DIR, "CSR_module.pdf")
OUTPUT_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_candidates_refined.csv")
OUTPUT_EXCEL = os.path.join(SCRIPT_DIR, "extracted_definitions_candidates_refined.xlsx")
FINAL_OUTPUT_CSV = os.path.join(SCRIPT_DIR, "final_definitions_glossary_refined.csv")
FINAL_OUTPUT_EXCEL = os.path.join(SCRIPT_DIR, "final_definitions_glossary_refined.xlsx")

# Verify PDF file exists
if not os.path.exists(PDF_PATH):
    raise FileNotFoundError(f"PDF file not found at: {PDF_PATH}")
print(f"[OK] PDF file found at: {PDF_PATH}")

# ============================================================================
# ENHANCED REGEX PATTERNS FOR EXPLICIT DEFINITIONS
# ============================================================================

EXPLICIT_PATTERNS = [
    # Pattern 1: "Term" means/refers to definition
    r"['\"\"](?P<term>[^'\"\"]{2,80})['\"'']\s+(?:means|refers to|shall mean|shall refer to|is defined as|is hereby defined as)\s+(?P<def>.+?)(?=[.;\n]|$)",
    
    # Pattern 2: Term: definition (colon-separated)
    r"^(?P<term>[A-Z][A-Za-z0-9 &\-\(\)\/]{2,80})\s*:\s+(?P<def>.+?)(?=[;\n]|$)",
    
    # Pattern 3: Term means definition (without quotes)
    r"^(?P<term>[A-Z][A-Za-z0-9 &\-\(\)\/]{2,80})\s+means\s+(?P<def>.+?)(?=[.;\n]|$)",
    
    # Pattern 4: For the purposes of this Act, X means...
    r"(?:For the purposes? of (?:this|the) (?:Act|Rules?|Regulations?|Section|Chapter),?\s+)?['\"](?P<term>[^'\"\"]{2,80})['\"'']\s+(?:means|refers to|shall mean)\s+(?P<def>.+?)(?=[.;\n]|$)",
    
    # Pattern 5: X is defined as...
    r"['\"](?P<term>[^'\"\"]{2,80})['\"'']\s+is\s+(?:hereby\s+)?defined\s+as\s+(?P<def>.+?)(?=[.;\n]|$)",
    
    # Pattern 6: X shall mean...
    r"['\"](?P<term>[^'\"\"]{2,80})['\"'']\s+shall\s+mean\s+(?P<def>.+?)(?=[.;\n]|$)",
    
    # Pattern 7: In this Act, unless the context otherwise requires, "X" means...
    r"(?:In (?:this|the) (?:Act|Rules?|Regulations?),?\s+(?:unless the context otherwise requires,?\s+)?)?['\"](?P<term>[^'\"\"]{2,80})['\"'']\s+(?:means|refers to|shall mean)\s+(?P<def>.+?)(?=[.;\n]|$)",
]

# ============================================================================
# FILTERING RULES TO REDUCE FALSE POSITIVES
# ============================================================================

# Terms that are likely false positives (single letters, numbers, etc.)
FALSE_POSITIVE_PATTERNS = [
    r'^[a-z]$',  # Single lowercase letter
    r'^[A-Z]$',  # Single uppercase letter (unless it's a proper term)
    r'^\d+$',  # Pure numbers
    r'^\([a-z]\)$',  # Single letter in parentheses like "(a)"
    r'^\d+\.\d+\.\d+',  # Version numbers like "3.1.2"
    r'^[a-z]\/[a-z]',  # Simple patterns like "a/b"
    r'^\d+[\/\-]\w+',  # Case numbers like "863/Hyd/2014"
    r'^[\(\)]+$',  # Only parentheses
    r'^[^\w\s]+$',  # Only special characters
]

# Minimum length requirements
MIN_TERM_LENGTH = 2
MIN_DEFINITION_LENGTH = 10
MAX_TERM_LENGTH = 100

# ============================================================================
# TEXT EXTRACTION
# ============================================================================

def extract_text_by_page(pdf_path):
    """Extract text from PDF page by page, preserving page numbers."""
    pages = []
    print(f"\n[Extracting] Extracting text from PDF...")
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            pages.append((i, text))
            if i % 50 == 0 or i == 1:
                print(f"  Processed page {i}/{total_pages}...")
    print(f"[OK] Extracted text from {len(pages)} pages")
    return pages

# ============================================================================
# SENTENCE SEGMENTATION
# ============================================================================

def sentence_candidates_from_text(text):
    """Split text into sentences using spaCy."""
    doc = nlp(text)
    sentences = []
    for sent in doc.sents:
        text_clean = sent.text.strip()
        if len(text_clean) > 10:  # Filter very short fragments
            sentences.append((text_clean, sent.start_char, sent.end_char))
    return sentences

# ============================================================================
# EXPLICIT DEFINITION EXTRACTION (REGEX)
# ============================================================================

def match_explicit_patterns(sentence):
    """Extract definitions using explicit regex patterns."""
    results = []
    for pattern in EXPLICIT_PATTERNS:
        for match in re.finditer(pattern, sentence, flags=re.IGNORECASE | re.MULTILINE):
            term = match.group("term").strip()
            definition = match.group("def").strip()
            
            # Clean up definition (remove trailing punctuation issues)
            definition = re.sub(r'[.;]+$', '', definition).strip()
            
            if is_valid_definition(term, definition):
                results.append((term, definition, pattern, 0.9))
    return results

def is_valid_definition(term, definition):
    """Validate if a term-definition pair is likely a real definition."""
    # Check length requirements
    if len(term) < MIN_TERM_LENGTH or len(term) > MAX_TERM_LENGTH:
        return False
    if len(definition) < MIN_DEFINITION_LENGTH:
        return False
    
    # Check for false positive patterns
    for pattern in FALSE_POSITIVE_PATTERNS:
        if re.match(pattern, term, re.IGNORECASE):
            return False
    
    # Filter out common non-definition patterns
    if term.lower() in ['a', 'an', 'the', 'is', 'are', 'was', 'were']:
        return False
    
    # Definition should not be too short or just punctuation
    if re.match(r'^[^\w\s]+$', definition):
        return False
    
    return True

# ============================================================================
# IMPLICIT DEFINITION EXTRACTION (NLP HEURISTICS)
# ============================================================================

def heuristic_nlp_extract(sentence):
    """Extract implicit definitions using NLP heuristics."""
    doc = nlp(sentence)
    
    # Look for definitional structures
    # Pattern: [Term] is/means/refers to [Definition]
    for token in doc:
        if token.lower_ in ("means", "is", "refers", "includes", "shall"):
            # Check if this is a definitional structure
            left_context = doc[:token.i]
            right_context = doc[token.i+1:]
            
            if not left_context or not right_context:
                continue
            
            # Extract candidate term from left context
            term_candidate = None
            
            # Look for quoted terms first - simplified to avoid indentation issues
            text_str = left_context.text
            if '"' in text_str or "'" in text_str:
                # Simple quote extraction
                import re as re_module
                quote_match = re_module.search(r'["\']([^"\']+)["\']', text_str)
                if quote_match:
                    term_candidate = quote_match.group(1).strip()
            
            # If no quoted term, look for capitalized noun phrase
            if not term_candidate:
                # Find noun chunks in left context
                noun_chunks = list(left_context.noun_chunks)
                if noun_chunks:
                    # Take the last noun chunk that's capitalized
                    for chunk in reversed(noun_chunks):
                        if chunk.text[0].isupper() and len(chunk.text) >= MIN_TERM_LENGTH:
                            term_candidate = chunk.text.strip()
                            break
                
                # Fallback: take capitalized words from start
                if not term_candidate:
                    words = []
                    for t in left_context:
                        if t.text[0].isupper() or t.is_punct:
                            words.append(t.text)
                        else:
                            break
                    if words:
                        term_candidate = ' '.join(words).strip()
            
            # Extract definition from right context
            if term_candidate and len(right_context.text.strip()) >= MIN_DEFINITION_LENGTH:
                definition = right_context.text.strip()
                
                # Clean up definition
                definition = re.sub(r'[.;]+$', '', definition).strip()
                
                if is_valid_definition(term_candidate, definition):
                    # Lower confidence for NLP-extracted definitions
                    return term_candidate, definition, 0.6
    
    return None

# ============================================================================
# MULTI-SENTENCE DEFINITION HANDLING
# ============================================================================

def check_multi_sentence_definition(sentences, idx, term, definition):
    """Check if definition continues in next sentence(s)."""
    # Look ahead for continuation patterns
    continuation_patterns = [
        r'^(?:It|This|That|Such|The above|The said)',
        r'^(?:In addition|Furthermore|Moreover|Additionally)',
    ]
    
    extended_def = definition
    next_idx = idx + 1
    
    # Check up to 2 following sentences
    for i in range(min(2, len(sentences) - next_idx)):
        next_sent = sentences[next_idx + i][0]
        
        # Check if next sentence continues the definition
        is_continuation = False
        for pattern in continuation_patterns:
            if re.match(pattern, next_sent, re.IGNORECASE):
                is_continuation = True
                break
        
        # Also check if it's a list item or continuation
        if next_sent.strip().startswith(('(a)', '(b)', '(c)', '(i)', '(ii)', '-', '*')):
            is_continuation = True
        
        if is_continuation:
            extended_def += " " + next_sent
        else:
            break
    
    return extended_def

# ============================================================================
# TERM NORMALIZATION
# ============================================================================

def normalize_term(term):
    """Normalize term for deduplication."""
    # Remove surrounding quotes
    term = term.strip('"\'""''')
    # Normalize whitespace
    term = re.sub(r'\s+', ' ', term)
    # Remove leading/trailing punctuation
    term = term.strip('.,;:()[]{}')
    return term

# ============================================================================
# DEDUPLICATION WITH FUZZY MATCHING
# ============================================================================

def deduplicate_definitions(df, fuzzy_threshold=85):
    """Deduplicate definitions using exact and fuzzy matching."""
    if df.empty:
        return df
    
    print(f"\n[Deduplicating] Deduplicating {len(df)} candidates...")
    
    # Create normalized term key
    df['term_key'] = df['term'].str.lower().str.strip()
    
    # Sort by confidence (higher first) and definition length (longer first)
    df = df.sort_values(['confidence', 'definition'], 
                       ascending=[False, False], 
                       key=lambda x: x.str.len() if x.dtype == 'object' else x)
    
    # Exact duplicate removal
    initial_count = len(df)
    df = df.drop_duplicates(subset=['term_key', 'definition'], keep='first')
    exact_removed = initial_count - len(df)
    print(f"  Removed {exact_removed} exact duplicates")
    
    # Fuzzy matching for near-duplicates
    # Group by similar terms
    term_groups = defaultdict(list)
    processed_indices = set()
    
    for idx, row in df.iterrows():
        if idx in processed_indices:
            continue
        
        term_key = row['term_key']
        matched_group = None
        
        # Check against existing groups
        for group_term, group_indices in term_groups.items():
            similarity = fuzz.ratio(term_key, group_term)
            if similarity >= fuzzy_threshold:
                matched_group = group_term
                break
        
        if matched_group:
            term_groups[matched_group].append(idx)
        else:
            term_groups[term_key].append(idx)
        
        processed_indices.add(idx)
    
    # For each group, keep the best definition (highest confidence, longest)
    keep_indices = []
    fuzzy_removed = 0
    
    for group_term, indices in term_groups.items():
        if len(indices) > 1:
            # Multiple candidates for same/similar term
            group_df = df.loc[indices].sort_values(
                ['confidence', 'definition'], 
                ascending=[False, False],
                key=lambda x: x.str.len() if x.dtype == 'object' else x
            )
            # Keep the best one
            keep_indices.append(group_df.index[0])
            fuzzy_removed += len(indices) - 1
        else:
            keep_indices.append(indices[0])
    
    df_deduped = df.loc[keep_indices].copy()
    print(f"  Removed {fuzzy_removed} fuzzy duplicates")
    print(f"  Final count: {len(df_deduped)} unique definitions")
    
    return df_deduped

# ============================================================================
# MAIN EXTRACTION PIPELINE
# ============================================================================

def extract_definitions():
    """Main extraction pipeline."""
    print("\n" + "="*70)
    print("DEFINITION EXTRACTION PIPELINE")
    print("="*70)
    
    # Step 1: Extract text from PDF
    pages = extract_text_by_page(PDF_PATH)
    
    # Step 2: Extract definitions
    print(f"\n[Extracting] Extracting definition candidates...")
    candidates = []
    
    for page_no, text in pages:
        if not text or len(text.strip()) < 10:
            continue
        
        # Split into sentences
        sentences = sentence_candidates_from_text(text)
        
        for sent_idx, (sent, _, _) in enumerate(sentences):
            # Try explicit patterns first (higher confidence)
            regex_matches = match_explicit_patterns(sent)
            if regex_matches:
                for term, definition, pattern, confidence in regex_matches:
                    # Check for multi-sentence definitions
                    extended_def = check_multi_sentence_definition(
                        sentences, sent_idx, term, definition
                    )
                    
                    candidates.append({
                        "term_raw": term,
                        "term": normalize_term(term),
                        "definition": extended_def,
                        "page": page_no,
                        "method": "regex",
                        "source_sentence": sent[:200],  # Truncate for CSV
                        "confidence": confidence,
                        "pattern_used": pattern[:50]  # Truncate pattern
                    })
                continue  # Skip NLP if regex found something
            
            # Try NLP heuristics (lower confidence)
            nlp_result = heuristic_nlp_extract(sent)
            if nlp_result:
                term, definition, confidence = nlp_result
                
                # Check for multi-sentence definitions
                extended_def = check_multi_sentence_definition(
                    sentences, sent_idx, term, definition
                )
                
                candidates.append({
                    "term_raw": term,
                    "term": normalize_term(term),
                    "definition": extended_def,
                    "page": page_no,
                    "method": "nlp",
                    "source_sentence": sent[:200],
                    "confidence": confidence,
                    "pattern_used": "nlp_heuristic"
                })
        
        if page_no % 50 == 0:
            print(f"  Processed page {page_no}/{len(pages)}... ({len(candidates)} candidates so far)")
    
    print(f"[OK] Extracted {len(candidates)} definition candidates")
    
    # Step 3: Convert to DataFrame
    if not candidates:
        print("\n[WARNING] No definition candidates found. Check PDF format and patterns.")
        return None
    
    df = pd.DataFrame(candidates)
    
    # Step 4: Deduplication
    df_deduped = deduplicate_definitions(df, fuzzy_threshold=85)
    
    # Step 5: Sort by term (alphabetical) for final output
    df_deduped = df_deduped.sort_values('term', key=lambda x: x.str.lower())
    
    # Step 6: Reorder columns for better readability
    column_order = [
        'term', 'definition', 'page', 'method', 'confidence', 
        'term_raw', 'source_sentence', 'pattern_used'
    ]
    df_deduped = df_deduped[[col for col in column_order if col in df_deduped.columns]]
    
    # Step 7: Save to CSV and Excel
    print(f"\n[Saving] Saving results...")
    df_deduped.to_csv(OUTPUT_CSV, index=False, encoding='utf-8-sig')
    print(f"  [OK] Saved to CSV: {OUTPUT_CSV}")
    
    try:
        df_deduped.to_excel(OUTPUT_EXCEL, index=False, engine='openpyxl')
        print(f"  [OK] Saved to Excel: {OUTPUT_EXCEL}")
    except ImportError:
        print(f"  [WARNING] openpyxl not installed. Skipping Excel export.")
        print(f"     Install with: pip install openpyxl")
    
    # Summary statistics
    print(f"\n" + "="*70)
    print("EXTRACTION SUMMARY")
    print("="*70)
    print(f"Total candidates extracted: {len(candidates)}")
    print(f"After deduplication: {len(df_deduped)}")
    print(f"Regex-detected: {len(df_deduped[df_deduped['method'] == 'regex'])}")
    print(f"NLP-detected: {len(df_deduped[df_deduped['method'] == 'nlp'])}")
    print(f"Average confidence: {df_deduped['confidence'].mean():.2f}")
    print(f"\n[INFO] Review the CSV/Excel file and mark approved definitions.")
    print(f"   Then run the finalization script to create the glossary.")
    
    return df_deduped

# ============================================================================
# FINAL GLOSSARY GENERATION (for after manual review)
# ============================================================================

def create_final_glossary(reviewed_csv_path=None):
    """Create final alphabetically sorted glossary from reviewed CSV."""
    if reviewed_csv_path is None:
        reviewed_csv_path = OUTPUT_CSV
    
    if not os.path.exists(reviewed_csv_path):
        print(f"[WARNING] Review file not found: {reviewed_csv_path}")
        return
    
    df = pd.read_csv(reviewed_csv_path)
    
    # Filter approved definitions (if there's an 'approved' column)
    if 'approved' in df.columns:
        df = df[df['approved'].str.lower().isin(['yes', 'y', 'true', '1', 'x'])]
    elif 'status' in df.columns:
        df = df[df['status'].str.lower().isin(['approved', 'accept', 'keep'])]
    
    # Sort alphabetically by term
    df = df.sort_values('term', key=lambda x: x.str.lower())
    
    # Select final columns
    final_columns = ['term', 'definition', 'page']
    if 'reviewer_notes' in df.columns:
        final_columns.append('reviewer_notes')
    
    df_final = df[[col for col in final_columns if col in df.columns]]
    
    # Save final glossary
    df_final.to_csv(FINAL_OUTPUT_CSV, index=False, encoding='utf-8-sig')
    print(f"[OK] Final glossary saved to: {FINAL_OUTPUT_CSV}")
    
    try:
        df_final.to_excel(FINAL_OUTPUT_EXCEL, index=False, engine='openpyxl')
        print(f"[OK] Final glossary saved to: {FINAL_OUTPUT_EXCEL}")
    except ImportError:
        pass

# ============================================================================
# MAIN EXECUTION
# ============================================================================

if __name__ == "__main__":
    try:
        df_result = extract_definitions()
        if df_result is not None:
            print(f"\n[SUCCESS] Extraction complete! Review the output files.")
    except Exception as e:
        print(f"\n[ERROR] Error during extraction: {e}")
        import traceback
        traceback.print_exc()


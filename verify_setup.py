#!/usr/bin/env python
"""Quick verification script to check if all dependencies are installed."""

import sys

def check_import(module_name, package_name=None):
    """Check if a module can be imported."""
    if package_name is None:
        package_name = module_name
    try:
        __import__(module_name)
        print(f"[OK] {package_name}")
        return True
    except ImportError as e:
        print(f"[FAIL] {package_name} - {e}")
        return False

def main():
    print("Checking dependencies...\n")
    
    all_ok = True
    
    # Check Python packages
    all_ok &= check_import("pdfplumber")
    all_ok &= check_import("spacy")
    all_ok &= check_import("pandas")
    all_ok &= check_import("thefuzz", "thefuzz (fuzzywuzzy)")
    all_ok &= check_import("Levenshtein", "python-Levenshtein")
    all_ok &= check_import("openpyxl")
    all_ok &= check_import("streamlit")
    
    # Check spaCy model
    print("\nChecking spaCy language model...")
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        print("[OK] en_core_web_sm model loaded successfully")
    except OSError as e:
        print("[FAIL] en_core_web_sm model not found")
        print("  Run: python -m spacy download en_core_web_sm")
        all_ok = False
    
    print("\n" + "="*50)
    if all_ok:
        print("[SUCCESS] All dependencies are installed and working!")
        print("\nYou can now run: python script_enhanced.py")
        return 0
    else:
        print("[ERROR] Some dependencies are missing.")
        print("Run: pip install -r requirements.txt")
        return 1

if __name__ == "__main__":
    sys.exit(main())


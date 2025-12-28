# Review Helper Script for Definition Extraction
# Helps with manual review and finalization of extracted definitions

import pandas as pd
import os
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_candidates_refined.csv")
REVIEWED_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_reviewed_refined.csv")
FINAL_CSV = os.path.join(SCRIPT_DIR, "final_definitions_glossary_refined.csv")
FINAL_EXCEL = os.path.join(SCRIPT_DIR, "final_definitions_glossary_refined.xlsx")

def add_review_columns(df):
    """Add review columns to DataFrame if they don't exist."""
    if 'approved' not in df.columns:
        df['approved'] = ''
    if 'reviewer_notes' not in df.columns:
        df['reviewer_notes'] = ''
    if 'status' not in df.columns:
        df['status'] = ''  # 'approved', 'rejected', 'needs_review'
    return df

def load_candidates():
    """Load definition candidates for review."""
    if not os.path.exists(INPUT_CSV):
        print(f"❌ Input file not found: {INPUT_CSV}")
        print("   Please run script_enhanced.py first to extract definitions.")
        return None
    
    df = pd.read_csv(INPUT_CSV)
    df = add_review_columns(df)
    return df

def save_reviewed(df, output_path=None):
    """Save reviewed definitions."""
    if output_path is None:
        output_path = REVIEWED_CSV
    
    df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"✓ Saved reviewed definitions to: {output_path}")
    return output_path

def create_final_glossary(reviewed_df=None, reviewed_csv_path=None):
    """Create final alphabetically sorted glossary from reviewed definitions."""
    if reviewed_df is None:
        if reviewed_csv_path is None:
            reviewed_csv_path = REVIEWED_CSV
        
        if not os.path.exists(reviewed_csv_path):
            print(f"❌ Reviewed file not found: {reviewed_csv_path}")
            return None
        
        reviewed_df = pd.read_csv(reviewed_csv_path)
    
    # Filter approved definitions
    if 'approved' in reviewed_df.columns:
        # Check for various approval indicators
        approved_mask = reviewed_df['approved'].astype(str).str.lower().isin([
            'yes', 'y', 'true', '1', 'x', 'approved', 'keep'
        ])
        final_df = reviewed_df[approved_mask].copy()
    elif 'status' in reviewed_df.columns:
        approved_mask = reviewed_df['status'].astype(str).str.lower().isin([
            'approved', 'accept', 'keep'
        ])
        final_df = reviewed_df[approved_mask].copy()
    else:
        # If no review columns, assume all are approved
        print("⚠️  No review columns found. Including all definitions.")
        final_df = reviewed_df.copy()
    
    # Remove rejected entries
    if 'status' in final_df.columns:
        final_df = final_df[~final_df['status'].astype(str).str.lower().isin([
            'rejected', 'reject', 'no', 'delete'
        ])]
    
    # Sort alphabetically by term (case-insensitive)
    final_df = final_df.sort_values('term', key=lambda x: x.str.lower())
    
    # Select final columns for glossary
    final_columns = ['term', 'definition']
    
    # Add page number if available
    if 'page' in final_df.columns:
        final_columns.append('page')
    
    # Add reviewer notes if available and not empty
    if 'reviewer_notes' in final_df.columns:
        # Only include notes column if there are any notes
        if final_df['reviewer_notes'].notna().any():
            final_columns.append('reviewer_notes')
    
    final_df = final_df[[col for col in final_columns if col in final_df.columns]]
    
    # Save final glossary
    final_df.to_csv(FINAL_CSV, index=False, encoding='utf-8-sig')
    print(f"✓ Final glossary saved to: {FINAL_CSV}")
    print(f"  Total definitions: {len(final_df)}")
    
    # Save to Excel if openpyxl is available
    try:
        final_df.to_excel(FINAL_EXCEL, index=False, engine='openpyxl')
        print(f"✓ Final glossary saved to: {FINAL_EXCEL}")
    except ImportError:
        print("  ⚠️  openpyxl not installed. Excel export skipped.")
    except Exception as e:
        print(f"  ⚠️  Error saving Excel: {e}")
    
    return final_df

def show_statistics(df):
    """Show statistics about the definitions."""
    print("\n" + "="*70)
    print("DEFINITION STATISTICS")
    print("="*70)
    print(f"Total definitions: {len(df)}")
    
    if 'method' in df.columns:
        print(f"\nBy detection method:")
        print(df['method'].value_counts().to_string())
    
    if 'confidence' in df.columns:
        print(f"\nConfidence scores:")
        print(f"  Average: {df['confidence'].mean():.2f}")
        print(f"  Min: {df['confidence'].min():.2f}")
        print(f"  Max: {df['confidence'].max():.2f}")
    
    if 'approved' in df.columns:
        approved_count = df['approved'].astype(str).str.lower().isin([
            'yes', 'y', 'true', '1', 'x', 'approved', 'keep'
        ]).sum()
        print(f"\nReview status:")
        print(f"  Approved: {approved_count}")
        print(f"  Pending: {len(df) - approved_count}")
    
    print("="*70)

def interactive_review():
    """Interactive review mode (basic command-line interface)."""
    df = load_candidates()
    if df is None:
        return
    
    print("\n" + "="*70)
    print("INTERACTIVE REVIEW MODE")
    print("="*70)
    print(f"Total definitions to review: {len(df)}")
    print("\nCommands:")
    print("  'q' or 'quit' - Save and exit")
    print("  's' or 'skip' - Skip current definition")
    print("  'y' or 'yes' - Approve current definition")
    print("  'n' or 'no' - Reject current definition")
    print("  'stats' - Show statistics")
    print("  'save' - Save progress")
    print("="*70)
    
    for idx, row in df.iterrows():
        if pd.notna(row.get('approved')) and str(row.get('approved', '')).lower() in ['yes', 'y', 'true', '1', 'x']:
            continue  # Skip already approved
        
        print(f"\n[{idx+1}/{len(df)}]")
        print(f"Term: {row['term']}")
        print(f"Definition: {row['definition'][:200]}...")
        print(f"Page: {row.get('page', 'N/A')} | Method: {row.get('method', 'N/A')} | Confidence: {row.get('confidence', 'N/A')}")
        
        while True:
            response = input("\nApprove? (y/n/skip/q/stats/save): ").strip().lower()
            
            if response in ['q', 'quit']:
                save_reviewed(df)
                print("\nReview saved. Exiting.")
                return
            elif response in ['s', 'skip']:
                break
            elif response in ['y', 'yes']:
                df.at[idx, 'approved'] = 'yes'
                df.at[idx, 'status'] = 'approved'
                break
            elif response in ['n', 'no']:
                df.at[idx, 'approved'] = 'no'
                df.at[idx, 'status'] = 'rejected'
                break
            elif response == 'stats':
                show_statistics(df)
            elif response == 'save':
                save_reviewed(df)
                print("Progress saved.")
            else:
                print("Invalid command. Try again.")
    
    save_reviewed(df)
    print("\n✅ Review complete!")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'finalize':
        # Create final glossary from reviewed CSV
        print("Creating final glossary...")
        create_final_glossary()
    elif len(sys.argv) > 1 and sys.argv[1] == 'stats':
        # Show statistics
        df = load_candidates()
        if df is not None:
            show_statistics(df)
    elif len(sys.argv) > 1 and sys.argv[1] == 'review':
        # Interactive review
        interactive_review()
    else:
        print("Review Helper Script")
        print("\nUsage:")
        print("  python review_helper.py review      - Interactive review mode")
        print("  python review_helper.py finalize    - Create final glossary from reviewed CSV")
        print("  python review_helper.py stats       - Show statistics")
        print("\nFor manual review:")
        print("  1. Open extracted_definitions_candidates_refined.csv in Excel")
        print("  2. Add 'approved' column and mark 'yes' for approved definitions")
        print("  3. Run: python review_helper.py finalize")


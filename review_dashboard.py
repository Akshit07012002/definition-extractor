# Streamlit Review Dashboard for Definition Extraction
# Optional GUI for reviewing extracted definitions
# Run with: streamlit run review_dashboard.py

import streamlit as st
import pandas as pd
import os
from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="Definition Review Dashboard",
    page_icon="📚",
    layout="wide"
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_candidates_refined.csv")
REVIEWED_CSV = os.path.join(SCRIPT_DIR, "extracted_definitions_reviewed_refined.csv")

@st.cache_data
def load_data():
    """Load definition candidates."""
    if not os.path.exists(INPUT_CSV):
        return None
    df = pd.read_csv(INPUT_CSV)
    
    # Add review columns if they don't exist
    if 'approved' not in df.columns:
        df['approved'] = ''
    if 'reviewer_notes' not in df.columns:
        df['reviewer_notes'] = ''
    if 'status' not in df.columns:
        df['status'] = ''
    
    return df

def save_data(df):
    """Save reviewed data."""
    df.to_csv(REVIEWED_CSV, index=False, encoding='utf-8-sig')
    st.success(f"✅ Progress saved to {REVIEWED_CSV}")

def main():
    st.title("📚 Definition Extraction Review Dashboard")
    st.markdown("Review and approve extracted definitions from CSR & Social Governance PDF")
    
    # Load data
    df = load_data()
    
    if df is None:
        st.error(f"❌ Input file not found: {INPUT_CSV}")
        st.info("Please run `script_enhanced.py` first to extract definitions.")
        return
    
    # Sidebar filters
    st.sidebar.header("Filters")
    
    # Filter by method
    methods = ['All'] + list(df['method'].unique()) if 'method' in df.columns else ['All']
    selected_method = st.sidebar.selectbox("Detection Method", methods)
    
    # Filter by confidence
    if 'confidence' in df.columns:
        min_confidence = st.sidebar.slider(
            "Minimum Confidence", 
            min_value=0.0, 
            max_value=1.0, 
            value=0.0,
            step=0.1
        )
    else:
        min_confidence = 0.0
    
    # Filter by approval status
    approval_filter = st.sidebar.selectbox(
        "Approval Status",
        ['All', 'Approved', 'Rejected', 'Pending']
    )
    
    # Apply filters
    filtered_df = df.copy()
    
    if selected_method != 'All' and 'method' in filtered_df.columns:
        filtered_df = filtered_df[filtered_df['method'] == selected_method]
    
    if 'confidence' in filtered_df.columns:
        filtered_df = filtered_df[filtered_df['confidence'] >= min_confidence]
    
    if approval_filter == 'Approved':
        filtered_df = filtered_df[filtered_df['approved'].astype(str).str.lower().isin(['yes', 'y', 'true', '1', 'x', 'approved'])]
    elif approval_filter == 'Rejected':
        filtered_df = filtered_df[filtered_df['approved'].astype(str).str.lower().isin(['no', 'n', 'false', '0', 'rejected'])]
    elif approval_filter == 'Pending':
        filtered_df = filtered_df[filtered_df['approved'].astype(str).str.strip() == '']
    
    # Statistics
    col1, col2, col3, col4 = st.columns(4)
    
    total = len(df)
    approved = len(df[df['approved'].astype(str).str.lower().isin(['yes', 'y', 'true', '1', 'x', 'approved'])])
    rejected = len(df[df['approved'].astype(str).str.lower().isin(['no', 'n', 'false', '0', 'rejected'])])
    pending = total - approved - rejected
    
    col1.metric("Total", total)
    col2.metric("Approved", approved, f"{approved/total*100:.1f}%")
    col3.metric("Rejected", rejected, f"{rejected/total*100:.1f}%")
    col4.metric("Pending", pending, f"{pending/total*100:.1f}%")
    
    st.markdown("---")
    
    # Search
    search_term = st.text_input("🔍 Search terms or definitions", "")
    if search_term:
        mask = (
            filtered_df['term'].str.contains(search_term, case=False, na=False) |
            filtered_df['definition'].str.contains(search_term, case=False, na=False)
        )
        filtered_df = filtered_df[mask]
    
    st.write(f"Showing {len(filtered_df)} of {len(df)} definitions")
    
    # Review interface
    st.subheader("Review Definitions")
    
    # Pagination
    items_per_page = st.sidebar.selectbox("Items per page", [10, 25, 50, 100], index=1)
    
    if len(filtered_df) == 0:
        st.info("No definitions match the current filters.")
        return
    
    # Get current page
    total_pages = (len(filtered_df) - 1) // items_per_page + 1
    page = st.sidebar.number_input("Page", min_value=1, max_value=total_pages, value=1)
    
    start_idx = (page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    page_df = filtered_df.iloc[start_idx:end_idx].copy()
    
    # Review each definition
    for idx, row in page_df.iterrows():
        with st.expander(f"**{row['term']}** (Page {row.get('page', 'N/A')}, {row.get('method', 'N/A')}, Confidence: {row.get('confidence', 'N/A')})"):
            st.write("**Definition:**")
            st.write(row['definition'])
            
            if 'source_sentence' in row and pd.notna(row['source_sentence']):
                st.write("**Source:**")
                st.caption(row['source_sentence'][:300])
            
            col1, col2, col3 = st.columns([1, 1, 2])
            
            with col1:
                if st.button("✅ Approve", key=f"approve_{idx}"):
                    df.at[idx, 'approved'] = 'yes'
                    df.at[idx, 'status'] = 'approved'
                    save_data(df)
                    st.rerun()
            
            with col2:
                if st.button("❌ Reject", key=f"reject_{idx}"):
                    df.at[idx, 'approved'] = 'no'
                    df.at[idx, 'status'] = 'rejected'
                    save_data(df)
                    st.rerun()
            
            with col3:
                notes_key = f"notes_{idx}"
                if notes_key not in st.session_state:
                    st.session_state[notes_key] = str(row.get('reviewer_notes', ''))
                
                notes = st.text_input(
                    "Notes",
                    value=st.session_state[notes_key],
                    key=notes_key
                )
                
                if notes != str(row.get('reviewer_notes', '')):
                    df.at[idx, 'reviewer_notes'] = notes
                    save_data(df)
    
    # Save button
    if st.button("💾 Save All Changes", type="primary"):
        save_data(df)
    
    # Download reviewed data
    st.markdown("---")
    st.subheader("Export")
    
    col1, col2 = st.columns(2)
    
    with col1:
        csv = df.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 Download Reviewed CSV",
            data=csv,
            file_name="extracted_definitions_reviewed_refined.csv",
            mime="text/csv"
        )
    
    with col2:
        # Create final glossary
        approved_df = df[df['approved'].astype(str).str.lower().isin(['yes', 'y', 'true', '1', 'x', 'approved'])]
        if len(approved_df) > 0:
            final_df = approved_df[['term', 'definition', 'page']].sort_values('term', key=lambda x: x.str.lower())
            final_csv = final_df.to_csv(index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 Download Final Glossary (CSV)",
                data=final_csv,
                file_name="final_definitions_glossary_refined.csv",
                mime="text/csv"
            )

if __name__ == "__main__":
    main()


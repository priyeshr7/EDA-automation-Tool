"""
EDA Local - Main Application Entry Point
A Streamlit web application for automated exploratory data analysis.
"""

import streamlit as st
from eda_local.views import preprocessing, analysis, requirements, statistics
from eda_local.core.session_manager import SessionStateManager

# Configure Streamlit page
st.set_page_config(
    page_title="EDA Local",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

def main():
    """Main application function with navigation."""

    # Initialize session state
    SessionStateManager.initialize_state()

    # Sidebar navigation
    st.sidebar.title("📊 EDA Local")
    st.sidebar.markdown("---")

    # Navigation menu
    page = st.sidebar.selectbox(
        "Navigate to:",
        ["🔧 Preprocessing", "📈 Analysis", "📊 Statistics", "📋 Requirements"],
        key="navigation"
    )

    # Display data status in sidebar
    if SessionStateManager.is_data_loaded():
        st.sidebar.success("✅ Data loaded")
        dataset = SessionStateManager.get_data("dataset")
        if dataset:
            st.sidebar.info(f"Dataset: {dataset.name}")
            if "scan_rows" in dataset.metadata:
                st.sidebar.info(f"Sample of {len(dataset.data):,} from {dataset.metadata['scan_rows']:,} rows")
            else:
                st.sidebar.info(f"Shape: {dataset.data.shape}")
    else:
        st.sidebar.warning("⚠️ No data loaded")

    st.sidebar.markdown("---")

    # Route to appropriate page
    if page == "🔧 Preprocessing":
        preprocessing.show()
    elif page == "📈 Analysis":
        analysis.show()
    elif page == "📊 Statistics":
        statistics.show()
    elif page == "📋 Requirements":
        requirements.show()

if __name__ == "__main__":
    main()

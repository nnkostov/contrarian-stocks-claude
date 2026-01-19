"""Main Streamlit app for Contrarian Screener."""

import streamlit as st


def main() -> None:
    """Run the Streamlit app."""
    import subprocess
    import sys

    # Launch streamlit with this file
    subprocess.run([sys.executable, "-m", "streamlit", "run", __file__])


# Page config must be first Streamlit command
st.set_page_config(
    page_title="Contrarian Screener",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for better styling
st.markdown(
    """
    <style>
    .stMetric {
        background-color: #f0f2f6;
        padding: 10px;
        border-radius: 5px;
    }
    .signal-long {
        color: #28a745;
        font-weight: bold;
    }
    .signal-short {
        color: #dc3545;
        font-weight: bold;
    }
    .signal-watch {
        color: #ffc107;
        font-weight: bold;
    }
    .signal-neutral {
        color: #6c757d;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Sidebar navigation
st.sidebar.title("📊 Contrarian Screener")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigate",
    ["🔍 Stock Analyzer", "📋 Universe Screener"],
    label_visibility="collapsed",
)

st.sidebar.markdown("---")
st.sidebar.caption("v0.1.0 | Data: Yahoo Finance")

# Route to appropriate page
if page == "🔍 Stock Analyzer":
    from contrarian.web.pages.analyzer import render_analyzer_page

    render_analyzer_page()
elif page == "📋 Universe Screener":
    from contrarian.web.pages.screener import render_screener_page

    render_screener_page()


if __name__ == "__main__":
    # When run directly, this file is the streamlit app
    pass

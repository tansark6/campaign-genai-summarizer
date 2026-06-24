"""
app.py
-------
Phase 5: the Streamlit app tying Phases 1-4 together into one tool.

Upload a campaign CSV (or use the bundled example), confirm the
column mapping, click Generate Report, and get an AI-written
executive summary - automatically cross-checked against the
verified source numbers before being shown to you.
"""

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from utils.data_processing import suggest_column_mapping, compute_verified_metrics
from utils.llm_summary import build_prompt, generate_summary
from utils.validation import validate_summary

# Bridge Streamlit Cloud's secrets manager to the environment variable
# generate_summary() already knows how to read - this keeps that
# function working unchanged both locally (.env) and once deployed
# (Phase 6), without needing two versions of the same logic.
if "GEMINI_API_KEY" not in os.environ:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass  # no secrets.toml present locally - fine, .env handles it instead

st.set_page_config(page_title="Campaign Reporting Summarizer", layout="centered")
st.title("Campaign Reporting Summarizer")
st.caption(
    "Upload your campaign performance data, or try the example below, and "
    "get an AI-written executive summary - automatically cross-checked "
    "against the verified source numbers."
)

# ----------------------------------------------------------------
# DATA SOURCE: uploaded file, or the bundled example dataset
# ----------------------------------------------------------------
uploaded_file = st.file_uploader("Upload a campaign CSV (optional)", type=["csv"])

sample_path = Path(__file__).resolve().parent / "data" / "sample" / "channel_cac_summary.csv"

if uploaded_file is not None:
    df = pd.read_csv(uploaded_file)
    st.success(f"Loaded {len(df)} rows from your uploaded file.")
else:
    df = pd.read_csv(sample_path)
    st.info("No file uploaded - using the example campaign dataset below. Upload your own CSV above to try it on different data.")

st.dataframe(df.head())

# ----------------------------------------------------------------
# COLUMN MAPPING - auto-suggested, always user-overridable
# ----------------------------------------------------------------
suggested = suggest_column_mapping(df)
columns = df.columns.tolist()

st.subheader("Confirm column mapping")
col1, col2, col3 = st.columns(3)

with col1:
    category_col = st.selectbox(
        "Category column",
        options=columns,
        index=columns.index(suggested["category_col"]) if suggested["category_col"] in columns else 0,
        help="The column identifying each channel/campaign/group",
    )
with col2:
    value_col = st.selectbox(
        "Value column",
        options=columns,
        index=columns.index(suggested["value_col"]) if suggested["value_col"] in columns else 0,
        help="The revenue/value/CLV metric to analyze",
    )
with col3:
    cost_options = ["(none)"] + columns
    default_cost_index = cost_options.index(suggested["cost_col"]) if suggested["cost_col"] in cost_options else 0
    cost_col_selection = st.selectbox(
        "Cost column (optional)",
        options=cost_options,
        index=default_cost_index,
        help="Enables the value:cost ratio - skip if you don't have cost data",
    )
    cost_col = None if cost_col_selection == "(none)" else cost_col_selection

# ----------------------------------------------------------------
# GENERATE REPORT
# ----------------------------------------------------------------
if st.button("Generate Report", type="primary"):
    with st.spinner("Computing verified metrics..."):
        metrics = compute_verified_metrics(df, category_col, value_col, cost_col)

    if metrics["rows_dropped_missing_category"] > 0:
        st.info(
            f"Note: {metrics['rows_dropped_missing_category']} row(s) were excluded "
            "because they had a missing category value."
        )

    with st.spinner("Generating AI summary..."):
        prompt = build_prompt(metrics)
        try:
            summary = generate_summary(prompt)
        except ValueError as e:
            st.error(str(e))
            st.stop()
        except Exception as e:
            st.error(f"Something went wrong calling the AI: {e}")
            st.stop()

    validation_result = validate_summary(summary, metrics)

    st.subheader("Executive Summary")
    st.markdown(summary.replace("$", "\\$"))

    if validation_result["all_numbers_verified"]:
        st.success("All numbers in this summary were verified against the source data.")
    else:
        st.warning(
            "Some numbers in this summary could not be automatically verified "
            f"against the source data: {validation_result['unverified_numbers']}. "
            "Please review before sharing."
        )

    st.subheader("Performance by category")
    chart_df = pd.DataFrame(metrics["summary_table"]).set_index("category")
    st.bar_chart(chart_df["avg_value"])

    with st.expander("View the exact prompt sent to the AI"):
        st.text(prompt)
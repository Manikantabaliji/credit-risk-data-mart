"""Interactive version of the report. Run: streamlit run dashboard/app.py"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reports import charts as c  # noqa: E402

st.set_page_config(page_title="Card Portfolio Credit Risk", layout="wide")


@st.cache_data
def data():
    return c.load()


d = data()
st.title("Card portfolio credit risk")
st.caption("Taiwanese bank card portfolio, Apr to Sep 2005. DuckDB + dbt + scikit-learn.")

cols = st.columns(6)
for col, (k, v) in zip(cols, c.kpis(d)):
    col.metric(k, v)

tab1, tab2, tab3, tab4 = st.tabs(["Portfolio", "Segments", "PD model", "Expected loss"])
with tab1:
    a, b = st.columns(2)
    a.plotly_chart(c.fig_arrears_trend(d), width="stretch")
    b.plotly_chart(c.fig_roll_matrix(d), width="stretch")
    st.dataframe(d["monthly"], hide_index=True)
with tab2:
    dims = {
        "Current repayment status": "latest_repay_status", "Utilization": "utilization_band",
        "Credit limit": "limit_band", "Age": "age_band", "Education": "education",
    }
    choice = st.selectbox("Segment by", list(dims))
    st.plotly_chart(c.fig_segment(d, dims[choice], f"Default rate by {choice.lower()}"),
                    width="stretch")
with tab3:
    st.dataframe(d["metrics"], hide_index=True)
    st.caption("Holdout validation (20% of accounts never seen in training)")
    st.dataframe(d["validation"], hide_index=True)
    a, b = st.columns(2)
    a.plotly_chart(c.fig_gains(d), width="stretch")
    b.plotly_chart(c.fig_calibration(d), width="stretch")
    st.subheader("Logistic baseline: strongest effects")
    st.caption("Coefficients on standardized features. Correlated features (e.g. payment ratio "
               "and repayment status) can take unintuitive signs; check univariate rates in Segments.")
    st.dataframe(d["effects"].head(10), hide_index=True)
with tab4:
    st.plotly_chart(c.fig_el_by_grade(d), width="stretch")
    grades = st.multiselect("Risk grades", list("ABCDE"), default=["D", "E"])
    n = st.slider("Accounts on the watchlist", 10, 200, 25)
    el = d["el"][d["el"].risk_grade.isin(grades)]
    st.dataframe(c.watchlist({"el": el}, n), hide_index=True)

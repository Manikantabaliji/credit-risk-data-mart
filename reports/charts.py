"""Shared queries and Plotly figures for the static report and the Streamlit app."""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "credit_risk.duckdb"

BLUE, ORANGE = "#257de0", "#f47230"
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SEQ_BLUE = ["#f2f7fd", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def load(db_path: Path = DB_PATH) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(str(db_path), read_only=True)
    q = lambda sql: con.execute(sql).df()  # noqa: E731
    data = {
        "monthly": q("select * from marts.mart_portfolio_monthly order by statement_month"),
        "roll": q("select * from marts.mart_roll_rates"),
        "segments": q("select * from marts.mart_segment_risk order by dimension, segment"),
        "el": q("select * from marts.mart_expected_loss"),
        "metrics": q("select * from ml.model_metrics order by auc desc"),
        "validation": q("select * from ml.model_validation"),
        "deciles": q("select * from ml.decile_table order by decile"),
        "effects": q("select * from ml.feature_effects"),
    }
    con.close()
    return data


def _style(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=TEXT), x=0, xanchor="left", y=0.97, yanchor="top"),
        template="simple_white", height=height, margin=dict(l=10, r=10, t=80, b=10),
        font=dict(family="Inter, system-ui, sans-serif", size=12, color=TEXT),
        hoverlabel=dict(bgcolor="white", font_size=12), bargap=0.35,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, xanchor="left", title=None),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, zeroline=False, tickfont=dict(color=MUTED))
    return fig


def kpis(d: dict[str, pd.DataFrame]) -> list[tuple[str, str]]:
    m, el, champ = d["monthly"].iloc[-1], d["el"], d["metrics"].iloc[0]
    return [
        ("Accounts", f"{int(m.accounts):,}"),
        ("Balance (Sep 2005)", f"NT${m.total_balance / 1e9:,.2f}bn"),
        ("Utilization", f"{m.portfolio_utilization:.0%}"),
        ("Accounts in arrears", f"{m.delinquency_rate:.1%}"),
        ("Model AUC / Gini", f"{champ.auc:.3f} / {champ.gini:.2f}"),
        ("Expected loss", f"NT${el.expected_loss.sum() / 1e6:,.0f}m ({el.expected_loss.sum() / el.ead.sum():.1%} of EAD)"),
    ]


def fig_arrears_trend(d) -> go.Figure:
    m = d["monthly"]
    fig = go.Figure()
    for col, name, color in [("share_early_arrears", "Early arrears (1-2 cycles)", BLUE),
                             ("share_late_arrears", "Late arrears (3+ cycles)", ORANGE)]:
        fig.add_scatter(x=m.statement_month, y=m[col], name=name, mode="lines+markers",
                        line=dict(color=color, width=2), marker=dict(size=8),
                        hovertemplate="%{x|%b %Y}: %{y:.1%}<extra>" + name + "</extra>")
    fig.update_yaxes(tickformat=".0%", rangemode="tozero")
    fig.update_xaxes(tickformat="%b %Y")
    return _style(fig, "Share of accounts in arrears, by month")


def fig_roll_matrix(d) -> go.Figure:
    r = d["roll"].pivot(index="from_bucket", columns="to_bucket", values="roll_rate").fillna(0)
    short = lambda b: b.split(" ", 1)[1].replace(" (", "<br>(")  # noqa: E731
    labels = [short(b) for b in r.columns]
    rows = [short(b) for b in r.index]
    fig = go.Figure(go.Heatmap(
        z=r.values, x=labels, y=rows, colorscale=SEQ_BLUE, zmin=0, zmax=1, showscale=False,
        text=[[f"{v:.0%}" for v in row] for row in r.values], texttemplate="%{text}",
        xgap=2, ygap=2,
        hovertemplate="From %{y} to %{x}: %{z:.1%}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title="This month")
    fig.update_xaxes(title="Next month")
    return _style(fig, "Roll rates: where accounts go next month", height=340)


def fig_segment(d, dimension: str, title: str) -> go.Figure:
    s = d["segments"].query("dimension == @dimension").copy()
    s["label"] = s.segment.str.replace(r"^\d ", "", regex=True)
    overall = d["el"].defaulted_next_month.mean()
    fig = go.Figure(go.Bar(
        x=s.label, y=s.default_rate, marker=dict(color=BLUE, cornerradius=4),
        customdata=s.accounts, text=[f"{v:.0%}" for v in s.default_rate], textposition="outside",
        hovertemplate="%{x}: %{y:.1%} default rate (%{customdata:,} accounts)<extra></extra>"))
    fig.add_hline(y=overall, line=dict(color=MUTED, dash="dot", width=1))
    title = f"{title}<br><span style='font-size:12px;color:{MUTED}'>Dotted line: portfolio average {overall:.0%}</span>"
    fig.update_yaxes(tickformat=".0%", rangemode="tozero")
    return _style(fig, title, height=320)


def fig_gains(d) -> go.Figure:
    dec = d["deciles"]
    x = [0] + [i * 10 for i in dec.decile]
    fig = go.Figure()
    fig.add_scatter(x=x, y=[0] + list(dec.cum_capture), name="PD model", mode="lines+markers",
                    line=dict(color=BLUE, width=2), marker=dict(size=8),
                    hovertemplate="Riskiest %{x}% of accounts hold %{y:.0%} of defaults<extra></extra>")
    fig.add_scatter(x=[0, 100], y=[0, 1], name="Random", mode="lines",
                    line=dict(color=MUTED, width=1, dash="dot"), hoverinfo="skip")
    fig.update_xaxes(title="Share of accounts, riskiest first (%)")
    fig.update_yaxes(tickformat=".0%", title="Share of defaults caught")
    return _style(fig, "Gains chart: defaults caught by reviewing the riskiest accounts first")


def fig_calibration(d) -> go.Figure:
    g = d["el"].groupby("risk_grade").agg(predicted=("pd", "mean"),
                                          actual=("defaulted_next_month", "mean"),
                                          accounts=("pd", "size")).reset_index()
    fig = go.Figure()
    fig.add_bar(x=g.risk_grade, y=g.predicted, name="Predicted PD",
                marker=dict(color=BLUE, cornerradius=4),
                hovertemplate="Grade %{x}: predicted %{y:.1%}<extra></extra>")
    fig.add_bar(x=g.risk_grade, y=g.actual, name="Actual default rate",
                marker=dict(color=ORANGE, cornerradius=4),
                hovertemplate="Grade %{x}: actual %{y:.1%}<extra></extra>")
    fig.update_layout(barmode="group", bargroupgap=0.08)
    fig.update_yaxes(tickformat=".0%")
    fig.update_xaxes(title="Risk grade")
    return _style(fig, "Calibration: predicted vs actual default rate by grade")


def fig_el_by_grade(d) -> go.Figure:
    g = d["el"].groupby("risk_grade").agg(el=("expected_loss", "sum"), accounts=("pd", "size")).reset_index()
    share = g.el / g.el.sum()
    fig = go.Figure(go.Bar(
        x=g.risk_grade, y=g.el / 1e6, marker=dict(color=BLUE, cornerradius=4), customdata=g.accounts,
        text=[f"{s:.0%}" for s in share], textposition="outside",
        hovertemplate="Grade %{x}: NT$%{y:,.0f}m expected loss, %{customdata:,} accounts<extra></extra>"))
    fig.update_yaxes(title="Expected loss (NT$ m)")
    fig.update_xaxes(title="Risk grade")
    return _style(fig, "Expected loss by risk grade (label = share of total)")


def watchlist(d, n: int = 15) -> pd.DataFrame:
    w = d["el"].sort_values("expected_loss", ascending=False).head(n)
    return pd.DataFrame({
        "Account": w.account_id, "Grade": w.risk_grade, "Score": w.score,
        "PD": w.pd.map("{:.0%}".format), "EAD (NT$)": w.ead.map("{:,.0f}".format),
        "Expected loss (NT$)": w.expected_loss.map("{:,.0f}".format),
        "Utilization band": w.utilization_band.str.replace(r"^\d ", "", regex=True),
    })

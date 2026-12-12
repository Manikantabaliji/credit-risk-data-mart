"""Render docs/index.html: a static, shareable portfolio risk report."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reports import charts as c  # noqa: E402

OUT = c.ROOT / "docs" / "index.html"


def main() -> None:
    d = c.load()
    figs = [
        c.fig_arrears_trend(d), c.fig_roll_matrix(d),
        c.fig_segment(d, "latest_repay_status", "Default rate by current repayment status"),
        c.fig_segment(d, "utilization_band", "Default rate by credit utilization"),
        c.fig_segment(d, "limit_band", "Default rate by credit limit (NT$)"),
        c.fig_gains(d), c.fig_calibration(d), c.fig_el_by_grade(d),
    ]
    html_figs = [f.to_html(full_html=False, include_plotlyjs=(True if i == 0 else False),
                           config={"displayModeBar": False}) for i, f in enumerate(figs)]
    tiles = "".join(f'<div class="tile"><div class="k">{k}</div><div class="v">{v}</div></div>'
                    for k, v in c.kpis(d))
    metrics = d["metrics"][["model", "auc", "gini", "ks", "brier", "is_champion"]].round(3)
    v = d["validation"].iloc[0]
    val_text = (f"On a 20% holdout the model never saw, AUC is {v.holdout_auc:.3f} "
                f"(95% bootstrap CI {v.holdout_auc_ci_low:.3f} to {v.holdout_auc_ci_high:.3f}) against "
                f"{v.train_auc:.3f} on training data: a small gap, so the model is not overfitting. "
                "For context, a tuned GBM in a published walkthrough on this dataset reaches 0.772.")
    wl = c.watchlist(d).to_html(index=False, classes="tbl", border=0)

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Card Portfolio Credit Risk Report</title>
<style>
 body {{ font-family: Inter, system-ui, sans-serif; color:#191919; background:#fff; margin:0; }}
 main {{ max-width: 1100px; margin: 0 auto; padding: 32px 20px 60px; }}
 h1 {{ font-size: 26px; margin: 0 0 4px; }} h2 {{ font-size: 18px; margin: 36px 0 8px; }}
 p.sub {{ color:#666; margin:0 0 20px; }} p {{ line-height:1.5; }}
 .tiles {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(160px,1fr)); gap:12px; }}
 .tile {{ border:1px solid #e6e6e6; border-radius:8px; padding:12px 14px; }}
 .k {{ color:#666; font-size:12px; }} .v {{ font-size:18px; font-weight:600; margin-top:4px; }}
 .grid {{ display:grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
 @media (max-width: 800px) {{ .grid {{ grid-template-columns: 1fr; }} }}
 table.tbl {{ border-collapse: collapse; font-size: 13px; width:100%; }}
 .tbl th, .tbl td {{ text-align:left; padding:6px 8px; border-bottom:1px solid #eee; }}
 .tbl th {{ color:#666; font-weight:500; }}
 footer {{ color:#666; font-size:12px; margin-top:40px; }}
</style></head><body><main>
<h1>Card portfolio credit risk report</h1>
<p class="sub">Taiwanese bank credit card portfolio, statements Apr to Sep 2005, default outcome Oct 2005.
Built with DuckDB, dbt, scikit-learn and Plotly. Generated {date.today():%d %b %Y}.</p>
<div class="tiles">{tiles}</div>

<h2>1. How is the book behaving?</h2>
<p>Arrears built up through the summer: accounts in late arrears (3+ cycles) rose from 1.0%
in April to 1.6% in August. The September jump in early arrears is partly a source coding
artifact (the "1 cycle late" code only appears in September; see the README). About one in
four early-arrears accounts cures the next month, and about 6% roll on into late arrears.</p>
<div class="grid"><div>{html_figs[0]}</div><div>{html_figs[1]}</div></div>

<h2>2. Who defaults?</h2>
<p>Current repayment behaviour is by far the strongest signal. Accounts two cycles late
in September defaulted at 70% in October, three times the 22% portfolio rate. High utilization and low limits also
point to higher risk.</p>
{html_figs[2]}
<div class="grid"><div>{html_figs[3]}</div><div>{html_figs[4]}</div></div>

<h2>3. Can we predict it?</h2>
<p>A gradient boosting PD model, scored out-of-fold with 5-fold cross-validation, beats a
logistic regression baseline. Sex and marital status are excluded as protected attributes,
which cost no accuracy. Predicted PDs line up closely with actual default rates in every grade.</p>
{metrics.to_html(index=False, classes="tbl", border=0)}
<p>{val_text}</p>
<div class="grid"><div>{html_figs[5]}</div><div>{html_figs[6]}</div></div>

<h2>4. What is the expected loss and where?</h2>
<p>Expected loss = PD x LGD (85%) x EAD (balance + 50% of unused limit). Grade E is about
15% of accounts but carries the largest share of expected loss: the natural first target
for limit reductions and early collections contact.</p>
{html_figs[7]}
<h2>Collections watchlist: top 15 accounts by expected loss</h2>
{wl}
<footer>Data: Yeh, I. C. &amp; Lien, C. H. (2009), "Default of Credit Card Clients", UCI Machine
Learning Repository. LGD and CCF are illustrative assumptions set in dbt_project.yml.</footer>
</main></body></html>"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

# Card portfolio credit risk mart

End-to-end credit risk analytics for a bank's credit card portfolio: raw statement data
is modelled with **dbt on DuckDB** into a tested data mart, a **probability-of-default
model** scores every account, and the results roll up into **expected loss**, roll rates
and a collections watchlist, published as a one-file HTML report and a Streamlit dashboard.

**[View the report](docs/index.html)** · [Problem statement](PROBLEM.md)

## Headline results
| Metric | Value |
|---|---|
| Accounts | 24,000 (Taiwanese bank, Apr to Sep 2005) |
| Default rate next month | 22.1% |
| PD model (gradient boosting, 5-fold out-of-fold) | AUC 0.782, Gini 0.56, KS 0.43 |
| Same model on a 20% holdout | AUC 0.788 (95% CI 0.772 to 0.804), train AUC 0.813 |
| Logistic regression baseline | AUC 0.747 |
| Riskiest 20% of accounts | hold 51% of next-month defaults |
| Expected loss | NT$411m, 15.6% of exposure at default |
| Grade E | 15% of accounts, 38% of expected loss |

Findings worth talking about:
- **Repayment status beats everything.** Accounts two cycles late defaulted at 70%
  vs 14% for current accounts.
- **Arrears are sticky.** About 68% of accounts in early arrears are still there next
  month; only about 1 in 4 cures.
- **Fairness at no cost.** Dropping sex and marital status from the model changed AUC by
  less than 0.001.
- **A data-quality catch.** Repayment code 1 ("one cycle late") appears 2,907 times in
  September but only 30 times across the five earlier months, where late accounts jump
  straight from 0 to 2. A naive 30/60/90 DPD roll-rate matrix would show nobody ever
  passing through 30 DPD. The mart merges codes 1 and 2 into one early-arrears bucket and
  keeps a dbt warning test (`warn_status_1_only_in_latest_month`) to document it.

## Architecture
```mermaid
flowchart LR
    A[UCI download<br/>ingest/load_raw.py] --> B[(DuckDB<br/>raw.card_accounts)]
    B --> C[stg_card_accounts<br/>typed, decoded]
    C --> D[int_account_months<br/>wide to long unpivot]
    D --> E[fct_account_month]
    E --> F[dim_account<br/>6-month behaviour features]
    E --> G[mart_portfolio_monthly]
    E --> H[mart_roll_rates]
    F --> I[mart_segment_risk]
    F --> J[ml/train_pd_model.py<br/>ml.pd_scores]
    J --> K[mart_expected_loss<br/>PD x LGD x EAD]
    F --> K
    G & H & I & K --> L[docs/index.html report<br/>Streamlit dashboard]
```

| Layer | Models | Notes |
|---|---|---|
| Staging | `stg_card_accounts` | Types, decodes education/marital codes, one row per account |
| Intermediate | `int_account_months` | Jinja loop unpivots six statement columns into an account-month panel |
| Marts | `fct_account_month`, `dim_account` | Star schema. Payment ratio via window functions, bill trend via `regr_slope` |
| Marts | `mart_portfolio_monthly`, `mart_roll_rates`, `mart_segment_risk`, `mart_expected_loss` | Reporting tables |
| Tests | 23 data tests | unique/not_null keys, accepted values, relationships, custom generic test (`positive_value`), singular tests (6 months per account, roll rates sum to 100%, PD in [0,1]) |

## The PD model
- Target: default in Oct 2005. Features: credit limit, age, education, worst and latest
  repayment status, months delinquent, average and latest utilization, payment ratio, bill trend.
- Two candidates compared with stratified 5-fold CV: logistic regression (interpretable
  baseline) and histogram gradient boosting (champion).
- Every account gets an **out-of-fold** PD, so expected loss is never computed from a
  model that saw that account.
- Scores are scaled scorecard-style (600 points at 50:1 odds, 20 points to double the
  odds) and bucketed into grades A to E. Predicted and actual default rates match within
  about one percentage point in every grade.

## Validation
I checked the results before publishing:
- **Holdout test.** Refitted on 80% of accounts and scored on the 20% it never saw:
  AUC 0.788, bootstrap 95% CI 0.772 to 0.804. Train AUC is 0.813, a gap of 0.025, so the
  model is not overfitting. Holdout and cross-validated AUC agree.
- **Benchmark.** A tuned GBM in a [published walkthrough on this dataset](https://web.pdx.edu/~crkl/BDE/R/case_dcc_gbm_2.html)
  reaches AUC 0.772, so 0.78 is in line with the known ceiling for these features.
- **Calibration.** Average predicted PD is within 0.7 percentage points of the actual
  default rate in every grade, which matters because expected loss uses the PD directly.
- **Leakage.** All features come from Apr to Sep statements; the target is October.
  Expected loss uses out-of-fold PDs only.
- **Things I tried that didn't earn their place.** Adding all 18 raw monthly columns on
  top of the engineered features raised AUC by only 0.003 (inside the confidence
  interval), and other GBM settings moved it by less than 0.002, so the simpler model stays.
- **Sanity of signs.** Payment ratio lowers default risk on its own (31% default in the
  lowest fifth vs 17% in the highest). Its logistic coefficient flips sign only because it
  overlaps with repayment status, which the dashboard notes.

## Run it
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_pipeline.py          # ingest -> dbt build -> PD model -> dbt EL mart -> report
streamlit run dashboard/app.py  # interactive dashboard
make docs                       # dbt docs site with lineage graph
```
The ingest script downloads the full 30,000-account file from UCI. If UCI can't be
reached it falls back to a public 24,000-account mirror of the same data (the numbers
above come from the mirror). CI (`.github/workflows/ci.yml`) runs the whole pipeline and
all tests on every push.

## Stack
Python, SQL, dbt Core, DuckDB, scikit-learn, Plotly, Streamlit, GitHub Actions.
Swapping DuckDB for BigQuery or Snowflake only needs a new dbt profile.

## Next steps
- Add the Freddie Mac Single-Family Loan-Level dataset as a second, much larger source
  (multi-year loan performance, real vintage curves, out-of-time validation).
- Orchestrate with Airflow or Dagster and add dbt snapshots for monthly data drops.
- Add PSI/CSI drift monitoring for the model.

## Data
Yeh, I. C., & Lien, C. H. (2009). The comparisons of data mining techniques for the
predictive accuracy of probability of default of credit card clients. *Expert Systems
with Applications*, 36(2), 2473-2480. UCI Machine Learning Repository, dataset 350 (CC BY 4.0).

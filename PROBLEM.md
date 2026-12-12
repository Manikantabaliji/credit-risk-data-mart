# Problem statement

## Context
A retail bank runs a credit card book of about 24,000 accounts (30,000 in the full
source file). The Credit Risk team gets monthly statement data, but it lands as a wide
extract: one row per customer, with six columns each for repayment status, statement
balance and payment amount. Nobody can answer basic portfolio questions without
rebuilding the same spreadsheet logic every month, and there is no forward-looking
measure of risk.

## Goal
Build a tested, reproducible **credit risk data mart** that turns the raw extract into
trusted tables, then use it to **predict which accounts will default next month** and
**size the expected loss**, so Risk and Collections can act before losses happen.

## Business questions
| # | Question | Who asks | Where it's answered |
|---|----------|----------|---------------------|
| 1 | How much of the book is in arrears each month, and is it getting worse? | Head of Credit Risk | `mart_portfolio_monthly` |
| 2 | Of accounts in each arrears stage, how many cure and how many roll forward? | Collections strategy | `mart_roll_rates` |
| 3 | Which customer segments default most (limit, utilization, repayment status, age)? | Credit policy | `mart_segment_risk` |
| 4 | Which accounts will default next month? How good is that prediction? | Risk modelling | `ml.pd_scores`, `ml.model_metrics` |
| 5 | What is the expected loss, and which grades and accounts drive it? | Finance / provisioning | `mart_expected_loss` |
| 6 | Which accounts should Collections call first? | Collections ops | watchlist in the report and dashboard |

## Success criteria
- Every mart is built by `dbt build` with tests on keys, accepted values and business rules.
- The PD model beats a simple logistic baseline on AUC, and predicted PDs match actual
  default rates by grade (calibration).
- The model does not use protected attributes (sex, marital status).
- One command rebuilds everything from the raw download; the report is shareable as one HTML file.

## Scope and assumptions
- Data covers statements Apr to Sep 2005; the outcome is default in Oct 2005.
- LGD = 85% and CCF = 50% are illustrative assumptions for unsecured card lending,
  set as dbt variables so they can be changed in one place.
- With a single outcome month, the model is validated with stratified 5-fold
  cross-validation, not an out-of-time sample. A production model would need one.

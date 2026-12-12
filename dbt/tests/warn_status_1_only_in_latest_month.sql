-- Data-quality finding, kept as a warning: repayment code 1 ("one cycle late") is used
-- thousands of times in the latest month but almost never in earlier months, where
-- late accounts jump straight from 0 to 2. This is why codes 1 and 2 share a bucket.
{{ config(severity='warn', warn_if='>0', error_if='>1000000') }}
select month_index, count(*) as accounts_with_code_1
from {{ ref('fct_account_month') }}
where repay_status = 1 and month_index > 1
group by month_index

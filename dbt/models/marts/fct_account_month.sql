-- Grain: one row per account per statement month (6 per account).
with m as (
    select * from {{ ref('int_account_months') }}
)

select
    account_id || '-' || strftime(statement_month, '%Y%m')    as account_month_key,
    account_id,
    statement_month,
    month_index,
    credit_limit,
    repay_status,
    dpd_bucket,
    is_delinquent,
    bill_amount,
    payment_amount,
    utilization,
    -- Payment made this month as a share of last month's bill (capped at 1).
    case
        when lag(bill_amount) over w > 0
            then least(payment_amount / lag(bill_amount) over w, 1)
    end                                                       as payment_ratio,
    lag(dpd_bucket) over w                                    as prior_dpd_bucket
from m
window w as (partition by account_id order by statement_month)

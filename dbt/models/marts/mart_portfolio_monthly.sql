-- Portfolio KPIs per statement month: balances, utilization, delinquency mix.
select
    statement_month,
    count(*)                                                        as accounts,
    sum(credit_limit)                                               as total_limit,
    sum(greatest(bill_amount, 0))                                   as total_balance,
    sum(greatest(bill_amount, 0)) / sum(credit_limit)               as portfolio_utilization,
    avg(is_delinquent::int)                                         as delinquency_rate,
    sum(case when is_delinquent then greatest(bill_amount, 0) end)
        / sum(greatest(bill_amount, 0))                             as delinquent_balance_share,
    avg((dpd_bucket = '1 Early arrears (1-2 cycles)')::int)        as share_early_arrears,
    avg((dpd_bucket = '2 Late arrears (3+ cycles)')::int)          as share_late_arrears
from {{ ref('fct_account_month') }}
group by statement_month
order by statement_month

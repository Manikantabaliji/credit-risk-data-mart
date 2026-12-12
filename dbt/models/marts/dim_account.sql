-- Grain: one row per account. Static attributes plus 6-month behaviour features.
with acct as (
    select * from {{ ref('stg_card_accounts') }}
),

behaviour as (
    select
        account_id,
        max(repay_status)                                   as worst_repay_status_6m,
        count(*) filter (where is_delinquent)               as months_delinquent_6m,
        avg(utilization)                                    as avg_utilization_6m,
        max(utilization) filter (where month_index = 1)     as latest_utilization,
        max(repay_status) filter (where month_index = 1)    as latest_repay_status,
        max(bill_amount) filter (where month_index = 1)     as latest_bill_amount,
        avg(payment_ratio)                                  as avg_payment_ratio_6m,
        regr_slope(bill_amount, -month_index)               as bill_trend_per_month
    from {{ ref('fct_account_month') }}
    group by account_id
)

select
    a.account_id,
    a.credit_limit,
    case
        when a.credit_limit < 50000 then '1 <50k'
        when a.credit_limit < 100000 then '2 50-100k'
        when a.credit_limit < 200000 then '3 100-200k'
        when a.credit_limit < 400000 then '4 200-400k'
        else '5 400k+'
    end                                                     as limit_band,
    a.sex,
    a.education,
    a.marital_status,
    a.age,
    case
        when a.age < 30 then '1 <30'
        when a.age < 40 then '2 30-39'
        when a.age < 50 then '3 40-49'
        else '4 50+'
    end                                                     as age_band,
    b.worst_repay_status_6m,
    b.months_delinquent_6m,
    b.avg_utilization_6m,
    b.latest_utilization,
    case
        when b.latest_utilization < 0.3 then '1 <30%'
        when b.latest_utilization < 0.7 then '2 30-70%'
        when b.latest_utilization < 1.0 then '3 70-100%'
        else '4 over limit'
    end                                                     as utilization_band,
    b.latest_repay_status,
    b.latest_bill_amount,
    coalesce(b.avg_payment_ratio_6m, 1)                     as avg_payment_ratio_6m,
    coalesce(b.bill_trend_per_month, 0)                     as bill_trend_per_month,
    a.defaulted_next_month
from acct a
join behaviour b using (account_id)

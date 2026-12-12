-- Account-level expected loss: EL = PD x LGD x EAD.
-- PD comes from the model (out-of-fold, so no account is scored by a model that saw it).
-- EAD = drawn balance + CCF x undrawn limit.
with a as (select * from {{ ref('dim_account') }}),
s as (select * from {{ source('ml', 'pd_scores') }})

select
    a.account_id,
    a.limit_band,
    a.utilization_band,
    a.latest_repay_status,
    s.pd,
    s.score,
    s.risk_grade,
    greatest(a.latest_bill_amount, 0)
        + {{ var('ccf') }} * greatest(a.credit_limit - greatest(a.latest_bill_amount, 0), 0)  as ead,
    {{ var('lgd') }}                                                                        as lgd,
    s.pd * {{ var('lgd') }} * (
        greatest(a.latest_bill_amount, 0)
        + {{ var('ccf') }} * greatest(a.credit_limit - greatest(a.latest_bill_amount, 0), 0)
    )                                                                                       as expected_loss,
    a.defaulted_next_month
from a
join s using (account_id)

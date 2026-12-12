-- Clean, typed, decoded account-level record. Still one row per account, wide.
with src as (
    select * from {{ source('raw', 'card_accounts') }}
)

select
    cast(account_id as integer)                         as account_id,
    cast(limit_bal as double)                           as credit_limit,
    case sex when 1 then 'Male' when 2 then 'Female' end as sex,
    case education
        when 1 then 'Graduate school'
        when 2 then 'University'
        when 3 then 'High school'
        else 'Other/unknown'                            -- 0, 4, 5, 6 are undocumented
    end                                                 as education,
    case marriage
        when 1 then 'Married'
        when 2 then 'Single'
        else 'Other/unknown'
    end                                                 as marital_status,
    cast(age as integer)                                as age,
    {% for i in range(1, 7) %}
    cast(pay_{{ i }} as integer)      as repay_status_{{ i }},
    cast(bill_amt{{ i }} as double)   as bill_amount_{{ i }},
    cast(pay_amt{{ i }} as double)    as payment_amount_{{ i }},
    {% endfor %}
    cast(default_next_month as integer) = 1             as defaulted_next_month,
    source                                              as source_system
from src

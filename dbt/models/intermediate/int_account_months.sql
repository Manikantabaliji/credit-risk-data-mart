-- Unpivot the six statement columns into a long account-month panel.
-- Month index 1 = Sep 2005 (latest) ... 6 = Apr 2005.
with accounts as (
    select * from {{ ref('stg_card_accounts') }}
),

unpivoted as (
    {% for i in range(1, 7) %}
    select
        account_id,
        credit_limit,
        {{ i }}                                                         as month_index,
        date_add(date '{{ var("latest_statement_month") }}', interval ({{ 1 - i }}) month) as statement_month,
        repay_status_{{ i }}                                            as repay_status,
        bill_amount_{{ i }}                                             as bill_amount,
        payment_amount_{{ i }}                                          as payment_amount
    from accounts
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    *,
    {{ dpd_bucket('repay_status') }}                    as dpd_bucket,
    repay_status >= 1                                   as is_delinquent,
    greatest(bill_amount, 0) / credit_limit             as utilization
from unpivoted

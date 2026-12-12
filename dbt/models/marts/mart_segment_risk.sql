-- Observed next-month default rate by segment, long format for easy charting.
{% set dims = ['limit_band', 'age_band', 'education', 'marital_status', 'utilization_band'] %}
with a as (select * from {{ ref('dim_account') }})

{% for d in dims %}
select
    '{{ d }}'                               as dimension,
    {{ d }}::varchar                        as segment,
    count(*)                                as accounts,
    avg(defaulted_next_month::int)          as default_rate
from a
group by {{ d }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
union all
select
    'latest_repay_status',
    case
        when latest_repay_status <= 0 then '0 Current'
        when latest_repay_status = 1 then '1 1 cycle late'
        when latest_repay_status = 2 then '2 2 cycles late'
        else '3 3+ cycles late'
    end,
    count(*),
    avg(defaulted_next_month::int)
from a
group by 2

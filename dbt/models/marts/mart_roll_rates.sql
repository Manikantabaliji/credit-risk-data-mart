-- Month-over-month transition matrix between DPD buckets, pooled over all months.
-- Read as: of accounts in from_bucket, what share were in to_bucket next month.
with transitions as (
    select prior_dpd_bucket as from_bucket, dpd_bucket as to_bucket
    from {{ ref('fct_account_month') }}
    where prior_dpd_bucket is not null
)

select
    from_bucket,
    to_bucket,
    count(*)                                                            as accounts,
    count(*) / sum(count(*)) over (partition by from_bucket)            as roll_rate
from transitions
group by from_bucket, to_bucket
order by from_bucket, to_bucket

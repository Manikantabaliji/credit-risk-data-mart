-- Each row of the transition matrix must sum to 100%.
select from_bucket, sum(roll_rate) as total
from {{ ref('mart_roll_rates') }}
group by from_bucket
having abs(sum(roll_rate) - 1) > 1e-9

-- Every account must have exactly six statement months in the panel.
select account_id, count(*) as n
from {{ ref('fct_account_month') }}
group by account_id
having count(*) <> 6

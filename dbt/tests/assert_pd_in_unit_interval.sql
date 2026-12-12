select * from {{ ref('mart_expected_loss') }} where pd < 0 or pd > 1

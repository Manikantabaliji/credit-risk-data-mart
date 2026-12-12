{# Map the bank's repayment status code to an arrears bucket.
   -2 = no balance, -1 = paid in full, 0 = revolving (minimum paid), n = n billing cycles late.
   Codes 1 and 2 are merged because the source almost never uses code 1 outside the
   latest month (see tests/warn_status_1_only_in_latest_month.sql and the README). #}
{% macro dpd_bucket(status_col) -%}
    case
        when {{ status_col }} <= 0 then '0 Current'
        when {{ status_col }} <= 2 then '1 Early arrears (1-2 cycles)'
        else '2 Late arrears (3+ cycles)'
    end
{%- endmacro %}

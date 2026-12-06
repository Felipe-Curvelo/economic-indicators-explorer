{{ config(materialized='table', schema='silver', tags=['silver']) }}

{{ current_fred_rows(ref('stg_fred_observations')) }}
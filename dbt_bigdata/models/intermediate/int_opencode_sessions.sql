{{ config(materialized='table', file_format='iceberg') }}

select

    session_id,

    min(timestamp) as first_event,
    max(timestamp) as last_event,

    count(*) as event_count,

    count(distinct source_file) as source_file_count

from {{ ref('stg_opencode_logs') }}

group by session_id

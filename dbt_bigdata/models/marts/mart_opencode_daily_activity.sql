{{ config(
    materialized='table',
    file_format='iceberg'
) }}

select

    date(timestamp) as activity_date,

    count(*) as total_events,
    count(distinct session_id) as total_sessions,
    count(distinct source_file) as source_files,

    sum(length(content)) as total_characters

from {{ ref('stg_opencode_logs') }}

group by date(timestamp)

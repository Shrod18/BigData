{{ config(
    materialized='table',
    file_format='iceberg'
) }}

select

    session_id,
    first_event,
    last_event,
    event_count,
    source_file_count

from {{ ref('int_opencode_sessions') }}

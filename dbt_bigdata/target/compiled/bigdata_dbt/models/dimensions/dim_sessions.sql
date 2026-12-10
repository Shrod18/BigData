

select

    session_id,
    first_event,
    last_event,
    event_count,
    source_file_count

from dbt_analytics.int_opencode_sessions
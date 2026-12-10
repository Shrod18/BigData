
  
    
        create or replace table dbt_analytics.int_opencode_sessions
      
      
    using iceberg
      
      
      
      
      
      

      as
      

select

    session_id,

    min(timestamp) as first_event,
    max(timestamp) as last_event,

    count(*) as event_count,

    count(distinct source_file) as source_file_count

from dbt_analytics.stg_opencode_logs

group by session_id
  
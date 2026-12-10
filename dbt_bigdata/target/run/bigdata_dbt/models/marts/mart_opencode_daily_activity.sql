
  
    
        create or replace table dbt_analytics.mart_opencode_daily_activity
      
      
    using iceberg
      
      
      
      
      
      

      as
      

select

    date(timestamp) as activity_date,

    count(*) as total_events,
    count(distinct session_id) as total_sessions,
    count(distinct source_file) as source_files,

    sum(length(content)) as total_characters

from dbt_analytics.stg_opencode_logs

group by date(timestamp)
  
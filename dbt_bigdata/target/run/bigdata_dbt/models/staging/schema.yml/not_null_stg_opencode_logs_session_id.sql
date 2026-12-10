
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select session_id
from dbt_analytics.stg_opencode_logs
where session_id is null



  
  
      
    ) dbt_internal_test
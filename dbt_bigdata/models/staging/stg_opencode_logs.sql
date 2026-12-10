{{ config(materialized='table', file_format='iceberg') }}

select

    session_id,
    source_file,
    timestamp,
    type,

    trim(content) as content

from {{ source('opencode', 'logs_stream') }}

where content is not null
  and trim(content) <> ''



select

    session_id,
    source_file,
    timestamp,
    type,

    trim(content) as content

from opencode.logs_stream

where content is not null
  and trim(content) <> ''
{% macro export_dashboard() %}
  {% if execute %}
    {% set payload = {} %}
    {% for name in ['dim_sessions', 'mart_opencode_daily_activity'] %}
      {% set relation = ref(name) %}
      {% set count_result = run_query('select count(*) from ' ~ relation) %}
      {% set cols = adapter.get_columns_in_relation(relation) %}
      {% set order = namespace(col=none) %}
      {% for col in cols %}
        {% if order.col is none and col.name | lower in ['activity_date','activity_day','day','date','session_date','session_start','started_at','first_timestamp','start_time','timestamp'] %}
          {% set order.col = adapter.quote(col.name) %}
        {% endif %}
      {% endfor %}
      {% set sql = 'select * from ' ~ relation %}
      {% if order.col is not none %}{% set sql = sql ~ ' order by ' ~ order.col ~ ' desc' %}{% endif %}
      {% set result = run_query(sql ~ ' limit 500') %}
      {% set rows = [] %}
      {% for row in result.rows %}
        {% set values = [] %}
        {% for val in row %}
          {% do values.append(none if val is none else val|string) %}
        {% endfor %}
        {% do rows.append(values) %}
      {% endfor %}
      {% do payload.update({name: {'count': count_result.rows[0][0]|int, 'columns': result.column_names|list, 'rows': rows}}) %}
    {% endfor %}
    {% do log('DBT_DASHBOARD_JSON:' ~ tojson(payload), info=true) %}
  {% endif %}
{% endmacro %}

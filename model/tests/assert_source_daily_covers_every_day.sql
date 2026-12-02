-- singular: fct_source_daily ma wiersz na każdy dzień zakresu × każde źródło z dim_source (dni bez zdarzeń jako zera)
with grid as (
    select
        count(*) as row_count,
        count(distinct date_day) as day_count,
        date_diff(max(date_day), min(date_day), day) + 1 as calendar_days
    from {{ ref('fct_source_daily') }}
),

sources as (
    select count(*) as source_count
    from {{ ref('dim_source') }}
)

select
    grid.row_count,
    grid.day_count,
    grid.calendar_days,
    sources.source_count
from grid, sources
where grid.day_count != grid.calendar_days
    or grid.row_count != grid.calendar_days * sources.source_count

with traffic as (
    select
        date_day,
        source_medium,
        sum(sessions) as sessions,
        sum(engaged_sessions) as engaged_sessions,
        sum(contact_clicks) as contact_clicks
    from {{ ref('fct_traffic_daily') }}
    group by date_day, source_medium
),

leads as (
    select
        lead_date as date_day,
        source_medium,
        count(*) as leads,
        sum(won_deals) as won_deals,
        sum(won_amount) as won_amount
    from {{ ref('fct_leads') }}
    where not is_test_lead
    group by date_day, source_medium
),

closed_won as (
    select
        deals.close_date as date_day,
        leads.source_medium,
        count(*) as closed_won_deals,
        sum(deals.amount) as closed_won_amount
    from {{ ref('int_deal_revenue') }} as deals
    inner join {{ ref('fct_leads') }} as leads
        using (contact_id)
    where deals.is_won and not leads.is_test_lead
    group by date_day, source_medium
),

payments as (
    select
        payment_date as date_day,
        source_medium,
        sum(paid_amount) as received_amount
    from {{ ref('fct_payments') }}
    where not is_test_lead
    group by date_day, source_medium
),

joined as (
    select *
    from traffic
    full outer join leads
        using (date_day, source_medium)
    full outer join closed_won
        using (date_day, source_medium)
    full outer join payments
        using (date_day, source_medium)
),

days as (
    select date_day
    from {{ ref('dim_date') }}
    where date_day between (select min(date_day) from joined)
        and greatest((select max(date_day) from joined), date_sub(current_date('Europe/Warsaw'), interval 1 day))
),

grid as (
    select
        days.date_day,
        sources.source_medium,
        sources.channel
    from days
    cross join {{ ref('dim_source') }} as sources
)

select
    grid.date_day,
    grid.source_medium,
    grid.channel,
    coalesce(joined.sessions, 0) as sessions,
    coalesce(joined.engaged_sessions, 0) as engaged_sessions,
    coalesce(joined.contact_clicks, 0) as contact_clicks,
    coalesce(joined.leads, 0) as leads,
    coalesce(joined.won_deals, 0) as won_deals,
    coalesce(joined.won_amount, 0) as won_amount,
    coalesce(joined.closed_won_deals, 0) as closed_won_deals,
    coalesce(joined.closed_won_amount, 0) as closed_won_amount,
    coalesce(joined.received_amount, 0) as received_amount
from grid
left join joined
    using (date_day, source_medium)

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
    full outer join payments
        using (date_day, source_medium)
)

select
    joined.date_day,
    joined.source_medium,
    sources.channel,
    coalesce(joined.sessions, 0) as sessions,
    coalesce(joined.engaged_sessions, 0) as engaged_sessions,
    coalesce(joined.contact_clicks, 0) as contact_clicks,
    coalesce(joined.leads, 0) as leads,
    coalesce(joined.won_deals, 0) as won_deals,
    coalesce(joined.won_amount, 0) as won_amount,
    coalesce(joined.received_amount, 0) as received_amount
from joined
left join {{ ref('dim_source') }} as sources
    using (source_medium)

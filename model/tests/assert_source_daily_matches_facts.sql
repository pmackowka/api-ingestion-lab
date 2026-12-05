-- singular: sumy fct_source_daily równe sumom faktów źródłowych (złączenie nie gubi ani nie mnoży wierszy)
with source_daily as (
    select
        sum(sessions) as sessions,
        sum(engaged_sessions) as engaged_sessions,
        sum(contact_clicks) as contact_clicks,
        sum(leads) as leads,
        sum(won_deals) as won_deals,
        sum(won_amount) as won_amount,
        sum(closed_won_deals) as closed_won_deals,
        sum(closed_won_amount) as closed_won_amount,
        sum(received_amount) as received_amount
    from {{ ref('fct_source_daily') }}
),

traffic as (
    select
        sum(sessions) as sessions,
        sum(engaged_sessions) as engaged_sessions,
        sum(contact_clicks) as contact_clicks
    from {{ ref('fct_traffic_daily') }}
),

leads as (
    select
        count(*) as leads,
        sum(won_deals) as won_deals,
        sum(won_amount) as won_amount
    from {{ ref('fct_leads') }}
    where not is_test_lead
),

payments as (
    select sum(paid_amount) as received_amount
    from {{ ref('fct_payments') }}
    where not is_test_lead
),

comparison as (
    select 'sessions' as measure, source_daily.sessions as source_daily_total, traffic.sessions as fact_total
    from source_daily, traffic
    union all
    select 'engaged_sessions', source_daily.engaged_sessions, traffic.engaged_sessions
    from source_daily, traffic
    union all
    select 'contact_clicks', source_daily.contact_clicks, traffic.contact_clicks
    from source_daily, traffic
    union all
    select 'leads', source_daily.leads, leads.leads
    from source_daily, leads
    union all
    select 'won_deals', source_daily.won_deals, leads.won_deals
    from source_daily, leads
    union all
    select 'won_amount', source_daily.won_amount, leads.won_amount
    from source_daily, leads
    union all
    select 'closed_won_deals', source_daily.closed_won_deals, leads.won_deals
    from source_daily, leads
    union all
    select 'closed_won_amount', source_daily.closed_won_amount, leads.won_amount
    from source_daily, leads
    union all
    select 'received_amount', source_daily.received_amount, payments.received_amount
    from source_daily, payments
)

select *
from comparison
where source_daily_total != coalesce(fact_total, 0)

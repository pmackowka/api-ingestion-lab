-- singular: wpłaty z fct_payments zsumowane po leadzie równe paid_amount w fct_leads (z dokładnością do zaokrąglenia każdej wpłaty do grosza)
with payments as (
    select
        contact_id,
        count(*) as payments,
        sum(paid_amount) as paid_amount
    from {{ ref('fct_payments') }}
    group by contact_id
),

leads as (
    select
        contact_id,
        paid_amount
    from {{ ref('fct_leads') }}
    where paid_amount != 0
)

select
    contact_id,
    leads.paid_amount as leads_paid_amount,
    payments.paid_amount as payments_paid_amount
from leads
full outer join payments
    using (contact_id)
where abs(coalesce(leads.paid_amount, 0) - coalesce(payments.paid_amount, 0)) > 0.005 * coalesce(payments.payments, 1)

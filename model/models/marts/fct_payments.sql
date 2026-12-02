with payments as (
    select * from {{ ref('stg_odoo__payments') }}
    where state in ('paid', 'reconciled')
),

invoices as (
    select * from {{ ref('int_invoices_converted_to_pln') }}
    where state = 'posted'
),

deals as (
    select * from {{ ref('stg_hubspot__deals') }}
),

contacts as (
    select * from {{ ref('stg_hubspot__contacts') }}
)

select
    payments.payment_id,
    payments.payment_date,
    payments.invoice_id,
    deals.deal_id,
    deals.contact_id,
    contacts.lead_source as source_medium,
    contacts.is_test_lead,
    round(payments.amount * invoices.exchange_rate, 2) as paid_amount
from payments
inner join invoices
    on payments.invoice_id = invoices.invoice_id
inner join deals
    on invoices.deal_key = deals.deal_key
left join contacts
    on deals.contact_id = contacts.contact_id

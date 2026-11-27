-- Hechos de adjudicación: award + proveedor + entidad compradora + contrato (si existe).
with contracts as (
    select
        award_key,
        min(signed_date) as first_signed_date,
        sum(contract_amount) as contracted_amount,
        count(*) as contracts_count
    from {{ ref('stg_contracts') }}
    group by award_key
)

select
    a.award_key,
    a.ocid,
    a.supplier_id,
    a.supplier_name,
    t.buyer_id,
    t.buyer_name,
    t.procurement_method_details,
    t.main_category,
    a.award_status,
    a.award_date,
    a.award_amount,
    a.currency,
    c.first_signed_date,
    c.contracted_amount,
    coalesce(c.contracts_count, 0) > 0 as has_contract,
    date_diff('day', a.award_date, c.first_signed_date) as days_award_to_contract,
    a.year
from {{ ref('stg_awards') }} as a
left join {{ ref('stg_tenders') }} as t on a.ocid = t.ocid
left join contracts as c on a.award_key = c.award_key

-- Caso de negocio: proveedores con buena pro reciente (últimos 90 días) que podrían necesitar
-- capital de trabajo para cumplir el contrato. Es la señal que usa una fintech de factoring
-- o créditos a proveedores del Estado para priorizar su prospección.
with recent as (
    select *
    from {{ ref('fct_awards') }}
    where award_date >= date_add('day', -90, current_date)
      and award_status in ('active', 'pending')
      and currency = 'PEN'
      and supplier_id is not null
)

select
    r.supplier_id,
    max(r.supplier_name) as supplier_name,
    count(*) as recent_awards,
    sum(r.award_amount) as recent_awarded_pen,
    sum(case when r.has_contract then 0 else r.award_amount end) as awarded_without_contract_pen,
    count(distinct r.buyer_id) as recent_buyers,
    max(r.award_date) as last_award_date,
    d.awards_count as historical_awards,
    d.total_awarded_pen as historical_awarded_pen,
    d.avg_days_award_to_contract
from recent as r
left join {{ ref('dim_suppliers') }} as d on r.supplier_id = d.supplier_id
group by
    r.supplier_id,
    d.awards_count,
    d.total_awarded_pen,
    d.avg_days_award_to_contract

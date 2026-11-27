-- Perfil histórico de cada proveedor del Estado (solo montos en soles).
select
    supplier_id,
    max(supplier_name) as supplier_name,
    count(distinct award_key) as awards_count,
    count(distinct buyer_id) as distinct_buyers,
    sum(award_amount) as total_awarded_pen,
    avg(award_amount) as avg_award_pen,
    min(award_date) as first_award_date,
    max(award_date) as last_award_date,
    avg(days_award_to_contract) as avg_days_award_to_contract
from {{ ref('fct_awards') }}
where supplier_id is not null
  and currency = 'PEN'
group by supplier_id

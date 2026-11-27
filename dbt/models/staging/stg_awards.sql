-- Un award por fila con su proveedor; un award con varios proveedores (consorcio) genera varias filas.
select
    a.ocid || '-' || a.award_id as award_key,
    a.ocid,
    a.award_id,
    lower(a.status) as award_status,
    try(cast(from_iso8601_timestamp(a.award_date) as date)) as award_date,
    a.amount as award_amount,
    upper(a.currency) as currency,
    s.supplier_id,
    trim(s.supplier_name) as supplier_name,
    a.year
from {{ source('silver', 'awards') }} as a
left join {{ source('silver', 'award_suppliers') }} as s
    on a.ocid = s.ocid
    and a.award_id = s.award_id
    and a.year = s.year
where a.award_id is not null

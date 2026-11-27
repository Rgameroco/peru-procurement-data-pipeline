select
    ocid || '-' || contract_id as contract_key,
    ocid,
    contract_id,
    ocid || '-' || award_id as award_key,
    lower(status) as contract_status,
    try(cast(from_iso8601_timestamp(date_signed) as date)) as signed_date,
    amount as contract_amount,
    upper(currency) as currency,
    year
from {{ source('silver', 'contracts') }}
where contract_id is not null

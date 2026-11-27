select
    ocid,
    tender_id,
    title,
    lower(status) as tender_status,
    procurement_method,
    procurement_method_details,
    main_category,
    amount as tender_amount,
    upper(currency) as currency,
    buyer_id,
    trim(buyer_name) as buyer_name,
    try(cast(from_iso8601_timestamp(date_published) as date)) as published_date,
    number_of_tenderers,
    year
from {{ source('silver', 'tenders') }}
where ocid is not null

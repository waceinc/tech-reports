-- target: mfg.equipment_availability
create or replace view mfg.stg_downtime as
select
    equip_id,
    cast((start_utc + interval 9 hour) - interval 6 hour as date) as prod_date,
    date_diff('minute', start_utc, end_utc) as dur_min,
    reason_code,
    is_planned
from mfg.raw_downtime;

create or replace view mfg.equipment_availability as
with d as (
    select
        equip_id,
        prod_date,
        sum(case when is_planned then dur_min else 0 end) as planned_stop_min,
        sum(case when not is_planned then dur_min else 0 end) as unplanned_downtime_min,
        count(*) filter (where not is_planned) as failure_count
    from mfg.stg_downtime
    group by 1, 2
)
select
    equip_id,
    prod_date,
    1440 - planned_stop_min as planned_minutes,
    unplanned_downtime_min,
    failure_count,
    round((1440 - planned_stop_min - unplanned_downtime_min) / (1440.0 - planned_stop_min), 4) as availability_ratio
from d
where equip_id in (select equip_id from mfg.raw_equipment where not is_virtual);

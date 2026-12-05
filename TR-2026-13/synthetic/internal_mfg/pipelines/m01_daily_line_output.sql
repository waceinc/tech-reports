-- target: mfg.daily_line_output
create or replace view mfg.stg_prod_events as
select
    e.event_id,
    e.equip_id,
    q.line_code,
    e.ts_utc + interval 9 hour as ts_local,
    cast((e.ts_utc + interval 9 hour) - interval 6 hour as date) as prod_date,
    e.work_order,
    e.good_qty,
    e.ng_qty,
    e.cycle_ms,
    e.run_mode
from mfg.raw_prod_events e
join mfg.raw_equipment q using (equip_id)
where not q.is_virtual;

create or replace view mfg.daily_line_output as
select
    line_code,
    prod_date,
    sum(good_qty) as good_units,
    sum(ng_qty) as ng_units,
    round(100.0 * sum(good_qty) / nullif(sum(good_qty) + sum(ng_qty), 0), 1) as yield_pct,
    round(avg(cycle_ms) / 1000.0, 2) as avg_cycle_s
from mfg.stg_prod_events
where run_mode = 'PROD'
group by 1, 2;

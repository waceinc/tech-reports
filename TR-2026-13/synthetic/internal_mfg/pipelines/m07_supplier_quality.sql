-- target: mfg.supplier_quality
create or replace view mfg.supplier_quality as
with wo_scrap as (
    select e.work_order, sum(d.qty) as scrap_units
    from mfg.raw_defects d
    join mfg.stg_prod_events e on e.event_id = d.event_id
    where d.disposition = 'scrap' and e.run_mode = 'PROD'
    group by 1
),
share as (
    select
        u.work_order,
        l.supplier_id,
        u.used_g * 1.0 / sum(u.used_g) over (partition by u.work_order) as used_share
    from mfg.raw_material_usage u
    join mfg.raw_material_lots l using (lot_id)
),
attributed as (
    select s.supplier_id, sum(s.used_share * coalesce(w.scrap_units, 0)) as scrap_attr
    from share s
    left join wo_scrap w using (work_order)
    group by 1
),
received as (
    select supplier_id, count(*) as lots_received, sum(weight_g) / 1e6 as received_t, avg(weight_g) / 1000.0 as avg_lot_weight_kg
    from mfg.raw_material_lots
    group by 1
)
select
    r.supplier_id,
    r.lots_received,
    round(r.avg_lot_weight_kg, 1) as avg_lot_weight_kg,
    round(a.scrap_attr / r.received_t, 2) as scrap_per_ton
from received r
left join attributed a using (supplier_id);

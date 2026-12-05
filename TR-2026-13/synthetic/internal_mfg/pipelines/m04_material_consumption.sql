-- target: mfg.material_consumption
create or replace view mfg.material_consumption as
with used as (
    select work_order, sum(used_g) / 1000.0 as consumed_kg, count(distinct lot_id) as lots_used
    from mfg.raw_material_usage
    group by 1
),
made as (
    select work_order, sum(good_qty) as good_qty
    from mfg.stg_prod_events
    where run_mode = 'PROD'
    group by 1
)
select
    w.work_order,
    w.product_code,
    u.consumed_kg,
    u.lots_used,
    coalesce(m.good_qty, 0) * p.std_weight_g / 1000.0 as theoretical_kg,
    round(1 - (coalesce(m.good_qty, 0) * p.std_weight_g / 1000.0) / u.consumed_kg, 4) as loss_ratio
from mfg.raw_work_orders w
join used u using (work_order)
left join made m using (work_order)
join mfg.raw_products p using (product_code);

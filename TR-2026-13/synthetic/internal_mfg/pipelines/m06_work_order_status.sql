-- target: mfg.work_order_status
create or replace view mfg.work_order_status as
with p as (
    select
        work_order,
        sum(good_qty) as completed_qty,
        sum(ng_qty) as ng_qty,
        max(prod_date) as last_prod_date
    from mfg.stg_prod_events
    where run_mode = 'PROD'
    group by 1
)
select
    w.work_order,
    w.customer_tier,
    coalesce(p.completed_qty, 0) as completed_qty,
    greatest(w.planned_qty - coalesce(p.completed_qty, 0), 0) as remaining_qty,
    least(round(100.0 * coalesce(p.completed_qty, 0) / w.planned_qty, 1), 100.0) as completion_pct,
    round(p.completed_qty / nullif(p.completed_qty + p.ng_qty, 0), 4) as first_pass_yield,
    case
        when coalesce(p.completed_qty, 0) < w.planned_qty then w.due_date < date '2026-10-15'
        else p.last_prod_date > w.due_date
    end as is_late
from mfg.raw_work_orders w
left join p using (work_order);

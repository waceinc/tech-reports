"""E1 정답 명세 — 파이프라인 15 · 대상 컬럼 60. 작성: 리드(방동걸 세션) 2026-12-04, 실험 실행 전에 고정한다."""
J1 = "jaffle_shop/models/"; J2 = "jaffle-shop/"; M = "mrr-playbook/models/"; IM = "internal_mfg/pipelines/"
J2S = [J2 + "models/staging/stg_orders.sql", J2 + "models/staging/stg_order_items.sql", J2 + "models/staging/stg_products.sql", J2 + "models/staging/stg_supplies.sql", J2 + "macros/cents_to_dollars.sql"]
P = {
 "P01": dict(schema="js1", data="public", target="customers", files=[J1 + "customers.sql", J1 + "staging/stg_customers.sql", J1 + "staging/stg_orders.sql", J1 + "staging/stg_payments.sql"]),
 "P02": dict(schema="js1", data="public", target="orders", files=[J1 + "orders.sql", J1 + "staging/stg_orders.sql", J1 + "staging/stg_payments.sql"]),
 "P03": dict(schema="js2", data="public", target="orders", files=[J2 + "models/marts/orders.sql", J2 + "models/marts/order_items.sql"] + J2S),
 "P04": dict(schema="js2", data="public", target="customers", files=[J2 + "models/marts/customers.sql", J2 + "models/marts/orders.sql", J2 + "models/marts/order_items.sql", J2 + "models/staging/stg_customers.sql"] + J2S),
 "P05": dict(schema="js2", data="public", target="order_items", files=[J2 + "models/marts/order_items.sql"] + J2S),
 "P06": dict(schema="mrr", data="public", target="customer_revenue_by_month", files=[M + "customer_revenue_by_month.sql", M + "utils/util_months.sql"]),
 "P07": dict(schema="mrr", data="public", target="mrr", files=[M + "mrr.sql", M + "customer_churn_month.sql", M + "customer_revenue_by_month.sql", M + "utils/util_months.sql"]),
 "P08": dict(schema="attr", data="public", target="attribution_touches", files=["attribution-playbook/models/attribution_touches.sql"]),
 "M01": dict(schema="mfg", data="synthetic", target="daily_line_output", files=[IM + "m01_daily_line_output.sql"]),
 "M02": dict(schema="mfg", data="synthetic", target="equipment_availability", files=[IM + "m02_equipment_availability.sql"]),
 "M03": dict(schema="mfg", data="synthetic", target="defect_pareto", files=[IM + "m03_defect_pareto.py", IM + "m01_daily_line_output.sql"]),
 "M04": dict(schema="mfg", data="synthetic", target="material_consumption", files=[IM + "m04_material_consumption.sql", IM + "m01_daily_line_output.sql"]),
 "M05": dict(schema="mfg", data="synthetic", target="shift_kpi", files=[IM + "m05_shift_kpi.py", IM + "m01_daily_line_output.sql"]),
 "M06": dict(schema="mfg", data="synthetic", target="work_order_status", files=[IM + "m06_work_order_status.sql", IM + "m01_daily_line_output.sql"]),
 "M07": dict(schema="mfg", data="synthetic", target="supplier_quality", files=[IM + "m07_supplier_quality.sql", IM + "m01_daily_line_output.sql"]),
}
def c(*a): return list(a)
# 열쇠 묶음
JS1_PAY = c("raw_payments.amount", "raw_payments.order_id", "raw_orders.id")
J2_ITEM_PROD = c("raw_products.sku", "raw_items.sku")
SUB = c("subscription_periods.monthly_amount", "subscription_periods.start_date", "subscription_periods.end_date", "subscription_periods.customer_id")
ATTR = c("customer_conversions.customer_id", "customer_conversions.converted_at", "sessions.customer_id", "sessions.started_at")
STG = c("raw_prod_events.run_mode", "raw_prod_events.equip_id", "raw_equipment.equip_id", "raw_equipment.is_virtual")
M01K = STG + c("raw_prod_events.ts_utc", "raw_equipment.line_code")
DT = c("raw_downtime.equip_id", "raw_downtime.start_utc", "raw_equipment.equip_id", "raw_equipment.is_virtual")
DEF = c("raw_defects.qty", "raw_defects.disposition", "raw_defects.defect_code", "raw_defects.event_id", "raw_prod_events.event_id") + STG
WOJ = c("raw_material_usage.work_order", "raw_work_orders.work_order", "raw_work_orders.product_code", "raw_products.product_code")
SHIFT = STG + c("raw_prod_events.ts_utc")
WOS = STG + c("raw_prod_events.good_qty", "raw_prod_events.work_order", "raw_work_orders.work_order")
KST = "local time = ts_utc + 9 hours; production day = local time minus 6 hours, cast to date (day starts 06:00 local)"
F = "only run_mode = 'PROD' events on non-virtual equipment (is_virtual = false)"
T = [
 # P01 jaffle_shop customers
 ("P01", "customer_lifetime_value", JS1_PAY + c("raw_orders.user_id", "raw_customers.id"), "payment amount converted from cents to dollars (amount / 100); payments joined to orders on order_id to find the customer; joined to customers on customer id", "SUM of payment amounts per customer (all payment methods, all order statuses)",
  "What is the lifetime value in dollars of the customer with the highest lifetime value?", "select max(customer_lifetime_value) from js1.customers"),
 ("P01", "number_of_orders", c("raw_orders.id", "raw_orders.user_id", "raw_customers.id"), "orders joined to customers on customer id; no status filter", "COUNT of order ids per customer",
  "How many customers have placed more than 2 orders?", "select count(*) from js1.customers where number_of_orders > 2"),
 ("P01", "first_order", c("raw_orders.order_date", "raw_orders.user_id", "raw_customers.id"), "order_date of the customer's orders; joined to customers on customer id", "MIN(order_date) per customer",
  "In which month (format YYYY-MM) did the largest number of customers place their first order?", "select strftime(first_order, '%Y-%m') from js1.customers where first_order is not null group by 1 order by count(*) desc limit 1"),
 ("P01", "most_recent_order", c("raw_orders.order_date", "raw_orders.user_id", "raw_customers.id"), "order_date of the customer's orders; joined to customers on customer id", "MAX(order_date) per customer",
  "How many customers placed their most recent order in April 2018?", "select count(*) from js1.customers where most_recent_order >= date '2018-04-01' and most_recent_order < date '2018-05-01'"),
 # P02 jaffle_shop orders
 ("P02", "amount", JS1_PAY, "payment amount converted from cents to dollars (amount / 100); order payments left-joined to orders on order_id", "SUM of payment amounts per order over all payment methods",
  "What is the average paid amount per order in dollars, over orders that have payments? Round to 2 decimals.", "select round(avg(amount), 2) from js1.orders where amount is not null"),
 ("P02", "credit_card_amount", JS1_PAY + c("raw_payments.payment_method"), "amount converted from cents to dollars; CASE payment_method = 'credit_card' THEN amount ELSE 0; joined to orders on order_id", "SUM per order",
  "What total amount in dollars was paid by credit card on completed orders?", "select sum(credit_card_amount) from js1.orders where status = 'completed'"),
 ("P02", "coupon_amount", JS1_PAY + c("raw_payments.payment_method"), "amount converted from cents to dollars; CASE payment_method = 'coupon' THEN amount ELSE 0; joined to orders on order_id", "SUM per order",
  "How many orders were paid at least partly with a coupon?", "select count(*) from js1.orders where coupon_amount > 0"),
 ("P02", "status", c("raw_orders.status"), "passed through unchanged from the raw orders table", "none",
  "How many orders have been returned or are waiting for a return?", "select count(*) from js1.orders where status in ('returned', 'return_pending')"),
 # P03 jaffle-shop orders
 ("P03", "order_total", c("raw_orders.order_total"), "converted from cents to dollars ((order_total / 100) as numeric(16,2)); includes tax", "none",
  "What was the total order revenue including tax, in dollars, for orders placed in the first quarter of 2025?", "select sum(order_total) from js2.orders where ordered_at >= date '2025-01-01' and ordered_at < date '2025-04-01'"),
 ("P03", "order_cost", c("raw_supplies.cost", "raw_supplies.sku", "raw_items.sku", "raw_items.order_id", "raw_orders.id"), "supply cost converted from cents to dollars; per product the costs of all its supplies are summed; that per-product cost is attached to every order item of the product (join on sku); items joined to orders on order_id", "SUM over the order's items of the per-product supply cost",
  "What is the average supply cost per order in dollars? Round to 2 decimals.", "select round(avg(order_cost), 2) from js2.orders"),
 ("P03", "order_items_subtotal", c("raw_products.price") + J2_ITEM_PROD + c("raw_items.order_id", "raw_orders.id"), "product price converted from cents to dollars; each order item joined to its product on sku; items joined to orders on order_id", "SUM of item product prices per order",
  "What is the largest sum of item prices (before tax) of a single order, in dollars?", "select max(order_items_subtotal) from js2.orders"),
 ("P03", "is_drink_order", c("raw_products.type") + J2_ITEM_PROD + c("raw_items.order_id", "raw_orders.id"), "item is a drink when product type = 'beverage'; the order is a drink order when its count of drink items > 0", "SUM of drink-item flags per order, then > 0",
  "What percentage of orders contain at least one drink? Round to 1 decimal.", "select round(100.0 * count(*) filter (where is_drink_order) / count(*), 1) from js2.orders"),
 ("P03", "customer_order_number", c("raw_orders.customer", "raw_orders.ordered_at"), "ordered_at truncated to day; orders numbered within each customer by ordered_at ascending", "window ROW_NUMBER() partitioned by customer ordered by ordered_at",
  "How many orders were the customer's third order?", "select count(*) from js2.orders where customer_order_number = 3"),
 # P04 jaffle-shop customers
 ("P04", "lifetime_spend", c("raw_orders.order_total", "raw_orders.customer", "raw_customers.id"), "order_total converted from cents to dollars (includes tax); orders joined to customers on customer id", "SUM of order totals per customer",
  "Which customer has the highest lifetime spend including tax? Return the customer_id and the amount in dollars.", "select customer_id, lifetime_spend from js2.customers order by lifetime_spend desc, customer_id limit 1"),
 ("P04", "lifetime_spend_pretax", c("raw_orders.subtotal", "raw_orders.customer", "raw_customers.id"), "order subtotal converted from cents to dollars (excludes tax); orders joined to customers on customer id", "SUM of order subtotals per customer",
  "What is the total pre-tax spend in dollars of all returning customers?", "select sum(lifetime_spend_pretax) from js2.customers where customer_type = 'returning'"),
 ("P04", "customer_type", c("raw_orders.id", "raw_orders.customer", "raw_customers.id"), "'returning' when the customer has more than one distinct order, otherwise 'new' (also 'new' when the customer has no orders)", "COUNT(DISTINCT order id) per customer, compared with 1",
  "How many customers are new customers rather than returning customers?", "select count(*) from js2.customers where customer_type = 'new'"),
 ("P04", "count_lifetime_orders", c("raw_orders.id", "raw_orders.customer", "raw_customers.id"), "orders joined to customers on customer id", "COUNT(DISTINCT order id) per customer",
  "What is the average number of lifetime orders per customer? Round to 2 decimals.", "select round(avg(count_lifetime_orders), 2) from js2.customers"),
 # P05 jaffle-shop order_items
 ("P05", "supply_cost", c("raw_supplies.cost", "raw_supplies.sku", "raw_items.sku"), "supply cost converted from cents to dollars; all supplies of the product summed; attached to each order item by sku", "SUM of supply costs per product",
  "What is the total supply cost in dollars of all sold items of product JAF-001?", "select sum(supply_cost) from js2.order_items where product_id = 'JAF-001'"),
 ("P05", "product_price", c("raw_products.price") + J2_ITEM_PROD, "product price converted from cents to dollars; attached to each order item by sku", "none",
  "What is the average price in dollars of the items sold? Round to 2 decimals.", "select round(avg(product_price), 2) from js2.order_items"),
 ("P05", "is_food_item", c("raw_products.type") + J2_ITEM_PROD, "true when product type = 'jaffle' (coalesced to false); attached to each order item by sku", "none",
  "How many food items were sold in total?", "select count(*) from js2.order_items where is_food_item"),
 # P06 mrr customer_revenue_by_month
 ("P06", "mrr", SUB, "one row per customer per month from the month of the customer's first start_date up to (excluding) the month of the last end_date, using a month spine; value = monthly_amount of the subscription period covering the month (start_date <= month < end_date or end_date null), else 0", "none (one row per customer-month)",
  "What was the total MRR in dollars in January 2019?", "select sum(mrr) from mrr.customer_revenue_by_month where date_month = date '2019-01-01'"),
 ("P06", "is_active", SUB, "true when the customer-month mrr > 0", "none",
  "How many customers were paying in March 2019?", "select count(*) from mrr.customer_revenue_by_month where date_month = date '2019-03-01' and is_active"),
 ("P06", "first_active_month", SUB, "earliest month in which the customer had mrr > 0", "window MIN(date_month) over the customer where active",
  "How many customers had their first paying month in 2018?", "select count(distinct customer_id) from mrr.customer_revenue_by_month where year(first_active_month) = 2018"),
 # P07 mrr mrr
 ("P07", "change_category", SUB, "customer-month rows plus one churn row (mrr 0, inactive) in the month after the last active month; compared with the previous month: 'new' in first active month, 'churn' when inactive after active, 'reactivation' when active after inactive, 'upgrade' / 'downgrade' by sign of mrr change", "window LAG per customer ordered by month",
  "How many customer churn events happened in 2019?", "select count(*) from mrr.mrr where change_category = 'churn' and year(date_month) = 2019"),
 ("P07", "renewal_amount", SUB, "LEAST(mrr, previous month mrr) including the appended churn rows", "window LAG per customer ordered by month",
  "What is the total renewal amount in dollars across all months of 2019?", "select sum(renewal_amount) from mrr.mrr where year(date_month) = 2019"),
 ("P07", "mrr_change", SUB, "mrr minus previous month mrr (previous defaults to 0), including the appended churn rows", "window LAG per customer ordered by month",
  "What was the net change in MRR in dollars in June 2019?", "select sum(mrr_change) from mrr.mrr where date_month = date '2019-06-01'"),
 # P08 attribution
 ("P08", "linear_revenue", c("customer_conversions.revenue") + ATTR, "sessions joined to the customer's conversion; only sessions started within 30 days before the conversion; revenue x (1 / number of such sessions)", "window COUNT(*) per customer",
  "Under linear attribution, how much revenue in dollars is credited to utm_source facebook_ads? Round to 2 decimals.", "select round(sum(linear_revenue), 2) from attr.attribution_touches where utm_source = 'facebook_ads'"),
 ("P08", "first_touch_revenue", c("customer_conversions.revenue") + ATTR, "sessions within 30 days before conversion; full revenue to the first session by started_at, 0 to others", "window ROW_NUMBER per customer ordered by started_at",
  "Under first-touch attribution, which utm_source receives the most revenue? Return the source and the amount in dollars.", "select utm_source, sum(first_touch_revenue) from attr.attribution_touches group by 1 order by 2 desc, 1 limit 1"),
 ("P08", "forty_twenty_forty_revenue", c("customer_conversions.revenue") + ATTR, "sessions within 30 days before conversion; 1 session = 100%, 2 sessions = 50/50, otherwise 40% first, 40% last, 20% split over the middle sessions; revenue x share", "window COUNT and ROW_NUMBER per customer",
  "Under 40-20-40 attribution, how much revenue in dollars is credited to utm_medium paid_social? Round to 2 decimals.", "select round(sum(forty_twenty_forty_revenue), 2) from attr.attribution_touches where utm_medium = 'paid_social'"),
 ("P08", "total_sessions", ATTR, "number of the customer's sessions that started within 30 days before the conversion", "window COUNT(*) per customer",
  "On average, how many sessions did a converting customer have in the 30 days before converting? Round to 2 decimals.", "select round(avg(t), 2) from (select customer_id, max(total_sessions) t from attr.attribution_touches group by 1)"),
 # M01 daily_line_output
 ("M01", "prod_date", M01K, KST + "; " + F, "GROUP BY key (line_code, prod_date)",
  "On which production date did line L1 produce the most good units?", "select prod_date from mfg.daily_line_output where line_code = 'L1' order by good_units desc, prod_date limit 1"),
 ("M01", "good_units", M01K + c("raw_prod_events.good_qty"), F + "; grouped by line and production day (" + KST + ")", "SUM(good_qty) per line per production day",
  "How many good units did line L2 produce on production day 2026-09-15?", "select good_units from mfg.daily_line_output where line_code = 'L2' and prod_date = date '2026-09-15'"),
 ("M01", "ng_units", M01K + c("raw_prod_events.ng_qty"), F + "; grouped by line and production day (" + KST + ")", "SUM(ng_qty) per line per production day",
  "How many NG units did line L3 produce in September 2026 production days?", "select sum(ng_units) from mfg.daily_line_output where line_code = 'L3' and prod_date between date '2026-09-01' and date '2026-09-30'"),
 ("M01", "yield_pct", M01K + c("raw_prod_events.good_qty", "raw_prod_events.ng_qty"), F + "; 100 x good / (good + ng), rounded to 1 decimal", "SUM(good_qty) and SUM(ng_qty) per line per production day",
  "What was line L1's yield percentage on production day 2026-10-01?", "select yield_pct from mfg.daily_line_output where line_code = 'L1' and prod_date = date '2026-10-01'"),
 ("M01", "avg_cycle_s", M01K + c("raw_prod_events.cycle_ms"), F + "; cycle_ms / 1000 (milliseconds to seconds), rounded to 2 decimals", "AVG(cycle_ms) per line per production day",
  "What was the average cycle time in seconds on line L2 on production day 2026-09-20?", "select avg_cycle_s from mfg.daily_line_output where line_code = 'L2' and prod_date = date '2026-09-20'"),
 # M02 equipment_availability
 ("M02", "planned_minutes", DT + c("raw_downtime.end_utc", "raw_downtime.is_planned"), "1440 minus planned stop minutes (end_utc - start_utc for is_planned stops) per equipment per production day (start_utc + 9h - 6h); only days with at least one downtime record; virtual equipment excluded", "SUM of planned stop minutes per equipment per production day",
  "What were the planned operating minutes of EQ01 on production day 2026-09-03?", "select planned_minutes from mfg.equipment_availability where equip_id = 'EQ01' and prod_date = date '2026-09-03'"),
 ("M02", "unplanned_downtime_min", DT + c("raw_downtime.end_utc", "raw_downtime.is_planned"), "minutes between start_utc and end_utc of stops with is_planned = false, by production day (start_utc + 9h - 6h); virtual equipment excluded", "SUM per equipment per production day",
  "How many minutes of unplanned downtime did EQ05 have in September 2026 production days?", "select sum(unplanned_downtime_min) from mfg.equipment_availability where equip_id = 'EQ05' and prod_date between date '2026-09-01' and date '2026-09-30'"),
 ("M02", "failure_count", DT + c("raw_downtime.is_planned"), "stops with is_planned = false, by production day (start_utc + 9h - 6h); virtual equipment excluded", "COUNT(*) FILTER (not planned) per equipment per production day",
  "How many unplanned stops did all equipment have in total in September 2026 production days?", "select sum(failure_count) from mfg.equipment_availability where prod_date between date '2026-09-01' and date '2026-09-30'"),
 ("M02", "availability_ratio", DT + c("raw_downtime.end_utc", "raw_downtime.is_planned"), "(1440 - planned stop min - unplanned downtime min) / (1440 - planned stop min), rounded to 4 decimals; only days with at least one downtime record; virtual equipment excluded", "SUM of planned and unplanned minutes per equipment per production day",
  "What was the average daily availability of EQ07? Round to 4 decimals.", "select round(avg(availability_ratio), 4) from mfg.equipment_availability where equip_id = 'EQ07'"),
 # M03 defect_pareto
 ("M03", "scrap_units", DEF, "defects joined to production events on event_id; " + F + "; disposition = 'scrap'", "SUM(qty) per defect_code",
  "Which defect code has the most scrapped units? Return the code and the number of units.", "select defect_code, scrap_units from mfg.defect_pareto order by scrap_units desc limit 1"),
 ("M03", "rework_units", DEF, "defects joined to production events on event_id; " + F + "; disposition = 'rework'", "SUM(qty) per defect_code",
  "How many units were sent to rework for defect code D01?", "select rework_units from mfg.defect_pareto where defect_code = 'D01'"),
 ("M03", "defect_rate_ppm", DEF + c("raw_prod_events.good_qty", "raw_prod_events.ng_qty"), "scrap units of the code / total produced units (good + ng over PROD events on non-virtual equipment) x 1,000,000, rounded to 1 decimal", "SUM(qty) per defect_code; SUM(good_qty + ng_qty) overall",
  "What is the scrap rate in ppm for defect code D02?", "select defect_rate_ppm from mfg.defect_pareto where defect_code = 'D02'"),
 ("M03", "pareto_rank", DEF, "rank of the defect code by scrap units descending (1 = most scrap)", "SUM(qty) per defect_code, then ranking",
  "Which defect code ranks third by scrapped units?", "select defect_code from mfg.defect_pareto where pareto_rank = 3"),
 ("M03", "cumulative_share", DEF, "running total of scrap units in rank order divided by total scrap units, rounded to 4 decimals", "SUM(qty) per defect_code, then running SUM",
  "What is the smallest number of defect codes that together account for at least 80% of scrapped units?", "select min(pareto_rank) from mfg.defect_pareto where cumulative_share >= 0.8"),
 # M04 material_consumption
 ("M04", "consumed_kg", WOJ + c("raw_material_usage.used_g"), "used_g / 1000 (grams to kilograms); work orders joined to products", "SUM(used_g) per work order",
  "How many kilograms of material did work order WO0010 consume?", "select consumed_kg from mfg.material_consumption where work_order = 'WO0010'"),
 ("M04", "lots_used", WOJ + c("raw_material_usage.lot_id"), "distinct material lots used by the work order", "COUNT(DISTINCT lot_id) per work order",
  "How many work orders used more than 2 different material lots?", "select count(*) from mfg.material_consumption where lots_used > 2"),
 ("M04", "theoretical_kg", WOJ + STG + c("raw_prod_events.good_qty", "raw_prod_events.work_order", "raw_products.std_weight_g"), "good units (" + F + ") x product std_weight_g / 1000", "SUM(good_qty) per work order",
  "What is the total theoretical material weight in kg of the good output of product P-200?", "select sum(theoretical_kg) from mfg.material_consumption where product_code = 'P-200'"),
 ("M04", "loss_ratio", WOJ + STG + c("raw_prod_events.good_qty", "raw_prod_events.work_order", "raw_products.std_weight_g", "raw_material_usage.used_g"), "1 - theoretical_kg / consumed_kg, rounded to 4 decimals (theoretical = good units x std_weight_g / 1000; consumed = used_g / 1000)", "SUM(good_qty) and SUM(used_g) per work order",
  "How many work orders have a material loss ratio above 0.5?", "select count(*) from mfg.material_consumption where loss_ratio > 0.5"),
 # M05 shift_kpi
 ("M05", "shift_date", SHIFT, "local time = ts_utc + 9 hours; shift A 06-14, B 14-22, C 22-06; events before 06:00 local belong to the previous day's C shift; " + F, "GROUP BY key (shift_date, shift_code)",
  "On which shift date did shift C produce the most good units?", "select shift_date from mfg.shift_kpi where shift_code = 'C' order by good_units desc, shift_date limit 1"),
 ("M05", "shift_code", SHIFT, "local time = ts_utc + 9 hours; A for 06:00-14:00, B for 14:00-22:00, C for 22:00-06:00 local; " + F, "GROUP BY key (shift_date, shift_code)",
  "Which shift (A, B or C) produced the most good units over the whole period?", "select shift_code from mfg.shift_kpi group by 1 order by sum(good_units) desc limit 1"),
 ("M05", "output_per_hour", SHIFT + c("raw_prod_events.good_qty"), "good units of the shift / 8 hours, rounded to 1 decimal; shift by local time (ts_utc + 9h); " + F, "SUM(good_qty) per shift date and shift",
  "What was the output per hour of shift C on shift date 2026-09-12?", "select output_per_hour from mfg.shift_kpi where shift_code = 'C' and shift_date = date '2026-09-12'"),
 ("M05", "ng_ratio", SHIFT + c("raw_prod_events.good_qty", "raw_prod_events.ng_qty"), "ng / (good + ng) of the shift, rounded to 4 decimals; shift by local time (ts_utc + 9h); " + F, "SUM(good_qty) and SUM(ng_qty) per shift date and shift",
  "What was the NG ratio of shift B on shift date 2026-09-30?", "select ng_ratio from mfg.shift_kpi where shift_code = 'B' and shift_date = date '2026-09-30'"),
 # M06 work_order_status
 ("M06", "completed_qty", WOS, F + "; work orders left-joined, 0 when no production", "SUM(good_qty) per work order",
  "How many good units have been completed for work order WO0042?", "select completed_qty from mfg.work_order_status where work_order = 'WO0042'"),
 ("M06", "remaining_qty", WOS + c("raw_work_orders.planned_qty"), "GREATEST(planned_qty - completed good units, 0); " + F, "SUM(good_qty) per work order",
  "What is the total remaining quantity across all customer tier A work orders?", "select sum(remaining_qty) from mfg.work_order_status where customer_tier = 'A'"),
 ("M06", "completion_pct", WOS + c("raw_work_orders.planned_qty"), "100 x completed good units / planned_qty, rounded to 1 decimal, capped at 100; " + F, "SUM(good_qty) per work order",
  "How many work orders are fully complete?", "select count(*) from mfg.work_order_status where completion_pct >= 100"),
 ("M06", "first_pass_yield", WOS + c("raw_prod_events.ng_qty"), "good / (good + ng), rounded to 4 decimals; " + F, "SUM(good_qty) and SUM(ng_qty) per work order",
  "What is the first-pass yield of work order WO0007?", "select first_pass_yield from mfg.work_order_status where work_order = 'WO0007'"),
 ("M06", "is_late", WOS + c("raw_work_orders.planned_qty", "raw_work_orders.due_date", "raw_prod_events.ts_utc"), "if not complete (good units < planned_qty): due_date before 2026-10-15; if complete: last production day (ts_utc + 9h - 6h) after due_date; " + F, "SUM(good_qty) and MAX(production day) per work order",
  "How many customer tier A work orders are late?", "select count(*) from mfg.work_order_status where customer_tier = 'A' and is_late"),
 # M07 supplier_quality
 ("M07", "lots_received", c("raw_material_lots.supplier_id"), "material lot rows per supplier", "COUNT(*) per supplier",
  "How many material lots did supplier S02 deliver?", "select lots_received from mfg.supplier_quality where supplier_id = 'S02'"),
 ("M07", "avg_lot_weight_kg", c("raw_material_lots.supplier_id", "raw_material_lots.weight_g"), "weight_g / 1000 (grams to kilograms), rounded to 1 decimal", "AVG(weight_g) per supplier",
  "What is the average lot weight in kg delivered by supplier S03?", "select avg_lot_weight_kg from mfg.supplier_quality where supplier_id = 'S03'"),
 ("M07", "scrap_per_ton", c("raw_defects.qty", "raw_defects.disposition", "raw_defects.event_id", "raw_prod_events.event_id", "raw_prod_events.work_order") + STG + c("raw_material_usage.used_g", "raw_material_usage.work_order", "raw_material_usage.lot_id", "raw_material_lots.lot_id", "raw_material_lots.supplier_id", "raw_material_lots.weight_g"), "scrap units of each work order (disposition = 'scrap', " + F + ") attributed to suppliers by their share of used_g in that work order, divided by the supplier's received weight in tonnes (weight_g / 1e6), rounded to 2 decimals", "SUM of scrap per work order; SUM of attributed scrap per supplier; SUM(weight_g) per supplier",
  "Which supplier has the highest scrap per tonne of received material? Return the supplier and the value.", "select supplier_id, scrap_per_ton from mfg.supplier_quality order by scrap_per_ton desc limit 1"),
]

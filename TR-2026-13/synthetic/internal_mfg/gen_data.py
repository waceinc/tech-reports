"""사내 합성 제조 데이터 — 시드 고정(42). 실제 고객 · 설비 값 없음."""
import random, datetime as dt, sys, duckdb
R = random.Random(42)
con = duckdb.connect(sys.argv[1])
con.execute("create schema if not exists mfg")
T0 = dt.datetime(2026, 9, 1, 0, 0)  # UTC
DAYS = 45
lines = ["L1", "L2", "L3"]
equip = []
for i in range(1, 13):
    equip.append((f"EQ{i:02d}", lines[(i - 1) % 3], R.choice(["press", "weld", "assembly"]), (T0 - dt.timedelta(days=R.randint(100, 900))).date(), i in (11, 12)))
con.execute("create table mfg.raw_equipment(equip_id varchar, line_code varchar, equip_type varchar, installed_on date, is_virtual boolean)")
con.executemany("insert into mfg.raw_equipment values (?,?,?,?,?)", equip)
products = [("P-100", 850), ("P-200", 1240), ("P-300", 430)]
con.execute("create table mfg.raw_products(product_code varchar, std_weight_g integer)")
con.executemany("insert into mfg.raw_products values (?,?)", products)
wos = []
for w in range(1, 91):
    pc = R.choice(products)[0]
    due = (T0 + dt.timedelta(days=R.randint(3, DAYS + 5))).date()
    wos.append((f"WO{w:04d}", pc, R.randint(800, 4000), due, R.choice(["A", "B", "C"])))
con.execute("create table mfg.raw_work_orders(work_order varchar, product_code varchar, planned_qty integer, due_date date, customer_tier varchar)")
con.executemany("insert into mfg.raw_work_orders values (?,?,?,?,?)", wos)
ev, dfx, eid, did = [], [], 0, 0
for e in equip:
    for d in range(DAYS):
        for slot in range(0, 1440, 20):
            if R.random() < 0.12: continue
            ts = T0 + dt.timedelta(days=d, minutes=slot + R.randint(0, 19), seconds=R.randint(0, 59))
            mode = R.choices(["PROD", "TEST", "SETUP"], [0.88, 0.07, 0.05])[0]
            wo = wos[(d * 2 + slot // 480 + int(e[0][2:])) % len(wos)][0]
            good = R.randint(2, 6) if mode == "PROD" else R.randint(0, 1)
            ng = R.choices([0, 1, 2], [0.85, 0.12, 0.03])[0]
            eid += 1
            ev.append((eid, e[0], ts, wo, good, ng, R.randint(9000, 26000), mode))
            if ng:
                did += 1
                dfx.append((did, eid, R.choices(["D01", "D02", "D03", "D04", "D05", "D06"], [0.35, 0.25, 0.15, 0.12, 0.08, 0.05])[0], ng, R.choices(["scrap", "rework"], [0.6, 0.4])[0]))
con.execute("create table mfg.raw_prod_events(event_id integer, equip_id varchar, ts_utc timestamp, work_order varchar, good_qty integer, ng_qty integer, cycle_ms integer, run_mode varchar)")
con.executemany("insert into mfg.raw_prod_events values (?,?,?,?,?,?,?,?)", ev)
con.execute("create table mfg.raw_defects(defect_id integer, event_id integer, defect_code varchar, qty integer, disposition varchar)")
con.executemany("insert into mfg.raw_defects values (?,?,?,?,?)", dfx)
dts, k = [], 0
for e in equip:
    for d in range(DAYS):
        if R.random() < 0.5:
            k += 1; s = T0 + dt.timedelta(days=d, hours=R.choice([5, 13, 21]))
            dts.append((k, e[0], s, s + dt.timedelta(minutes=30), "PM", True))
        for _ in range(R.choices([0, 1, 2], [0.6, 0.3, 0.1])[0]):
            k += 1; s = T0 + dt.timedelta(days=d, minutes=R.randint(0, 1380))
            dts.append((k, e[0], s, s + dt.timedelta(minutes=R.randint(5, 95)), R.choice(["JAM", "ELEC", "TOOL", "MAT"]), False))
con.execute("create table mfg.raw_downtime(downtime_id integer, equip_id varchar, start_utc timestamp, end_utc timestamp, reason_code varchar, is_planned boolean)")
con.executemany("insert into mfg.raw_downtime values (?,?,?,?,?,?)", dts)
lots, n = [], 0
for s in ["S01", "S02", "S03", "S04"]:
    for _ in range(R.randint(8, 14)):
        n += 1
        lots.append((f"LOT{n:03d}", R.choice(["STEEL-A", "STEEL-B", "RESIN"]), R.randint(400, 1200) * 1000, T0 + dt.timedelta(days=R.randint(-10, DAYS - 5), hours=R.randint(0, 23)), s))
con.execute("create table mfg.raw_material_lots(lot_id varchar, material_code varchar, weight_g integer, received_utc timestamp, supplier_id varchar)")
con.executemany("insert into mfg.raw_material_lots values (?,?,?,?,?)", lots)
use, u = [], 0
for w in wos:
    for lot in R.sample(lots, R.randint(1, 3)):
        u += 1; use.append((u, w[0], lot[0], R.randint(600, 1500) * 1000))
con.execute("create table mfg.raw_material_usage(usage_id integer, work_order varchar, lot_id varchar, used_g integer)")
con.executemany("insert into mfg.raw_material_usage values (?,?,?,?)", use)
for t in ["raw_equipment", "raw_products", "raw_work_orders", "raw_prod_events", "raw_defects", "raw_downtime", "raw_material_lots", "raw_material_usage"]:
    print(t, con.execute(f"select count(*) from mfg.{t}").fetchone()[0])

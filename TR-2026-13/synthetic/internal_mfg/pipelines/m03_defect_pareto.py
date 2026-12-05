# target: mfg.defect_pareto
import duckdb

def build(con: duckdb.DuckDBPyConnection) -> None:
    produced = con.execute(
        "select sum(good_qty + ng_qty) from mfg.stg_prod_events where run_mode = 'PROD'"
    ).fetchone()[0]
    rows = con.execute(
        """
        select d.defect_code, d.disposition, sum(d.qty)
        from mfg.raw_defects d
        join mfg.stg_prod_events e on e.event_id = d.event_id
        where e.run_mode = 'PROD'
        group by 1, 2
        """
    ).fetchall()
    agg = {}
    for code, disp, qty in rows:
        a = agg.setdefault(code, {"scrap": 0, "rework": 0})
        a[disp] += qty
    ordered = sorted(agg.items(), key=lambda kv: -kv[1]["scrap"])
    total_scrap = sum(v["scrap"] for _, v in ordered)
    out, running = [], 0
    for rank, (code, v) in enumerate(ordered, start=1):
        running += v["scrap"]
        out.append((
            code,
            v["scrap"],
            v["rework"],
            round(v["scrap"] / produced * 1_000_000, 1),
            rank,
            round(running / total_scrap, 4),
        ))
    con.execute("create or replace table mfg.defect_pareto(defect_code varchar, scrap_units bigint, rework_units bigint, defect_rate_ppm double, pareto_rank integer, cumulative_share double)")
    con.executemany("insert into mfg.defect_pareto values (?,?,?,?,?,?)", out)

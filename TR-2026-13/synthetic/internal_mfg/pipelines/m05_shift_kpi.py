# target: mfg.shift_kpi
import datetime as dt
import duckdb

SHIFTS = (("A", 6, 14), ("B", 14, 22), ("C", 22, 30))

def shift_of(ts_local: dt.datetime):
    h = ts_local.hour if ts_local.hour >= 6 else ts_local.hour + 24
    for code, start, end in SHIFTS:
        if start <= h < end:
            day = ts_local.date() if ts_local.hour >= 6 else ts_local.date() - dt.timedelta(days=1)
            return code, day
    raise ValueError(ts_local)

def build(con: duckdb.DuckDBPyConnection) -> None:
    acc = {}
    for ts_local, good, ng in con.execute(
        "select ts_local, good_qty, ng_qty from mfg.stg_prod_events where run_mode = 'PROD'"
    ).fetchall():
        key = shift_of(ts_local)
        a = acc.setdefault(key, [0, 0])
        a[0] += good
        a[1] += ng
    out = []
    for (code, day), (good, ng) in sorted(acc.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        out.append((day, code, good, round(good / 8, 1), round(ng / (good + ng), 4)))
    con.execute("create or replace table mfg.shift_kpi(shift_date date, shift_code varchar, good_units bigint, output_per_hour double, ng_ratio double)")
    con.executemany("insert into mfg.shift_kpi values (?,?,?,?,?)", out)

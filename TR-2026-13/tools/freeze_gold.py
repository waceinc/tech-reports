import json, hashlib, pathlib, duckdb, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gold_spec import P, T
E = pathlib.Path(__file__).resolve().parent.parent
con = duckdb.connect(str(E / "work/e1.duckdb"), read_only=True)
items, bad = [], 0
for i, (pid, col, src, tr, ag, q, sql) in enumerate(T, 1):
    p = P[pid]
    cols = {r[0] for r in con.execute("select column_name from information_schema.columns where table_schema=? and table_name=?", [p["schema"], p["target"]]).fetchall()}
    try:
        res = [list(map(str, r)) for r in con.execute(sql).fetchall()]
    except Exception as ex:
        res = None; print("[FAIL]", pid, col, ex); bad += 1
    ok = res and all(v not in ("None", "nan") for r in res for v in r)
    if col not in cols: print("[FAIL] 컬럼 없음", pid, col); bad += 1
    if not ok: print("[FAIL] 빈 답", pid, col, res); bad += 1
    items.append(dict(qid=f"Q{i:02d}", pipeline=pid, column=col, data=p["data"], schema=p["schema"], target_table=p["target"], gold=dict(source_tables=sorted({s.split('.')[0] for s in src}), source_columns=sorted(set(src)), transformation=tr, aggregation=ag), question=q, gold_sql=sql, gold_result=res))
out = dict(pipelines=P, items=items)
b = json.dumps(out, ensure_ascii=False, indent=1).encode()
(E / "work/gold.json").write_bytes(b)
print(f"항목 {len(items)} · 파이프라인 {len(P)} · 실패 {bad} · sha256 {hashlib.sha256(b).hexdigest()[:16]}")
for it in items: print(it["qid"], it["pipeline"], it["column"], it["gold_result"][:2])

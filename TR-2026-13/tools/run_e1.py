"""E1 실행기 — 출처 추출(2 모델 x 3회 x 60) · SQL 생성(2 모델 x 3 비교군 x 3회 x 60). 결과는 work/calls.jsonl 에 쌓고 이미 있는 호출은 건너뛴다."""
import json, pathlib, re, subprocess, sys, time, os, signal, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
import duckdb
E = pathlib.Path(__file__).resolve().parent.parent
G = json.loads((E / "work/gold.json").read_text())
ITEMS = G["items"]; PIPES = G["pipelines"]
OUT = E / "work/calls.jsonl"
LOCK = threading.Lock()
MODELS = {"spark": "qwen3.8:27b", "claude": "claude-sonnet-5-5"}
RUNS = [1, 2, 3]
EXTRACT_SYS = """You are a data lineage analyst. You read data pipeline code (SQL, dbt Jinja SQL, Python) and recover the lineage of one target column.
Return ONLY a JSON object with exactly these keys:
- "source_tables": list of the source (raw / seed) table names the target value depends on, without schema prefix.
- "source_columns": list of "table.column" for every source-table column that affects the target value: value inputs, filter conditions, join keys, and grouping / partition / ordering keys. Use raw source tables only (not intermediate models or CTEs).
- "transformation": one or two sentences describing how source values are converted, filtered and joined to produce the value (units, casts, conditions, time shifts).
- "aggregation": the aggregation that produces the value (e.g. "SUM per customer", "window ROW_NUMBER per customer", "none")."""
SQL_SYS = """You are a data analyst writing DuckDB SQL. Answer the question with one SQL query.
Rules: qualify every table with its schema; return only the columns the question asks for; do not add explanations.
Reply with the SQL inside a single ```sql code block."""

def done_keys():
    s = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            try: s.add(json.loads(line)["key"])
            except Exception: pass
    return s

def record(rec):
    with LOCK:
        with OUT.open("a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def call_spark(system, user):
    body = json.dumps({"model": MODELS["spark"], "think": False, "stream": False,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    t = time.time()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2400) as r: d = json.loads(r.read())
    return dict(text=d["message"]["content"], sec=round(time.time() - t, 2), in_tok=d.get("prompt_eval_count"), out_tok=d.get("eval_count"), usd=0.0)

def call_claude(system, user):
    t = time.time()
    p = subprocess.Popen(["claude", "-p", "--model", MODELS["claude"], "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                          "--no-session-persistence", "--system-prompt", system, "--output-format", "json"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(E / "work"), start_new_session=True)
    try:
        out, err = p.communicate(user, timeout=600)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.wait(); raise RuntimeError("claude timeout")
    d = json.loads(out)
    if d.get("is_error"): raise RuntimeError(str(d.get("result"))[:300])
    u = d.get("usage", {})
    return dict(text=d["result"], sec=round(time.time() - t, 2), in_tok=(u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0), out_tok=u.get("output_tokens"), usd=d.get("total_cost_usd"))

CALL = {"spark": call_spark, "claude": call_claude}

def pipeline_code(pid):
    parts = []
    for f in PIPES[pid]["files"]:
        parts.append(f"=== file: {f} ===\n" + (E / "src" / f).read_text())
    return "\n\n".join(parts)

def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    try: return json.loads(m.group(0)) if m else None
    except Exception: return None

con_lock = threading.Lock()
CON = duckdb.connect(str(E / "work/e1.duckdb"), read_only=True)
def schema_text(schema):
    with con_lock:
        rows = CON.cursor().execute("select table_name, column_name, data_type from information_schema.columns where table_schema=? order by table_name, ordinal_position", [schema]).fetchall()
    tabs = {}
    for t, c, ty in rows: tabs.setdefault(t, []).append(f"{c} {ty}")
    return f"Schema `{schema}` (DuckDB):\n" + "\n".join(f"- {schema}.{t}({', '.join(cs)})" for t, cs in tabs.items())

def run_sql(sql):
    with con_lock:
        try:
            cur = CON.cursor(); cur.execute("set statement_timeout='30s'") if False else None
            return [list(map(str, r)) for r in cur.execute(sql).fetchmany(200)], None
        except Exception as ex:
            return None, str(ex)[:500]

def extract_sql(text):
    m = re.search(r"```sql\s*(.*?)```", text, re.S | re.I) or re.search(r"```\s*(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip().rstrip(";")

def job_extract(model, run, it):
    key = f"ext|{model}|{run}|{it['qid']}"
    user = f"Target column: {it['target_table']}.{it['column']}\n\nPipeline code:\n\n{pipeline_code(it['pipeline'])}"
    r = CALL[model](EXTRACT_SYS, user)
    record(dict(key=key, kind="ext", model=model, run=run, qid=it["qid"], parsed=parse_json(r["text"]), **r))

def lineage_block(lins):
    return "Data lineage of the columns of the related table (where each column comes from):\n" + json.dumps(lins, ensure_ascii=False, indent=1)

def job_sql(model, run, cond, it, ext):
    key = f"sql|{model}|{run}|{cond}|{it['qid']}"
    ctx = schema_text(it["schema"])
    if cond in ("b", "c"):
        lins = []
        for o in ITEMS:
            if o["pipeline"] != it["pipeline"]: continue
            L = o["gold"] if cond == "c" else (ext.get((model, run, o["qid"])) or {})
            lins.append({"column": f"{o['schema']}.{o['target_table']}.{o['column']}", **{k: L.get(k) for k in ("source_tables", "source_columns", "transformation", "aggregation")}})
        ctx += "\n\n" + lineage_block(lins)
    user = f"{ctx}\n\nQuestion: {it['question']}"
    r = CALL[model](SQL_SYS, user)
    sql = extract_sql(r["text"]); res, err = run_sql(sql)
    tries = [dict(sql=sql, err=err, **{k: r[k] for k in ("sec", "in_tok", "out_tok", "usd")})]
    if err:
        r2 = CALL[model](SQL_SYS, user + f"\n\nYour previous SQL:\n```sql\n{sql}\n```\nfailed with error:\n{err}\nFix it.")
        sql = extract_sql(r2["text"]); res, err = run_sql(sql)
        tries.append(dict(sql=sql, err=err, **{k: r2[k] for k in ("sec", "in_tok", "out_tok", "usd")}))
    record(dict(key=key, kind="sql", model=model, run=run, cond=cond, qid=it["qid"], result=res, err=err, tries=tries))

def safe(fn, *a):
    for attempt in range(3):
        try: return fn(*a)
        except Exception as ex:
            qid = next((x['qid'] for x in a if isinstance(x, dict) and 'qid' in x), ''); print(f"[재시도 {attempt+1}] {fn.__name__} {a[:3]} {qid}: {type(ex).__name__} {str(ex)[:200]}", flush=True); time.sleep(10)
    print(f"[FAIL] {fn.__name__} {a[:3]}", flush=True)

def load_ext():
    ext = {}
    for line in OUT.read_text().splitlines() if OUT.exists() else []:
        d = json.loads(line)
        if d["kind"] == "ext": ext[(d["model"], d["run"], d["qid"])] = d["parsed"]
    return ext

def phase(model, workers):
    have = done_keys()
    jobs = [(model, r, it) for r in RUNS for it in ITEMS if f"ext|{model}|{r}|{it['qid']}" not in have]
    print(f"[{model}] 추출 남은 {len(jobs)}", flush=True)
    with ThreadPoolExecutor(workers) as ex: list(ex.map(lambda j: safe(job_extract, *j), jobs))
    ext = load_ext(); have = done_keys()
    jobs = [(model, r, c, it, ext) for r in RUNS for c in "abc" for it in ITEMS if f"sql|{model}|{r}|{c}|{it['qid']}" not in have]
    print(f"[{model}] SQL 남은 {len(jobs)}", flush=True)
    with ThreadPoolExecutor(workers) as ex: list(ex.map(lambda j: safe(job_sql, *j), jobs))
    print(f"[{model}] 끝", flush=True)

if __name__ == "__main__":
    which = sys.argv[1:] or ["claude", "spark"]
    if "--probe" in which:
        it = ITEMS[0]; job_extract("claude", 0, it); job_extract("spark", 0, it)
        ext = load_ext(); job_sql("claude", 0, "b", it, ext); job_sql("spark", 0, "b", it, ext); sys.exit()
    ths = [threading.Thread(target=phase, args=(m, 4 if m == "claude" else 1)) for m in which]
    [t.start() for t in ths]; [t.join() for t in ths]

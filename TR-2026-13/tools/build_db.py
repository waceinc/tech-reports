"""공개 dbt 예제 4개를 jinja 대체 함수로 풀어 DuckDB 한 파일에 올린다(프로젝트마다 스키마 하나)."""
import duckdb, jinja2, pathlib, re, sys
E = pathlib.Path(__file__).resolve().parent.parent
SRC = E / "src"
DB = E / "work" / "e1.duckdb"
PROJ = {  # 스키마: (폴더, 원천 CSV 폴더, 모델 폴더)
    "js1": ("jaffle_shop", "seeds", "models"),
    "js2": ("jaffle-shop", "seeds/jaffle-data", "models"),
    "mrr": ("mrr-playbook", "data", "models"),
    "attr": ("attribution-playbook", "data", "models"),
}
class NS:  # dbt.* / dbt_utils.* 대체
    def __init__(s, **kw): s.__dict__.update(kw)
def date_trunc(p, c): return f"date_trunc('{p}', {c})"
def surrogate_key(*cols):
    if len(cols)==1 and isinstance(cols[0], (list,tuple)): cols=cols[0]
    return _sk(cols)
def _sk(cols): return "md5(" + " || '-' || ".join(f"coalesce(cast({c} as varchar),'')" for c in cols) + ")"
def date_spine(datepart, start_date, end_date):
    return f"select unnest(generate_series(cast({start_date} as date), cast({end_date} as date) - interval 1 {datepart}, interval 1 {datepart})) as date_{datepart}"
def dialect(sql):
    """스노우플레이크 dateadd(part, n, x) -> DuckDB 간격 더하기(원문 의미 그대로)."""
    return re.sub(r"dateadd\(\s*(\w+?)s?\s*,\s*(-?\d+)\s*,\s*([\w\.]+)\s*\)", lambda m: f"({m.group(3)} + interval ({m.group(2)}) {m.group(1)})", sql)
def run(schema_only=False):
    if DB.exists(): DB.unlink()
    con = duckdb.connect(str(DB))
    for sch, (folder, seeddir, modeldir) in PROJ.items():
        con.execute(f"create schema {sch}")
        for csv in sorted((SRC / folder / seeddir).glob("*.csv")):
            con.execute(f"create table {sch}.{csv.stem} as select * from read_csv_auto('{csv}', header=true, delim=',', null_padding=true)")
        models = {p.stem: p for p in (SRC / folder / modeldir).rglob("*.sql")}
        env = jinja2.Environment()
        g = dict(
            ref=lambda m: f"{sch}.{m}", source=lambda a, b: f"{sch}.{b}",
            cents_to_dollars=lambda c, scale=2: f"round(cast({c} as decimal(16,2)) / 100, {scale})",
            dbt=NS(date_trunc=date_trunc, date_spine=date_spine), dbt_utils=NS(surrogate_key=surrogate_key, generate_surrogate_key=surrogate_key, date_spine=date_spine),
            config=lambda **k: "", var=lambda k, d=None: d, target=NS(type="duckdb"),
        )
        done, pending = set(), dict(models)
        for _ in range(20):
            for name, p in list(pending.items()):
                deps = set(re.findall(r"ref\(\s*['\"](\w+)['\"]", p.read_text()))
                if not (deps & set(models)) <= done: continue
                try:
                    sql = dialect(env.from_string(p.read_text()).render(**g))
                    con.execute(f"create view {sch}.{name} as {sql}")
                    n = con.execute(f"select count(*) from {sch}.{name}").fetchone()[0]
                    print(f"[OK] {sch}.{name} {n}")
                except Exception as ex:
                    print(f"[FAIL] {sch}.{name}: {str(ex)[:300]}")
                done.add(name); pending.pop(name)
        for n in pending: print(f"[못 봄] {sch}.{n} 의존 미해결")
    con.close()


def build_internal():
    import importlib.util, subprocess
    pdir = SRC / "internal_mfg"
    subprocess.run([sys.executable, "-I", str(pdir / "gen_data.py"), str(DB)], check=True, capture_output=True)
    con = duckdb.connect(str(DB))
    for f in sorted(p for p in (pdir / "pipelines").iterdir() if p.suffix in (".sql", ".py")):
        if f.suffix == ".sql":
            con.execute(f.read_text())
        elif f.suffix == ".py":
            spec = importlib.util.spec_from_file_location(f.stem, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.build(con)
        t = re.search(r"target: (\S+)", f.read_text()).group(1)
        print(f"[OK] {t} {con.execute(f'select count(*) from {t}').fetchone()[0]}")
    con.close()
if __name__ == "__main__":
    run(); build_internal()

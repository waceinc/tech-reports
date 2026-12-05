#!/usr/bin/env python3
"""TR-2026-13: rebuild the evaluation database from the public sources and restore the redacted values.

Needs git, network access to github.com, and Python with duckdb==2.0.1 and jinja2 (the run used Python 3.15.2,
duckdb 2.0.1, jinja2 3.1.6). Steps:
 1. lay out a work folder like the original run: tools/, src/internal_mfg/ (from this bundle) and src/<repo>/
    (git clone of the four dbt Labs example repositories at the commits in data/sources.json);
 2. run tools/build_db.py (DuckDB file work/e1.duckdb) and tools/freeze_gold.py (work/gold.json) unchanged;
 3. compare the rebuilt gold answers with the released ones (redacted answers: with their hashes);
 4. re-execute the final SQL of every redacted call, compare the rows with the released hashes and write
    work/calls.jsonl with the rows restored.
Comparisons are made byte for byte and after the scorer's normalisation (numbers rounded to two decimals, midnight
timestamps as dates, case ignored, row and column order ignored). DuckDB sums floating-point values in parallel,
so the last digits of a float sum can differ between builds (observed on one gold answer: 146784.72000000012 vs
146784.71999999986); this does not change any outcome.
Afterwards: python3 scripts/check.py --gold <work>/work/gold.json --calls <work>/work/calls.jsonl --out <file>
"""
import argparse, gzip, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
def sha(b): return hashlib.sha256(b).hexdigest()
MIDNIGHT = re.compile(r"\d{4}-\d{2}-\d{2} 00:00:00(\.0+)?")
def norm_cell(v):
    v = str(v).strip()
    if MIDNIGHT.fullmatch(v): v = v[:10]
    try: x = float(v)
    except ValueError: return v.lower()
    if v.lower() in ("nan", "inf", "-inf"): return v.lower()
    return "%.2f" % round(x, 2)
def hashes(rows):
    return dict(exact=sha(json.dumps(rows, ensure_ascii=False).encode()),
                normalized=sha(json.dumps(sorted(sorted(norm_cell(v) for v in r) for r in rows), ensure_ascii=False).encode()))
def norm_rows(rows): return sorted(sorted(norm_cell(v) for v in r) for r in rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", help="empty or new folder (default: a new temporary folder)")
    a = ap.parse_args()
    W = pathlib.Path(a.work) if a.work else pathlib.Path(tempfile.mkdtemp(prefix="tr13-rehydrate-"))
    W.mkdir(parents=True, exist_ok=True)
    if any(W.iterdir()): raise SystemExit(f"{W} is not empty")
    src = json.loads((HERE / "data/sources.json").read_text(encoding="utf-8"))
    shutil.copytree(HERE / "tools", W / "tools")
    shutil.copytree(HERE / "synthetic/internal_mfg", W / "src/internal_mfg")
    (W / "work").mkdir()
    for r in src["repositories"]:
        d = W / "src" / r["name"]
        subprocess.run(["git", "clone", "--quiet", r["url"] + ".git", str(d)], check=True)
        subprocess.run(["git", "-C", str(d), "checkout", "--quiet", r["commit"]], check=True)
    py = sys.executable
    subprocess.run([py, "-I", str(W / "tools/build_db.py")], check=True, capture_output=True)
    subprocess.run([py, "-I", str(W / "tools/freeze_gold.py")], check=True, capture_output=True)
    g_bytes = (W / "work/gold.json").read_bytes()
    gold_new = json.loads(g_bytes)["items"]
    gold_pub = json.loads((HERE / "data/gold_public.json").read_text(encoding="utf-8"))["items"]
    g_exact = sha(g_bytes) == src["original_sha256"]["work/gold.json"]
    g_same, g_bad = 0, []
    for n, p in zip(gold_new, gold_pub):
        rest_same = all(n[k] == p[k] for k in n if k != "gold_result")
        if p["gold_result"] is not None: ok = norm_rows(n["gold_result"]) == norm_rows(p["gold_result"])
        else: ok = hashes(n["gold_result"])["normalized"] == p["gold_result_redacted"]["sha256_normalized"]
        if ok and rest_same: g_same += 1
        else: g_bad.append(p["qid"])
    print(f"gold.json: byte-identical to the frozen original: {g_exact}; {g_same}/{len(gold_pub)} answers equal after normalisation; differing: {g_bad}")
    import duckdb
    con = duckdb.connect(str(W / "work/e1.duckdb"), read_only=True)
    for schema in ("js1", "js2", "mrr", "attr", "mfg"):
        rel = dict(con.execute("select table_type, count(*) from information_schema.tables where table_schema=? group by 1", [schema]).fetchall())
        ncol = con.execute("select count(*) from information_schema.columns where table_schema=?", [schema]).fetchone()[0]
        print(f"schema {schema}: {rel.get('BASE TABLE', 0)} tables, {rel.get('VIEW', 0)} views, {ncol} columns (what condition (a) shows)")
    out, exact, normed, bad = [], 0, 0, []
    for line in gzip.decompress((HERE / "results/calls_public.jsonl.gz").read_bytes()).decode().splitlines():
        c = json.loads(line)
        rr = c.pop("result_redacted", None)
        if rr is not None and rr["executed"]:
            try:
                rows = [list(map(str, x)) for x in con.cursor().execute(c["tries"][-1]["sql"]).fetchmany(200)]
            except Exception as ex:
                rows = None
            h = hashes(rows) if rows is not None else {}
            if h.get("exact") == rr["sha256_exact"]: exact += 1
            elif h.get("normalized") == rr["sha256_normalized"]: normed += 1
            else: bad.append(c["key"])
            c["result"] = rows
        out.append(json.dumps(c, ensure_ascii=False))
    data = ("\n".join(out) + "\n").encode()
    (W / "work/calls.jsonl").write_bytes(data)
    print(f"redacted SQL results: {exact} byte-identical, {normed} equal after normalisation, {len(bad)} different {bad[:10]}")
    print("calls.jsonl byte-identical to the original:", sha(data) == src["original_sha256"]["work/calls.jsonl"])
    print("work folder:", W)
    print(f"next: python3 {HERE / 'scripts/check.py'} --gold {W / 'work/gold.json'} --calls {W / 'work/calls.jsonl'} --out <file>")
    sys.exit(0 if not g_bad and not bad else 1)

if __name__ == "__main__":
    main()

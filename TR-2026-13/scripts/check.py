#!/usr/bin/env python3
"""TR-2026-13 independent check (standard library only; does not import tools/score_e1.py).

Recomputes every extraction, SQL-accuracy, paired-difference, bootstrap-interval, rating and cost value from the
released per-call records and compares it with the official scorer output results/scores.json.

Bundle mode (default): reads data/gold_public.json and results/calls_public.jsonl.gz. For the 22 questions on the
three unlicensed dbt Labs repositories the result rows are not in the bundle; their outcome is taken from the
`result_redacted.match_by_official_scorer` flag, and every other outcome is recomputed from the rows.
Full mode: --gold work/gold.json --calls work/calls.jsonl as rebuilt by scripts/rehydrate.py; every outcome is
recomputed from rows and the released flags are cross-checked.
"""
import argparse, collections, gzip, json, math, pathlib, random, re, sys

HERE = pathlib.Path(__file__).resolve().parent.parent
MODELS, CONDS, SUBSETS = ("spark", "claude"), ("a", "b", "c"), ("all", "public", "synthetic")

def norm_col(s):
    s = str(s).strip().strip('"`').lower()
    parts = s.split(".")
    return ".".join(parts[-2:]) if len(parts) > 1 else s

def norm_table(s):
    return str(s).lower().split(".")[-1]

MIDNIGHT = re.compile(r"\d{4}-\d{2}-\d{2} 00:00:00(\.0+)?")
def norm_cell(v):
    v = str(v).strip()
    if MIDNIGHT.fullmatch(v):
        v = v[:10]
    try:
        x = float(v)
    except ValueError:
        return v.lower()
    if v.lower() in ("nan", "inf", "-inf"):
        return v.lower()
    return "%.2f" % round(x, 2)

def bag(row):
    d = {}
    for v in row:
        k = norm_cell(v); d[k] = d.get(k, 0) + 1
    return d

def contains(big, small):
    return all(big.get(k, 0) >= n for k, n in small.items())

def same_result(gold, pred):
    """Same number of rows, and a one-to-one assignment of predicted rows to gold rows such that each predicted
    row holds all values of its gold row (multiset). Solved as bipartite matching (augmenting paths)."""
    if pred is None or len(pred) != len(gold):
        return False
    gb, pb = [bag(r) for r in gold], [bag(r) for r in pred]
    adj = [[j for j in range(len(pb)) if contains(pb[j], g)] for g in gb]
    owner = [-1] * len(pb)
    def augment(i, seen):
        for j in adj[i]:
            if j in seen: continue
            seen.add(j)
            if owner[j] < 0 or augment(owner[j], seen):
                owner[j] = i; return True
        return False
    return all(augment(i, set()) for i in range(len(gb)))

def load(args):
    gold = json.loads(pathlib.Path(args.gold).read_text(encoding="utf-8"))
    p = pathlib.Path(args.calls)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    calls = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    return gold, calls

def bootstrap(diffs, n=5000, seed=7):
    # same resampling scheme and seed as the pre-registered analysis (5,000 resamples of questions)
    rng = random.Random(seed); m = len(diffs); means = []
    for _ in range(n):
        means.append(sum(rng.choice(diffs) for _ in range(m)) / m)
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default=str(HERE / "data/gold_public.json"))
    ap.add_argument("--calls", default=str(HERE / "results/calls_public.jsonl.gz"))
    ap.add_argument("--ratings", default=str(HERE / "results/ratings.jsonl"))
    ap.add_argument("--scores", default=str(HERE / "results/scores.json"))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    gold, calls = load(args)
    items = gold["items"]; byq = {it["qid"]: it for it in items}
    calls = [c for c in calls if c.get("run") in (1, 2, 3)]
    mode = "full" if all(it.get("gold_result") is not None for it in items) else "bundle"
    rec = {"mode": mode, "ext": {}, "sql": {}, "paired": {}, "rating": {}}
    flag_checks = {"compared": 0, "differ": 0}

    # extraction
    for model in MODELS:
        rows = []
        for c in calls:
            if c["kind"] != "ext" or c["model"] != model: continue
            g = byq[c["qid"]]["gold"]; p = c.get("parsed") or {}
            gs = {norm_col(x) for x in g["source_columns"]}; ps = {norm_col(x) for x in (p.get("source_columns") or [])}
            gt = {norm_table(x) for x in g["source_tables"]}; pt = {norm_table(x) for x in (p.get("source_tables") or [])}
            tp = len(gs & ps)
            if tp == 0: f1 = 0.0
            else:
                pr, rc = tp / len(ps), tp / len(gs); f1 = 2 * pr * rc / (pr + rc)
            rows.append((byq[c["qid"]]["data"], gs == ps, gt == pt, f1, bool(p)))
        for sub in SUBSETS:
            R = [r for r in rows if sub == "all" or r[0] == sub]
            rec["ext"][f"{model}|{sub}"] = dict(n=len(R), col_exact=sum(r[1] for r in R) / len(R), tab_exact=sum(r[2] for r in R) / len(R),
                                                col_f1=math.fsum(r[3] for r in R) / len(R), parse_fail=sum(not r[4] for r in R))
    # SQL outcomes
    out = {}
    for c in calls:
        if c["kind"] != "sql": continue
        it = byq[c["qid"]]
        if it.get("gold_result") is None:
            ok = bool(c["result_redacted"]["match_by_official_scorer"])
        else:
            ok = same_result(it["gold_result"], c["result"])
            if "result_redacted" in c:
                flag_checks["compared"] += 1; flag_checks["differ"] += ok != c["result_redacted"]["match_by_official_scorer"]
        t = c["tries"]
        out[(c["model"], c["cond"], c["run"], c["qid"])] = dict(ok=ok, err=c["err"] is not None, data=it["data"], retry=len(t) > 1,
            usd=math.fsum((x.get("usd") or 0) for x in t), sec=math.fsum(x["sec"] for x in t), in_tok=sum((x.get("in_tok") or 0) for x in t))
    if mode == "full":   # cross-check the outcome flags released for the redacted calls
        pub = gzip.decompress((HERE / "results/calls_public.jsonl.gz").read_bytes()).decode("utf-8").splitlines()
        for line in pub:
            c = json.loads(line)
            if c.get("run") in (1, 2, 3) and "result_redacted" in c:
                flag_checks["compared"] += 1
                flag_checks["differ"] += out[(c["model"], c["cond"], c["run"], c["qid"])]["ok"] != c["result_redacted"]["match_by_official_scorer"]
    for model in MODELS:
        for cond in CONDS:
            for sub in SUBSETS:
                V = {k: v for k, v in out.items() if k[0] == model and k[1] == cond and (sub == "all" or v["data"] == sub)}
                rec["sql"][f"{model}|{cond}|{sub}"] = dict(n=len(V), acc=sum(v["ok"] for v in V.values()) / len(V),
                    per_run={str(r): sum(v["ok"] for k, v in V.items() if k[2] == r) for r in (1, 2, 3)},
                    exec_err=sum(v["err"] for v in V.values()), silent=sum((not v["err"]) and not v["ok"] for v in V.values()),
                    retry=sum(v["retry"] for v in V.values()), usd=round(math.fsum(v["usd"] for v in V.values()), 4),
                    sec=round(math.fsum(v["sec"] for v in V.values())), in_tok=sum(v["in_tok"] for v in V.values()))
    # paired differences: per question, mean over the three runs; questions in gold order
    for model in MODELS:
        for a, b in (("a", "b"), ("a", "c"), ("b", "c")):
            for sub in SUBSETS:
                diffs = []
                for it in items:
                    if sub != "all" and it["data"] != sub: continue
                    q = it["qid"]
                    va = [out[(model, a, r, q)]["ok"] for r in (1, 2, 3)]; vb = [out[(model, b, r, q)]["ok"] for r in (1, 2, 3)]
                    diffs.append(sum(vb) / 3 - sum(va) / 3)
                lo, hi = bootstrap(diffs)
                rec["paired"][f"{model}|{b}-{a}|{sub}"] = dict(n_q=len(diffs), diff=round(sum(diffs) / len(diffs), 4), ci95=[round(lo, 4), round(hi, 4)])
    # ratings
    rt = {}
    for line in pathlib.Path(args.ratings).read_text(encoding="utf-8").splitlines():
        x = json.loads(line)
        if x.get("score") and x.get("run") in (1, 2, 3): rt[(x["rater"], x["ext_key"])] = x
    for model in MODELS:
        for rater in ("opus", "qwen"):
            for sub in SUBSETS:
                W = [v for (r, _), v in rt.items() if r == rater and v["model"] == model and (sub == "all" or byq[v["qid"]]["data"] == sub)]
                d = dict(n=len(W))
                for f in ("transformation", "aggregation"):
                    s = [v["score"].get(f) for v in W if isinstance(v["score"].get(f), int)]
                    d[f + "_mean"] = round(sum(s) / len(s), 3); d[f + "_full"] = round(sum(1 for x in s if x == 2) / len(s), 3)
                rec["rating"][f"{model}|{rater}|{sub}"] = d
        keys = [k for (r, k), v in rt.items() if r == "opus" and v["model"] == model and ("qwen", k) in rt]
        for f in ("transformation", "aggregation"):
            pairs = [(rt[("opus", k)]["score"].get(f), rt[("qwen", k)]["score"].get(f)) for k in keys]
            rec["rating"][f"{model}|agree|{f}"] = dict(n=len(pairs), exact=round(sum(1 for x, y in pairs if x == y) / len(pairs), 3),
                disagree=sum(1 for x, y in pairs if x != y), gap2=sum(1 for x, y in pairs if isinstance(x, int) and isinstance(y, int) and abs(x - y) == 2))
    # compare with the official scorer output
    off = json.loads(pathlib.Path(args.scores).read_text(encoding="utf-8"))
    diffs, n = [], 0
    def cmp(path, a, b):
        nonlocal n
        if isinstance(a, dict):
            for k in a: cmp(path + "." + k, a[k], b.get(k) if isinstance(b, dict) else None)
        elif isinstance(a, list):
            for i, (x, y) in enumerate(zip(a, b or [])): cmp(f"{path}[{i}]", x, y)
            if b is None or len(a) != len(b): diffs.append((path, a, b))
        else:
            n += 1
            same = (a == b) if not isinstance(a, float) else (b is not None and abs(a - b) <= 1e-9 * max(1, abs(b)))
            if not same: diffs.append((path, a, b))
    for sec in ("ext", "sql", "paired", "rating"):
        cmp(sec, rec[sec], off.get(sec, {}))
        missing = set(off.get(sec, {})) - set(rec[sec])
        for k in sorted(missing): diffs.append((sec + "." + k, None, off[sec][k]))
    rec["comparison"] = dict(values_compared=n, differences=[list(map(str, d)) for d in diffs], redacted_flag_cross_check=flag_checks)
    pathlib.Path(args.out).write_text(json.dumps(rec, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"mode {mode}: {n} values compared with scores.json, {len(diffs)} differences; redacted flags cross-checked {flag_checks}")
    sys.exit(1 if diffs or flag_checks["differ"] else 0)

if __name__ == "__main__":
    main()

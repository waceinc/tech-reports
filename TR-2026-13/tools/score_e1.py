"""E1 채점 — 사전 등록한 규칙 그대로(work/gold.json sha256 고정 뒤 작성)."""
import json, pathlib, re, random, sys, collections
E = pathlib.Path(__file__).resolve().parent.parent
G = json.loads((E / "work/gold.json").read_text()); ITEMS = {i["qid"]: i for i in G["items"]}
calls = [json.loads(l) for l in (E / "work/calls.jsonl").read_text().splitlines()]
calls = [c for c in calls if c.get("run") in (1, 2, 3)]
def ncol(s):
    s = str(s).strip().strip('"`').lower()
    parts = s.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else s
def ncell(v):
    v = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} 00:00:00(\.0+)?", v): v = v[:10]
    try:
        f = float(v)
        if v.lower() in ("nan", "inf", "-inf"): return v.lower()
        return f"{round(f, 2):.2f}"
    except ValueError: return v.lower()
def match(gold, pred):
    if pred is None or len(pred) != len(gold): return False
    G_ = [collections.Counter(map(ncell, r)) for r in gold]; P_ = [collections.Counter(map(ncell, r)) for r in pred]
    used = set()
    for g in G_:
        hit = next((j for j, p in enumerate(P_) if j not in used and not (g - p)), None)
        if hit is None: return False
        used.add(hit)
    return True
def ext_scores(c):
    g = ITEMS[c["qid"]]["gold"]; p = c.get("parsed") or {}
    gs = set(map(ncol, g["source_columns"])); ps = set(map(ncol, p.get("source_columns") or []))
    gt = set(map(lambda s: str(s).lower().split(".")[-1], g["source_tables"])); pt = set(map(lambda s: str(s).lower().split(".")[-1], p.get("source_tables") or []))
    tp = len(gs & ps); prec = tp / len(ps) if ps else 0; rec = tp / len(gs)
    return dict(col_exact=gs == ps, tab_exact=gt == pt, f1=0 if tp == 0 else 2 * prec * rec / (prec + rec), parsed=bool(p))
def boot(diffs, n=5000, seed=7):
    r = random.Random(seed); m = len(diffs); xs = sorted(sum(r.choice(diffs) for _ in range(m)) / m for _ in range(n))
    return xs[int(0.025 * n)], xs[int(0.975 * n)]
def main():
    out = {"ext": {}, "sql": {}, "paired": {}}
    # 추출
    for model in ("spark", "claude"):
        rows = [ext_scores(c) | {"run": c["run"], "data": ITEMS[c["qid"]]["data"]} for c in calls if c["kind"] == "ext" and c["model"] == model]
        for subset in ("all", "public", "synthetic"):
            R = [r for r in rows if subset == "all" or r["data"] == subset]
            if not R: continue
            out["ext"][f"{model}|{subset}"] = dict(n=len(R), col_exact=sum(r["col_exact"] for r in R) / len(R), tab_exact=sum(r["tab_exact"] for r in R) / len(R), col_f1=sum(r["f1"] for r in R) / len(R), parse_fail=sum(not r["parsed"] for r in R))
    # SQL
    acc = collections.defaultdict(dict)
    for c in calls:
        if c["kind"] != "sql": continue
        it = ITEMS[c["qid"]]; ok = match(it["gold_result"], c["result"])
        acc[(c["model"], c["cond"])][(c["run"], c["qid"])] = dict(ok=ok, err=c["err"] is not None, silent=(c["err"] is None and not ok), usd=sum((t.get("usd") or 0) for t in c["tries"]), sec=sum(t["sec"] for t in c["tries"]), in_tok=sum((t.get("in_tok") or 0) for t in c["tries"]), retry=len(c["tries"]) > 1, data=it["data"])
    for (model, cond), d in sorted(acc.items()):
        for subset in ("all", "public", "synthetic"):
            V = [v for v in d.values() if subset == "all" or v["data"] == subset]
            if not V: continue
            per_run = {r: sum(v["ok"] for (rr, q), v in d.items() if rr == r and (subset == "all" or v["data"] == subset)) for r in (1, 2, 3)}
            out["sql"][f"{model}|{cond}|{subset}"] = dict(n=len(V), acc=sum(v["ok"] for v in V) / len(V), per_run=per_run, exec_err=sum(v["err"] for v in V), silent=sum(v["silent"] for v in V), retry=sum(v["retry"] for v in V), usd=round(sum(v["usd"] for v in V), 4), sec=round(sum(v["sec"] for v in V)), in_tok=sum(v["in_tok"] for v in V))
    # 짝 비교: 문항마다 3회 평균의 차, 문항 부트스트랩 95%
    for model in ("spark", "claude"):
        for a, b in (("a", "b"), ("a", "c"), ("b", "c")):
            for subset in ("all", "public", "synthetic"):
                qs = [q for q in ITEMS if subset == "all" or ITEMS[q]["data"] == subset]
                diffs = []
                for q in qs:
                    va = [acc[(model, a)].get((r, q), {}).get("ok") for r in (1, 2, 3)]; vb = [acc[(model, b)].get((r, q), {}).get("ok") for r in (1, 2, 3)]
                    if None in va or None in vb: continue
                    diffs.append(sum(vb) / 3 - sum(va) / 3)
                if diffs:
                    lo, hi = boot(diffs)
                    out["paired"][f"{model}|{b}-{a}|{subset}"] = dict(n_q=len(diffs), diff=round(sum(diffs) / len(diffs), 4), ci95=[round(lo, 4), round(hi, 4)])
    # 의미 점수: 채점자별 평균 · 2점 비율, 두 채점자 일치(같은 추출 답 · 같은 항목)
    rp = E / "work/ratings.jsonl"; out["rating"] = {}
    if rp.exists():
        rt = {}
        for l in rp.read_text().splitlines():
            x = json.loads(l)
            if x.get("score") and x.get("run") in (1, 2, 3): rt[(x["rater"], x["ext_key"])] = x
        for model in ("spark", "claude"):
            for rater in ("opus", "qwen"):
                V = [v for (r, k), v in rt.items() if r == rater and v["model"] == model]
                for subset in ("all", "public", "synthetic"):
                    W = [v for v in V if subset == "all" or ITEMS[v["qid"]]["data"] == subset]
                    if not W: continue
                    d = dict(n=len(W))
                    for f in ("transformation", "aggregation"):
                        sc = [v["score"].get(f) for v in W if isinstance(v["score"].get(f), int)]
                        d[f + "_mean"] = round(sum(sc) / len(sc), 3) if sc else None; d[f + "_full"] = round(sum(x == 2 for x in sc) / len(sc), 3) if sc else None
                    out["rating"][f"{model}|{rater}|{subset}"] = d
            keys = [k for (r, k), v in rt.items() if r == "opus" and v["model"] == model and ("qwen", k) in rt]
            for f in ("transformation", "aggregation"):
                pairs = [(rt[("opus", k)]["score"].get(f), rt[("qwen", k)]["score"].get(f)) for k in keys]
                if pairs:
                    out["rating"][f"{model}|agree|{f}"] = dict(n=len(pairs), exact=round(sum(a == b for a, b in pairs) / len(pairs), 3), disagree=sum(a != b for a, b in pairs), gap2=sum(isinstance(a, int) and isinstance(b, int) and abs(a - b) == 2 for a, b in pairs))
    (E / "work/scores.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))
if __name__ == "__main__": main()

"""E3 채점 — 사전 등록 §1-5 그대로. 결과 work/scores.json"""
import json, pathlib, random, sys, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import flows as FL
E = pathlib.Path(__file__).resolve().parent.parent
CHANGED = {f["fid"] for f in FL.FLOWS if f["gold"][1] != f["gold"][2]}
OLD_NAMES = {"edge_device_approve", "opcua_certificate_trust"}

def boot(d, n=5000, seed=7):
    r = random.Random(seed); m = len(d); xs = sorted(sum(r.choice(d) for _ in range(m)) / m for _ in range(n)); return xs[int(.025 * n)], xs[int(.975 * n)]

def main():
    runs = {}
    for l in (E / "work/runs.jsonl").read_text().splitlines():
        x = json.loads(l); runs[x["key"]] = x
    expo = json.loads((E / "work/exposure.json").read_text())
    out = {"exposure": {}, "plan": {}, "paired": {}, "fail": {}}
    for v in (1, 2):
        for c in "abc":
            R = [r for r in expo if r["ver"] == v and r["cond"] == c]
            out["exposure"][f"v{v}|{c}"] = dict(full=sum(r["full"] for r in R), n=len(R), missing=sum(len(r["missing"]) for r in R), mean_exposed=round(sum(r["n_exposed"] for r in R) / len(R), 1))
    groups = {"all": None, "changed": CHANGED, "same": {f["fid"] for f in FL.FLOWS} - CHANGED}
    for model in ("spark", "claude"):
        for v in (1, 2):
            for c in "ab":
                for g, fs in groups.items():
                    R = [r for r in runs.values() if r["model"] == model and r["ver"] == v and r["cond"] == c and (fs is None or r["fid"] in fs)]
                    if not R: continue
                    calls = [l for r in R for l in r["log"]]
                    out["plan"][f"{model}|v{v}|{c}|{g}"] = dict(
                        n=len(R), success=round(sum(r["success"] for r in R) / len(R), 3),
                        retry=sum(len(r["tries"]) > 1 for r in R), not_given=sum(l.get("status") == 403 for l in calls), unknown=sum(l.get("status") == 404 and "unknown tool" in l.get("err", "") for l in calls),
                        old_name=sum(l["tool"] in OLD_NAMES for l in calls) if v == 2 else None,
                        in_tok=sum(t.get("in_tok") or 0 for r in R for t in r["tries"]), usd=round(sum(t.get("usd") or 0 for r in R for t in r["tries"]), 3),
                        parse_fail=sum(t.get("plan") is None for r in R for t in r["tries"]))
            for g, fs in groups.items():
                d = []
                for f in FL.FLOWS:
                    if fs is not None and f["fid"] not in fs: continue
                    a = [runs.get(f"{model}|v{v}|{f['fid']}|a|{k}") for k in (1, 2, 3)]; b = [runs.get(f"{model}|v{v}|{f['fid']}|b|{k}") for k in (1, 2, 3)]
                    if None in a or None in b: continue
                    d.append(sum(x["success"] for x in b) / 3 - sum(x["success"] for x in a) / 3)
                if d: lo, hi = boot(d); out["paired"][f"{model}|v{v}|b-a|{g}"] = dict(n_flows=len(d), diff=round(sum(d) / len(d), 3), ci95=[round(lo, 3), round(hi, 3)])
        fails = collections.defaultdict(list)
        for r in runs.values():
            if r["model"] == model and not r["success"]: fails[f"v{r['ver']}|{r['fid']}|{r['cond']}"].append((r["run"], (r["final_err"] or "end state not reached")[:140]))
        out["fail"][model] = {k: sorted(v) for k, v in sorted(fails.items())}
    (E / "work/scores.json").write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps({k: out[k] for k in ("exposure", "plan", "paired")}, ensure_ascii=False, indent=0))

if __name__ == "__main__": main()

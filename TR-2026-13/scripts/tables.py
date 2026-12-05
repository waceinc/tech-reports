#!/usr/bin/env python3
"""TR-2026-13 report tables that are not in results/scores.json (exploratory counts; standard library only).

Reads the same inputs as scripts/check.py (bundle mode by default; full mode with --gold/--calls from
scripts/rehydrate.py). Outputs: per-question wrong-run counts for every model and condition, questions that
improved or worsened between conditions, costs and tokens, parse and execution failures, and the SQL texts of the
cases discussed in the report.
"""
import argparse, gzip, importlib.util, json, math, pathlib, random, re, collections
import sys
sys.dont_write_bytecode = True

HERE = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check", HERE / "scripts/check.py")
chk = importlib.util.module_from_spec(spec); spec.loader.exec_module(chk)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default=str(HERE / "data/gold_public.json"))
    ap.add_argument("--calls", default=str(HERE / "results/calls_public.jsonl.gz"))
    ap.add_argument("--ratings", default=str(HERE / "results/ratings.jsonl"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    gold, calls = chk.load(a)
    byq = {it["qid"]: it for it in gold["items"]}
    allcalls = calls
    calls = [c for c in calls if c.get("run") in (1, 2, 3)]
    T = {}
    ok = {}
    for c in calls:
        if c["kind"] != "sql": continue
        it = byq[c["qid"]]
        ok[(c["model"], c["cond"], c["run"], c["qid"])] = (c["result_redacted"]["match_by_official_scorer"] if it.get("gold_result") is None
                                                           else chk.same_result(it["gold_result"], c["result"]))
    wrong = {}
    for m in chk.MODELS:
        for cond in chk.CONDS:
            wrong[f"{m}|{cond}"] = {q: sum(not ok[(m, cond, r, q)] for r in (1, 2, 3)) for q in byq if any(not ok[(m, cond, r, q)] for r in (1, 2, 3))}
    T["wrong_runs_per_question"] = wrong
    moved = {}
    for m in chk.MODELS:
        for x, y in (("a", "b"), ("a", "c"), ("b", "c")):
            for sub in chk.SUBSETS:
                up = dn = 0
                for q, it in byq.items():
                    if sub != "all" and it["data"] != sub: continue
                    d = sum(ok[(m, y, r, q)] for r in (1, 2, 3)) - sum(ok[(m, x, r, q)] for r in (1, 2, 3))
                    up += d > 0; dn += d < 0
                moved[f"{m}|{y}-{x}|{sub}"] = dict(questions_better=up, questions_worse=dn)
    T["questions_moved"] = moved
    T["data_subset_of_question"] = {q: [it["data"], it["schema"], it["pipeline"]] for q, it in byq.items()}
    # costs and tokens (Claude: cost returned by each call; Spark: no cost)
    cost = collections.defaultdict(float); tok = collections.defaultdict(int)
    for c in allcalls:
        tries = c["tries"] if c["kind"] == "sql" else [c]
        k = f'{c["model"]}|{c["kind"]}|{c.get("cond", "-")}|{"probe" if c["run"] not in (1, 2, 3) else "official"}'
        cost[k] += math.fsum((t.get("usd") or 0) for t in tries)
        tok[k + "|in"] += sum((t.get("in_tok") or 0) for t in tries); tok[k + "|out"] += sum((t.get("out_tok") or 0) for t in tries)
        tok[k + "|calls"] += len(tries)
    rcost = collections.defaultdict(float); rn = collections.Counter()
    for line in pathlib.Path(a.ratings).read_text(encoding="utf-8").splitlines():
        x = json.loads(line); rcost[x["rater"]] += x.get("usd") or 0; rn[x["rater"]] += 1
    T["cost_usd"] = {k: round(v, 4) for k, v in sorted(cost.items())}
    T["rating_cost_usd"] = {k: round(v, 4) for k, v in rcost.items()}
    T["rating_records"] = dict(rn)
    T["claude_total_usd_official_extraction_sql_rating"] = round(sum(v for k, v in cost.items() if k.startswith("claude") and k.endswith("official")) + rcost["opus"], 2)
    T["tokens"] = dict(sorted(tok.items()))
    T["parse_failures"] = sorted(c["key"] for c in calls if c["kind"] == "ext" and not c.get("parsed"))
    T["exec_errors_final"] = sorted(c["key"] for c in calls if c["kind"] == "sql" and c["err"] is not None)
    T["retries"] = {f"{m}|{cond}": dict(retried=sum(1 for c in calls if c["kind"] == "sql" and c["model"] == m and c["cond"] == cond and len(c["tries"]) > 1),
                                       fixed_by_retry=sum(1 for c in calls if c["kind"] == "sql" and c["model"] == m and c["cond"] == cond and len(c["tries"]) > 1 and c["err"] is None))
                    for m in chk.MODELS for cond in chk.CONDS}
    T["call_counts"] = dict(collections.Counter(f'{c["kind"]}|{c["model"]}|run{c["run"]}' for c in allcalls))
    # first-try accuracy: correct with no rewrite (a rewrite happens only after an execution error)
    first = {}
    for m in chk.MODELS:
        for cond in chk.CONDS:
            for sub in chk.SUBSETS:
                cs = [c for c in calls if c["kind"] == "sql" and c["model"] == m and c["cond"] == cond and (sub == "all" or byq[c["qid"]]["data"] == sub)]
                first[f"{m}|{cond}|{sub}"] = round(sum(ok[(m, cond, c["run"], c["qid"])] and len(c["tries"]) == 1 for c in cs) / len(cs), 4)
    T["first_try_accuracy"] = first
    # Claude cost per run (prompt caching makes repeated prompts cheaper in runs 2 and 3)
    pr = collections.defaultdict(float)
    for c in calls:
        if c["model"] != "claude": continue
        tries = c["tries"] if c["kind"] == "sql" else [c]
        pr[f'{c["kind"]}|{c.get("cond", "-")}|run{c["run"]}'] += math.fsum((t.get("usd") or 0) for t in tries)
    T["claude_cost_usd_per_run"] = {k: round(v, 3) for k, v in sorted(pr.items())}
    # first-attempt input tokens that differ between runs for the same model, condition and question ((a) and (c) prompts are identical across runs; extraction prompts too)
    seen = collections.defaultdict(dict)
    for c in calls:
        if c["kind"] == "sql" and c["cond"] in ("a", "c"): seen[f'{c["model"]}|{c["cond"]}|{c["qid"]}'][c["run"]] = c["tries"][0]["in_tok"]
        if c["kind"] == "ext": seen[f'{c["model"]}|ext|{c["qid"]}'][c["run"]] = c["in_tok"]
    T["input_tokens_differing_across_runs"] = {k: v for k, v in sorted(seen.items()) if len(set(v.values())) > 1}
    T["max_open_model_prompt_tokens"] = {k: max(((t.get("in_tok") or 0) for c in calls if c["model"] == "spark" and c["kind"] == k for t in (c["tries"] if k == "sql" else [c])), default=0) for k in ("ext", "sql")}
    # [exploratory] pipeline-cluster bootstrap of the paired differences (resample the 15 pipelines; all their questions enter)
    pipes = sorted({it["pipeline"] for it in byq.values()})
    clus = {}
    for m in chk.MODELS:
        for x, y in (("a", "b"), ("a", "c"), ("b", "c")):
            for sub in chk.SUBSETS:
                P = [p for p in pipes if sub == "all" or byq[next(q for q in byq if byq[q]["pipeline"] == p)]["data"] == sub]
                dq = {p: [sum(ok[(m, y, r, q)] for r in (1, 2, 3)) / 3 - sum(ok[(m, x, r, q)] for r in (1, 2, 3)) / 3 for q in byq if byq[q]["pipeline"] == p] for p in P}
                rng = random.Random(7); bs = []
                for _ in range(5000):
                    v = [d for p in (rng.choice(P) for _ in P) for d in dq[p]]
                    bs.append(sum(v) / len(v))
                bs.sort()  # same percentile positions as the scorer (int(0.025 n), int(0.975 n))
                allv = [d for p in P for d in dq[p]]
                clus[f"{m}|{y}-{x}|{sub}"] = dict(diff=round(sum(allv) / len(allv), 4), ci95=[round(bs[125], 4), round(bs[4875], 4)], n_pipelines=len(P))
    T["paired_pipeline_cluster_bootstrap"] = clus
    # [exploratory] correct outcomes where the predicted row had more values than the gold row (the scorer only requires the gold values to be contained); only calls whose rows are available
    T["correct_with_extra_predicted_values"] = sorted(c["key"] for c in calls if c["kind"] == "sql" and c.get("result") is not None and byq[c["qid"]].get("gold_result") is not None
        and ok[(c["model"], c["cond"], c["run"], c["qid"])] and any(len(pr) > len(gr) for pr, gr in zip(c["result"], byq[c["qid"]]["gold_result"])))
    T["calls_with_rows_available"] = sum(1 for c in calls if c["kind"] == "sql" and c.get("result") is not None)
    # [exploratory] unit sensitivity for the attribution questions Q27-Q30 (revenue has no stated unit; the gold assumes dollars):
    # count an answer correct if it matches the gold after multiplying its numbers by 100 (undoing a division by 100). Needs the rows (full mode).
    def times100(rows):
        out = []
        for r in rows:
            o = []
            for v in r:
                try: o.append(str(float(v) * 100))
                except (TypeError, ValueError): o.append(v)
            out.append(o)
        return out
    att = [q for q in byq if byq[q]["pipeline"] == byq["Q28"]["pipeline"]]
    have_rows = all(byq[q].get("gold_result") is not None for q in att)
    if have_rows:
        ok2 = dict(ok); changed = []
        for c in calls:
            if c["kind"] == "sql" and c["qid"] in att and c["result"] is not None and not ok[(c["model"], c["cond"], c["run"], c["qid"])]:
                if re.search(r"/\s*100(?!\d)", c["tries"][-1]["sql"]) and chk.same_result(byq[c["qid"]]["gold_result"], times100(c["result"])):
                    ok2[(c["model"], c["cond"], c["run"], c["qid"])] = True; changed.append(c["key"])
        sens = {}
        for m in chk.MODELS:
            for x, y in (("a", "b"), ("a", "c"), ("b", "c")):
                for sub in chk.SUBSETS:
                    qs = [q for q in byq if sub == "all" or byq[q]["data"] == sub]
                    d = [sum(ok2[(m, y, r, q)] for r in (1, 2, 3)) / 3 - sum(ok2[(m, x, r, q)] for r in (1, 2, 3)) / 3 for q in qs]
                    sens[f"{m}|{y}-{x}|{sub}"] = round(sum(d) / len(d), 4)
        T["unit_sensitivity_divided_by_100_counted_correct"] = dict(calls_changed=sorted(changed), paired_diff=sens)
    else:
        T["unit_sensitivity_divided_by_100_counted_correct"] = "needs full mode (rows of the attribution questions are redacted in the bundle)"
    T["final_exec_error_sql"] = {c["key"]: c["tries"][-1]["err"][:160] for c in calls if c["kind"] == "sql" and c["err"] is not None}
    # cases discussed in the report: final SQL texts
    cases = {}
    for c in calls:
        if c["kind"] == "sql" and c["qid"] in ("Q03", "Q08", "Q10", "Q18", "Q24", "Q28", "Q29", "Q30"):
            cases[c["key"]] = dict(correct=ok[(c["model"], c["cond"], c["run"], c["qid"])], sql=c["tries"][-1]["sql"])
    T["case_sql"] = cases
    T["case_divides_by_100"] = {k: bool(re.search(r"/\s*100(?!\d)", v["sql"])) for k, v in cases.items() if k.split("|")[-1] in ("Q28", "Q29")}
    pathlib.Path(a.out).write_text(json.dumps(T, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("tables written:", a.out)

if __name__ == "__main__":
    main()

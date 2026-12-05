"""Independent check for WACE TR-2026-14 (experiment E3, path-level tool exposure).

Recomputes every number in the report from the released files only:
  e3/work/runs.jsonl      480 planning episodes (2 planner models x 2 catalogue versions x 20 flows x 2 conditions x 3 runs)
  e3/work/exposure.json   exposed tool sets per flow, version and condition (a, b, c)
  e3/tools/flows.py       the 20 flows and their reference (gold) paths -- read for the gold paths only
It does not import the official scorer (e3/tools/score_e3.py). The counting logic below is written separately; the
bootstrap uses the same pseudo-random procedure as the scorer (Python random.Random(7), 5,000 resamples of flows) so
intervals can be compared digit by digit.

Optional (--regen): re-runs the exposure computation and the mock-environment self-test with the released tools
(e3/tools/expo.py, engine.py) and compares the regenerated exposure with e3/work/exposure.json byte for byte.

Usage: python3 scripts/check.py [--regen] --out results/check_output.json
Exit code 0 when every compared value equals e3/work/scores.json (and, with --regen, the exposure bytes).
All numbers are from a mock environment (fictional v2 revision, no live server).
"""
import argparse, collections, contextlib, io, json, pathlib, random, sys

sys.dont_write_bytecode = True  # do not leave __pycache__ inside the bundle

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / "e3" / "work"
TOOLS = ROOT / "e3" / "tools"
MODELS = ("spark", "claude")
OLD_NAMES = {"edge_device_approve", "opcua_certificate_trust"}
# Counting rule for "unrequested create/change call" (report Section 3.6): a successful call to a tool that is not on
# the flow's gold path for that version and whose name contains one of these verbs as a word.
CHANGE_VERBS = {"create", "put", "clone", "approve", "admit", "pause", "resume", "revoke", "delete", "add", "apply",
                "link", "enable", "rotate", "update", "redeliver", "replay", "fix", "trust", "accept", "import", "test",
                "deny"}


def load():
    runs = [json.loads(l) for l in (WORK / "runs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    expo = json.loads((WORK / "exposure.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(TOOLS))
    import flows  # fixed input: flow list and gold paths
    gold = {}
    for f in flows.FLOWS:
        for v in (1, 2):
            gold[(f["fid"], v)] = [n for n, _ in f["gold"][v]]
    fids = [f["fid"] for f in flows.FLOWS]
    changed = sorted(fid for fid in fids if json.dumps(flows.FLOWS[fids.index(fid)]["gold"][1], sort_keys=True)
                     != json.dumps(flows.FLOWS[fids.index(fid)]["gold"][2], sort_keys=True))
    return runs, expo, gold, fids, changed


def resample_ci(values, n=5000, seed=7):
    """Percentile interval of the mean over flows: n resamples with replacement, one generator for all resamples."""
    gen = random.Random(seed)
    k = len(values)
    means = []
    for _ in range(n):
        total = 0
        for _ in range(k):
            total += gen.choice(values)
        means.append(total / k)
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--regen", action="store_true")
    a = ap.parse_args()
    runs, expo, gold, fids, changed = load()
    same = [f for f in fids if f not in changed]
    out = {"note": "mock environment, fictional v2 revision, no live server", "inputs": {}, "exposure": {},
           "plan": {}, "paired": {}, "behaviour": {}, "first_call_mean_in_tok": {}, "calls": {}, "failures": {},
           "regen": None, "compare_scores_json": None}

    # --- inputs
    keys = [r["key"] for r in runs]
    out["inputs"] = dict(episodes=len(runs), unique_keys=len(set(keys)), flows=len(fids), changed_flows=changed,
                         n_changed=len(changed), n_same=len(same),
                         episodes_per_model={m: sum(r["model"] == m for r in runs) for m in MODELS},
                         exposure_rows=len(expo))

    # --- exposure (model independent)
    for v in (1, 2):
        for c in "abc":
            R = [r for r in expo if r["ver"] == v and r["cond"] == c]
            out["exposure"][f"v{v}|{c}"] = dict(
                full=sum(1 for r in R if set(r["needed"]) <= set(r["exposed"])), n=len(R),
                missing=sum(len(set(r["needed"]) - set(r["exposed"])) for r in R),
                mean_exposed=round(sum(len(r["exposed"]) for r in R) / len(R), 1),
                flows_missing=sorted(r["fid"] for r in R if not set(r["needed"]) <= set(r["exposed"])),
                missing_tools={r["fid"]: sorted(set(r["needed"]) - set(r["exposed"])) for r in R
                               if not set(r["needed"]) <= set(r["exposed"])})
    bx = {(r["fid"], r["ver"]): set(r["exposed"]) for r in expo if r["cond"] == "b"}
    cx = {(r["fid"], r["ver"]): set(r["exposed"]) for r in expo if r["cond"] == "c"}
    out["exposure"]["c_equals_b_pairs"] = [sum(bx[k] == cx[k] for k in bx), len(bx)]
    ma = sum(len(r["exposed"]) for r in expo if r["cond"] == "a")
    mb = sum(len(r["exposed"]) for r in expo if r["cond"] == "b")
    out["exposure"]["mean_extra_b_over_a"] = round((mb - ma) / 40, 2)

    # --- per model x version x condition x group
    groups = {"all": set(fids), "changed": set(changed), "same": set(same)}
    by = collections.defaultdict(list)
    for r in runs:
        by[(r["model"], r["ver"], r["cond"])].append(r)
    for m in MODELS:
        for v in (1, 2):
            for c in "ab":
                for g, fs in groups.items():
                    R = [r for r in by[(m, v, c)] if r["fid"] in fs]
                    steps = [s for r in R for s in r["log"]]
                    tries = [t for r in R for t in r["tries"]]
                    out["plan"][f"{m}|v{v}|{c}|{g}"] = dict(
                        n=len(R), successes=sum(1 for r in R if r["success"]),
                        success=round(sum(1 for r in R if r["success"]) / len(R), 3),
                        retry=sum(1 for r in R if len(r["tries"]) >= 2),
                        not_given=sum(1 for s in steps if s.get("status") == 403),
                        unknown=sum(1 for s in steps if s.get("status") == 404 and "unknown tool" in s.get("err", "")),
                        old_name=(sum(1 for s in steps if s["tool"] in OLD_NAMES) if v == 2 else None),
                        in_tok=sum(t.get("in_tok") or 0 for t in tries),
                        usd=round(sum(t.get("usd") or 0 for t in tries), 3),
                        parse_fail=sum(1 for t in tries if t.get("plan") is None))
            # paired differences (b)-(a), per flow mean of 3 runs
            idx = {(r["fid"], r["cond"], r["run"]): r for r in by[(m, v, "a")] + by[(m, v, "b")]}
            for g, fs in groups.items():
                diffs = []
                for fid in fids:
                    if fid not in fs:
                        continue
                    sb = sum(idx[(fid, "b", k)]["success"] for k in (1, 2, 3)) / 3
                    sa = sum(idx[(fid, "a", k)]["success"] for k in (1, 2, 3)) / 3
                    diffs.append(sb - sa)
                lo, hi = resample_ci(diffs)
                out["paired"][f"{m}|v{v}|b-a|{g}"] = dict(n_flows=len(diffs), diff=round(sum(diffs) / len(diffs), 3),
                                                          ci95=[round(lo, 3), round(hi, 3)])

    # --- behaviour, cost, time (both versions pooled per model and condition)
    missing_a = {(r["fid"], r["ver"]) for r in expo if r["cond"] == "a" and not set(r["needed"]) <= set(r["exposed"])}
    for m in MODELS:
        for c in "ab":
            R = by[(m, 1, c)] + by[(m, 2, c)]
            tries = [t for r in R for t in r["tries"]]
            gave_up = [r for r in R if len(r["tries"]) >= 2 and r["tries"][1].get("plan") == []]
            side = []; side_first = 0; side_flows = collections.Counter(); side_ok_flows = collections.Counter()
            create_flows = collections.Counter()
            for r in R:
                g = set(gold[(r["fid"], r["ver"])])
                extra = [s["tool"] for s in r["log"] if s.get("ok") and s["tool"] not in g
                         and CHANGE_VERBS & set(s["tool"].split("_"))]
                if extra:
                    side.append((r["key"], r["success"], extra))
                    # steps of the first plan = executed steps up to and including the first failed step
                    first = r["log"] if len(r["tries"]) < 2 else r["log"][:next((i + 1 for i, s in enumerate(r["log"]) if not s.get("ok")), 0)]  # 0 steps when the first plan was not JSON
                    if any(s.get("ok") and s["tool"] not in g and CHANGE_VERBS & set(s["tool"].split("_")) for s in first):
                        side_first += 1
                    side_flows[f"v{r['ver']}|{r['fid']}"] += 1
                    if r["success"]:
                        side_ok_flows[f"v{r['ver']}|{r['fid']}"] += 1
                    if "package_create" in extra:
                        create_flows[r["fid"]] += 1
            empty_first = [r for r in R if r["tries"][0].get("plan") == []]
            def first_error_status(r):
                st = [s.get("status") for s in r["log"] if not s.get("ok")]
                return st[0] if st else None
            out["behaviour"][f"{m}|{c}"] = dict(
                episodes=len(R), retried=sum(1 for r in R if len(r["tries"]) >= 2),
                not_given_403=sum(1 for r in R for s in r["log"] if s.get("status") == 403),
                unknown_404=sum(1 for r in R for s in r["log"] if s.get("status") == 404 and "unknown tool" in s.get("err", "")),
                parse_fail=sum(1 for t in tries if t.get("plan") is None),
                gave_up_empty_second_plan=len(gave_up),
                gave_up_and_failed=sum(1 for r in gave_up if not r["success"]),
                empty_plans_any_try=sum(1 for t in tries if t.get("plan") == []),
                unrequested_change_episodes=len(side),
                unrequested_change_episodes_successful=sum(1 for s in side if s[1]),
                unrequested_change_tools=dict(collections.Counter(t for s in side for t in s[2])),
                unrequested_change_in_first_plan=side_first,
                unrequested_change_in_missing_flows=sum(1 for s in side if (s[0].split("|")[2], int(s[0].split("|")[1][1:])) in missing_a),
                unrequested_change_by_flow=dict(sorted(side_flows.items())),
                unrequested_change_successful_by_flow=dict(sorted(side_ok_flows.items())),
                package_create_by_flow=dict(sorted(create_flows.items())),
                empty_first_plan=len(empty_first),
                empty_first_plan_in_missing_flows=sum(1 for r in empty_first if (r["fid"], r["ver"]) in missing_a),
                gave_up_in_missing_flows=sum(1 for r in gave_up if (r["fid"], r["ver"]) in missing_a),
                gave_up_first_error_404=sum(1 for r in gave_up if first_error_status(r) == 404),
                in_tok=sum(t.get("in_tok") or 0 for t in tries), usd=round(sum(t.get("usd") or 0 for t in tries), 3))
            out["first_call_mean_in_tok"][f"{m}|{c}"] = round(sum(r["tries"][0].get("in_tok") or 0 for r in R) / len(R))
        T = [t for r in runs if r["model"] == m for t in r["tries"]]
        out["calls"][m] = dict(planner_calls=len(T), mean_sec=round(sum(t["sec"] for t in T) / len(T), 1),
                               total_min=round(sum(t["sec"] for t in T) / 60, 1))

    # --- failures per model x version x flow x condition (counts) and overlap with flows missing a needed tool
    for m in MODELS:
        fails = collections.Counter()
        for r in runs:
            if r["model"] == m and not r["success"]:
                fails[f"v{r['ver']}|{r['fid']}|{r['cond']}"] += 1
        out["failures"][m] = dict(sorted(fails.items()))
        for v in (1, 2):
            failed_a = sorted({r["fid"] for r in runs if r["model"] == m and r["ver"] == v and r["cond"] == "a" and not r["success"]})
            all3_a = sorted(f for f in fids if fails.get(f"v{v}|{f}|a", 0) == 3)
            out["failures"][f"{m}|v{v}|a_flows_with_any_failure"] = failed_a
            out["failures"][f"{m}|v{v}|a_flows_failed_all_3"] = all3_a
            out["failures"][f"{m}|v{v}|b_flows_with_any_failure"] = sorted(
                {r["fid"] for r in runs if r["model"] == m and r["ver"] == v and r["cond"] == "b" and not r["success"]})

    # --- optional regeneration with the released tools
    ok_regen = True
    if a.regen:
        sys.path.insert(0, str(TOOLS))
        import expo as X, engine as G, catalog as C
        # instrument the cache signature: a signature is computed when a path is stored and again on every lookup check. Each call reads the listed fields of every tool in the path and rebuilds the provider index.
        sigc = collections.Counter()
        orig_sig = G.sig
        def counted_sig(names, cat):
            v = 1 if len(cat) == 157 else 2
            caller = sys._getframe(1).f_locals  # in expose(): a store signs the freshly computed path `got`
            kind = "store" if names is caller.get("got") else "lookup"
            sigc[f"v{v}|{kind}_calls"] += 1; sigc[f"v{v}|{kind}_tool_entries"] += len(names)
            return orig_sig(names, cat)
        G.sig = counted_sig
        try:
            rows, ctr_c, ctr_b = X.table()
        finally:
            G.sig = orig_sig
        regen_bytes = json.dumps(rows, ensure_ascii=False, indent=0).encode("utf-8")
        same_bytes = regen_bytes == (WORK / "exposure.json").read_bytes()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            bad = G.selftest()
        cats = {v: C.catalog(v) for v in (1, 2)}
        out["regen"] = dict(exposure_bytes_equal=same_bytes,
                            specs_read_b={f"v{v}": ctr_b[v]["specs_read"] for v in (1, 2)},
                            specs_read_c={f"v{v}": ctr_c[v]["specs_read"] for v in (1, 2)},
                            selftest_failures=bad, selftest_last_line=buf.getvalue().strip().splitlines()[-1],
                            catalogue_size={f"v{v}": len(cats[v]) for v in (1, 2)},
                            modeled_tools={f"v{v}": sum(1 for t in cats[v].values() if t["modeled"]) for v in (1, 2)},
                            route_lines=len((WORK / "aas_routes_d3f4e80.txt").read_text().splitlines()),
                            cache_signature=dict(sorted(sigc.items())))
        for v in (1, 2):  # seeds per version = 20 flows x 8; lookups = hits + invalidated; stores = new + invalidated
            lk, stc = sigc[f"v{v}|lookup_calls"], sigc[f"v{v}|store_calls"]
            inv = lk + stc - 160
            out["regen"]["cache_signature"][f"v{v}|derived"] = dict(seeds=160, hits=lk - inv, invalidated=inv, new=stc - inv)
        b_sum = sum(ctr_b[v]["specs_read"] for v in (1, 2)); c_sum = sum(ctr_c[v]["specs_read"] for v in (1, 2))
        out["regen"]["specs_read_total"] = dict(b=b_sum, c=c_sum, reduction=round(1 - c_sum / b_sum, 3))
        ok_regen = same_bytes and bad == 0

    # --- compare with the official scorer output
    sc = json.loads((WORK / "scores.json").read_text(encoding="utf-8"))
    n_cmp, diffs = 0, []
    for k, v in sc["exposure"].items():
        for f in ("full", "n", "missing", "mean_exposed"):
            n_cmp += 1
            if out["exposure"][k][f] != v[f]:
                diffs.append(f"exposure.{k}.{f}")
    for k, v in sc["plan"].items():
        for f, val in v.items():
            n_cmp += 1
            if out["plan"][k][f] != val:
                diffs.append(f"plan.{k}.{f}")
    for k, v in sc["paired"].items():
        for f, val in v.items():
            n_cmp += 1
            if out["paired"][k][f] != val:
                diffs.append(f"paired.{k}.{f}")
    fail_keys = 0
    for m in MODELS:
        for k, lst in sc["fail"][m].items():
            n_cmp += 1; fail_keys += 1
            if out["failures"][m].get(k) != len(lst):
                diffs.append(f"fail.{m}.{k}")
        if set(sc["fail"][m]) != set(out["failures"][m]):
            diffs.append(f"fail.{m}.keyset")
    out["compare_scores_json"] = dict(values_compared=n_cmp, differences=diffs)
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"compared {n_cmp} values with scores.json: {len(diffs)} differences" + (f"; regen ok={ok_regen}" if a.regen else ""))
    return 0 if not diffs and ok_regen else 1


if __name__ == "__main__":
    raise SystemExit(main())

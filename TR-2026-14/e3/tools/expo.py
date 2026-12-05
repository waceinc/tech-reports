"""노출 지표(모델 무관) — 흐름 × 판 × 비교군. 필요한 도구 = 정답 경로에서 빼면 실패하는 도구."""
import sys, pathlib, json; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine as G, catalog as C, flows as FL
def needed(f, v, cat):
    plan = [{"tool": n, "args": a} for n, a in f["gold"][v]]; need = set()
    for n in {s["tool"] for s in plan}:
        st = FL.init_state(f); outs, log, err = G.execute([s for s in plan if s["tool"] != n], st, cat, v, set(cat))
        if err is not None or not f["ok"](st): need.add(n)
    return need
def table():
    rows = []; cache = {}; ctr = {1: {"specs_read": 0}, 2: {"specs_read": 0}}; ctr_b = {1: {"specs_read": 0}, 2: {"specs_read": 0}}
    for v in (1, 2):
        cat = C.catalog(v)
        for f in FL.FLOWS:
            nd = needed(f, v, cat)
            for cond in "abc":
                ex = G.expose(cond, f["goal"], cat, set(f["facts"]), cache=cache if cond == "c" else None, counter=ctr[v] if cond == "c" else (ctr_b[v] if cond == "b" else None))
                rows.append(dict(fid=f["fid"], ver=v, cond=cond, needed=sorted(nd), exposed=sorted(ex), n_exposed=len(ex), missing=sorted(nd - ex), full=nd <= ex))
    return rows, ctr, ctr_b
if __name__ == "__main__":
    rows, ctr, ctr_b = table()
    for v in (1, 2):
        for cond in "abc":
            R = [r for r in rows if r["ver"] == v and r["cond"] == cond]
            print(f"v{v} {cond} 완전노출 {sum(r['full'] for r in R)}/20 누락도구합 {sum(len(r['missing']) for r in R)} 평균노출 {sum(r['n_exposed'] for r in R)/20:.1f}")
    print("경로 계산 명세 읽기 (b)", ctr_b, "(c)", ctr)
    same = all(set(r["exposed"]) == set(next(x for x in rows if x["fid"] == r["fid"] and x["ver"] == r["ver"] and x["cond"] == "b")["exposed"]) for r in rows if r["cond"] == "c")
    print("(c) 노출 = (b) 노출:", same)
    for r in rows:
        if r["missing"]: print(r["fid"], "v%d" % r["ver"], r["cond"], "누락", r["missing"])
    pathlib.Path(__file__).resolve().parent.parent.joinpath("work/exposure.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0))

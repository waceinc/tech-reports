"""실행기 · 검색. 계획 = [{tool, args}], 인자 값의 "$N.경로" 는 N번째 단계 출력을 가리킨다.
경로: 필드 · [키=값] 걸러내기(하나면 그 원소, 여럿이면 목록) · .필드."""
import copy, json, math, re, collections, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import env as E, catalog as C, flows as FL

REF = re.compile(r"^\$(\d+)((?:\.[A-Za-z_]+|\[[A-Za-z_]+=[^\]]+\])*)$")
TOK = re.compile(r"(\.[A-Za-z_]+|\[[A-Za-z_]+=[^\]]+\])")

def resolve(val, outs):
    if isinstance(val, list): return [resolve(x, outs) for x in val]
    if isinstance(val, dict): return {k: resolve(x, outs) for k, x in val.items()}
    if not isinstance(val, str) or not val.startswith("$"): return val
    m = REF.match(val.strip())
    if not m: raise E.ToolError(400, f"bad reference {val}")
    n = int(m.group(1))
    if not (1 <= n <= len(outs)) or outs[n - 1] is None: raise E.ToolError(400, f"reference {val}: step {n} has no output")
    cur = outs[n - 1]
    for t in TOK.findall(m.group(2)):
        if t.startswith("."):
            f = t[1:]
            if isinstance(cur, list) and len(cur) == 1: cur = cur[0]
            if not isinstance(cur, dict) or f not in cur: raise E.ToolError(400, f"reference {val}: no field {f}")
            cur = cur[f]
        else:
            k, v = t[1:-1].split("=", 1)
            if not isinstance(cur, list): raise E.ToolError(400, f"reference {val}: [{k}=…] needs a list")
            hit = [x for x in cur if isinstance(x, dict) and str(x.get(k)) == v]
            if not hit: raise E.ToolError(400, f"reference {val}: no element with {k}={v}")
            cur = hit[0] if len(hit) == 1 else hit
    return cur

def execute(plan, st, cat, ver, exposed, start_outs=None):
    """한 계획을 차례로 실행. 첫 오류에서 멈춘다. 반환 (outs, log, error)."""
    outs = list(start_outs or []); log = []
    for i, step in enumerate(plan):
        name = step.get("tool") if isinstance(step, dict) else None
        try:
            if name not in cat: raise E.ToolError(404, f"unknown tool {name}")
            if name not in exposed: raise E.ToolError(403, f"tool {name} was not provided")
            args = resolve(step.get("args") or {}, outs)
            if not isinstance(args, dict): raise E.ToolError(400, "args must be an object")
            out = cat[name]["h"](st, args, ver)
            outs.append(out); log.append(dict(tool=name, ok=True))
        except E.ToolError as e:
            outs.append(None); log.append(dict(tool=name, ok=False, err=str(e), status=e.status))
            return outs, log, f"step {len(outs)} ({name}): {e}"
        except Exception as e:  # 모델이 엉뚱한 형식을 준 경우
            outs.append(None); log.append(dict(tool=name, ok=False, err=f"400 {type(e).__name__}: {e}", status=400))
            return outs, log, f"step {len(outs)} ({name}): 400 bad arguments ({type(e).__name__})"
    return outs, log, None

# ---------------------------------------------------------------- 검색
def toks(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return [w for w in re.split(r"[^a-z0-9]+", s.lower()) if w and w not in STOP]
STOP = set("a an the of to and or for in on with is are be it its this that as by from into so then".split())

class BM25:
    def __init__(self, cat, k1=1.2, b=0.75):
        self.names = list(cat); self.docs = [toks(f"{t['name'].replace('_', ' ')} {t['path']} {t['desc']} {' '.join(t['args'])}") for t in cat.values()]
        self.N = len(self.docs); self.avg = sum(map(len, self.docs)) / self.N; self.k1, self.b = k1, b
        self.df = collections.Counter(w for d in self.docs for w in set(d)); self.tf = [collections.Counter(d) for d in self.docs]
        self.index_tokens = sum(map(len, self.docs))
    def top(self, query, k):
        q = toks(query); sc = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q:
                if w not in tf: continue
                idf = math.log(1 + (self.N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                s += idf * tf[w] * (self.k1 + 1) / (tf[w] + self.k1 * (1 - self.b + self.b * len(self.docs[i]) / self.avg))
            sc.append((s, i))
        sc.sort(key=lambda x: (-x[0], self.names[x[1]]))
        return [self.names[i] for s, i in sc[:k]]

def providers(cat):
    P = collections.defaultdict(list)
    for t in cat.values():
        for f in t["provides"]: P[f].append(t["name"])
    return P

def closure(seed, cat, facts, P, counter=None):
    """seed 도구 하나의 경로: 선행 조건을 제공하는 도구를 거슬러 모두 + 완료 증거 도구. 처음 상태에서 이미 참인 사실은 펼치지 않는다."""
    out, todo = set(), [seed]
    while todo:
        n = todo.pop()
        if n in out or n not in cat: continue
        out.add(n)
        if counter is not None: counter["specs_read"] += 1
        t = cat[n]
        for f in t["requires"]:
            if f in facts: continue
            todo.extend(p for p in P.get(f, []) if p != n)
        if t.get("evidence"): todo.append(t["evidence"])
    return out

K = 8
def expose(cond, goal, cat, facts, cache=None, counter=None):
    seeds = BM25(cat).top(goal, K)
    if cond == "a": return set(seeds)
    P = providers(cat); out = set(seeds)
    for s in seeds:
        if cond == "c" and cache is not None:
            key = (s, frozenset(facts))
            if key in cache and cache[key]["sig"] == sig(cache[key]["tools"], cat): out |= cache[key]["tools"]; continue
            got = closure(s, cat, facts, P, counter); cache[key] = {"tools": got, "sig": sig(got, cat)}; out |= got
        else:
            out |= closure(s, cat, facts, P, counter)
    return out

def sig(names, cat):
    """캐시 무효화 서명 — 경로에 든 도구의 현재 명세(없으면 없음 표시)와, 그 경로의 선행 사실을 제공하는 도구 목록."""
    P = providers(cat); parts = []
    for n in sorted(names):
        t = cat.get(n)
        if t is None: parts.append(f"{n}:MISSING"); continue
        parts.append(json.dumps([n, t["args"], t["requires"], t["provides"], t.get("evidence")], sort_keys=True))
        for f in t["requires"]: parts.append(f"{f}<-{sorted(P.get(f, []))}")
    return "|".join(parts)

def selftest():
    bad = 0
    for ver in (1, 2):
        cat = C.catalog(ver)
        for f in FL.FLOWS:
            plan = [{"tool": n, "args": a} for n, a in f["gold"][ver]]
            st = FL.init_state(f); outs, log, err = execute(plan, st, cat, ver, set(cat))
            ok = err is None and f["ok"](st)
            if not ok: bad += 1; print("[FAIL] 정답 경로", ver, f["fid"], err)
            st0 = FL.init_state(f)
            if f["ok"](st0): bad += 1; print("[FAIL] 처음부터 성공", ver, f["fid"])
            # 음성 대조: 첫 단계(선행)를 빼면 실패해야 한다
            st = FL.init_state(f); outs, log, err = execute(plan[1:], st, cat, ver, set(cat))
            if err is None and f["ok"](st): print("[주의] 첫 단계 없이도 성공", ver, f["fid"], plan[0]["tool"])
    # 반대 판 정답을 넣으면 바뀐 흐름은 실패해야 한다(개정이 실제로 막는가)
    for f in FL.FLOWS:
        plan = [{"tool": n, "args": a} for n, a in f["gold"][1]]
        cat = C.catalog(2); st = FL.init_state(f); outs, log, err = execute(plan, st, cat, 2, set(cat))
        changed = f["gold"][1] != f["gold"][2]
        if changed and err is None and f["ok"](st): bad += 1; print("[FAIL] v1 정답이 v2 에서도 통과", f["fid"])
    print("selftest", "[PASS]" if bad == 0 else f"[FAIL] {bad}")
    return bad

if __name__ == "__main__": raise SystemExit(selftest())

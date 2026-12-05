"""E3 실행 — 계획 모델 2종 × 판 2 × 흐름 20 × 비교군 (a)(b) × 3회. (c) 는 노출이 (b) 와 같아(expo.py 로 확인) 계획 호출을 다시 하지 않는다.
사용: run_e3.py <spark|claude>  · 결과 work/runs.jsonl (키로 이어 돌리기)"""
import json, os, pathlib, re, signal, subprocess, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import engine as G, catalog as C, flows as FL

E = pathlib.Path(__file__).resolve().parent.parent; OUT = E / "work/runs.jsonl"; LOCK = threading.Lock()
MODELS = {"spark": "qwen3.8:27b", "claude": "claude-sonnet-5-5"}
SYSTEM = """You plan HTTP API calls for an AAS Studio server (asset administration shells, edge devices, integrations).
You get a goal, the situation, and the only tools you may use. Return ONLY a JSON object: {"plan": [{"tool": "<name>", "args": {...}}, ...]}.
Rules:
- Use only the listed tools, with their argument names.
- To use a value returned by an earlier step write "$N.field" (N = step number from 1). Filter a list with [key=value], e.g. "$1.devices[name=Press-01].device_id". A filter that matches several elements gives the list of them.
- Steps run in order and stop at the first error.
- Reach the goal, then stop. No explanations outside the JSON."""
SITUATION = "You are logged in to the server with an administrator session."

def call_spark(system, user):
    body = json.dumps({"model": MODELS["spark"], "think": False, "stream": False,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    t = time.time(); req = urllib.request.Request("http://127.0.0.1:11434/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2400) as r: d = json.loads(r.read())
    return dict(text=d["message"]["content"], sec=round(time.time() - t, 2), in_tok=d.get("prompt_eval_count"), out_tok=d.get("eval_count"), usd=0.0)

def call_claude(system, user):
    t = time.time()
    p = subprocess.Popen(["claude", "-p", "--model", MODELS["claude"], "--tools", "", "--setting-sources", "", "--strict-mcp-config",
                          "--no-session-persistence", "--system-prompt", system, "--output-format", "json"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(E / "work"), start_new_session=True)
    try: out, err = p.communicate(user, timeout=600)
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); raise RuntimeError("claude timeout")
    d = json.loads(out)
    if d.get("is_error"): raise RuntimeError(str(d.get("result"))[:300])
    u = d.get("usage", {})
    return dict(text=d["result"], sec=round(time.time() - t, 2), in_tok=(u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0), out_tok=u.get("output_tokens"), usd=d.get("total_cost_usd"))
CALL = {"spark": call_spark, "claude": call_claude}

def parse_plan(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m: return None
    try: d = json.loads(m.group(0))
    except json.JSONDecodeError: return None
    p = d.get("plan") if isinstance(d, dict) else None
    return p if isinstance(p, list) else None

def user_text(f, cat, exposed):
    tools = "\n".join(C.spec_text(cat[n]) for n in sorted(exposed))
    return f"Goal: {f['goal']}\nSituation: {SITUATION}\nTools:\n{tools}"

def episode(model, ver, f, cond, run, exposed):
    cat = C.catalog(ver); st = FL.init_state(f); tries = []; log_all = []
    u = user_text(f, cat, exposed)
    r = CALL[model](SYSTEM, u); plan = parse_plan(r["text"]); tries.append(dict(r, plan=plan))
    outs, log, err = G.execute(plan or [], st, cat, ver, exposed) if plan is not None else ([], [], "plan was not valid JSON")
    log_all += log
    if err is not None:
        seen = "\n".join(f"step {i+1} {l['tool']}: " + (json.dumps(o)[:1500] if l["ok"] else l["err"]) for i, (l, o) in enumerate(zip(log, outs)))
        u2 = u + f"\n\nYour plan ran until an error.\n{seen}\nError: {err}\nThe steps that succeeded already took effect. Write a new plan for the remaining work only. You may use literal values from the outputs above; $N refers to the steps of the new plan."
        r = CALL[model](SYSTEM, u2); plan2 = parse_plan(r["text"]); tries.append(dict(r, plan=plan2))
        outs2, log2, err = G.execute(plan2 or [], st, cat, ver, exposed) if plan2 is not None else ([], [], "plan was not valid JSON")
        log_all += log2
    return dict(success=bool(f["ok"](st)), final_err=err, log=log_all, tries=tries)

def done():
    return {json.loads(l)["key"] for l in OUT.read_text().splitlines()} if OUT.exists() else set()

def main(model):
    rows = json.loads((E / "work/exposure.json").read_text())
    expo = {(r["fid"], r["ver"], r["cond"]): set(r["exposed"]) for r in rows}
    jobs = [(ver, f, cond, run) for run in (1, 2, 3) for ver in (1, 2) for f in FL.FLOWS for cond in "ab"]
    have = done(); todo = [j for j in jobs if f"{model}|v{j[0]}|{j[1]['fid']}|{j[2]}|{j[3]}" not in have]
    print(f"[{model}] 남은 {len(todo)}", flush=True)
    def job(j):
        ver, f, cond, run = j; key = f"{model}|v{ver}|{f['fid']}|{cond}|{run}"
        try: res = episode(model, ver, f, cond, run, expo[(f["fid"], ver, cond)])
        except Exception as e: print(f"[오류] {key} {e}", flush=True); return
        rec = dict(key=key, model=model, ver=ver, fid=f["fid"], cond=cond, run=run, n_exposed=len(expo[(f["fid"], ver, cond)]), **res)
        with LOCK:
            with OUT.open("a") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with ThreadPoolExecutor(4 if model == "claude" else 1) as ex: list(ex.map(job, todo))
    print(f"[{model}] 끝", flush=True)

if __name__ == "__main__": main(sys.argv[1])

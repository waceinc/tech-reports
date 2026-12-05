"""변환 · 집계 의미 채점 — 채점자는 어느 모델 답인지 모른다. 결과 work/ratings.jsonl."""
import json, pathlib, sys, threading, random
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import run_e1 as R
E = R.E; OUT = E / "work/ratings.jsonl"; LOCK = threading.Lock()
RATER = {"opus": ("claude", "claude-opus-5-5"), "qwen": ("spark", "qwen3.8:27b")}
SYS = """You grade a data lineage description against a reference. Score each field separately:
2 = same meaning as the reference (units, filters, joins, conditions and grouping all consistent), 1 = partly right (main idea right but a condition, unit or step missing or wrong), 0 = wrong or missing.
Return ONLY JSON: {"transformation": 0|1|2, "aggregation": 0|1|2}"""
def done():
    s = set()
    if OUT.exists():
        for l in OUT.read_text().splitlines(): s.add(json.loads(l)["key"])
    return s
def job(rater, c):
    it = R.ITEMS[[i["qid"] for i in R.ITEMS].index(c["qid"])]
    p = c.get("parsed") or {}
    user = (f"Target column: {it['target_table']}.{it['column']}\n\nReference:\ntransformation: {it['gold']['transformation']}\naggregation: {it['gold']['aggregation']}\n\n"
            f"Candidate:\ntransformation: {p.get('transformation')}\naggregation: {p.get('aggregation')}")
    kind, model = RATER[rater]
    if kind == "claude":
        R.MODELS["claude"] = model; r = R.call_claude(SYS, user)
    else:
        r = R.call_spark(SYS, user)
    rec = dict(key=f"{rater}|{c['key']}", rater=rater, ext_key=c["key"], model=c["model"], run=c["run"], qid=c["qid"], score=R.parse_json(r["text"]), usd=r["usd"])
    with LOCK:
        with OUT.open("a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
if __name__ == "__main__":
    rater, models = sys.argv[1], sys.argv[2].split(",")
    calls = [json.loads(l) for l in (E / "work/calls.jsonl").read_text().splitlines()]
    have = done()
    todo = [c for c in calls if c["kind"] == "ext" and c["run"] in (1, 2, 3) and c["model"] in models and f"{rater}|{c['key']}" not in have]
    random.Random(1).shuffle(todo)
    print(rater, "남은", len(todo), flush=True)
    def safe(c):
        for _ in range(3):
            try: return job(rater, c)
            except Exception as ex: print("[재시도]", c["key"], str(ex)[:150], flush=True)
        print("[FAIL]", c["key"], flush=True)
    with ThreadPoolExecutor(4 if RATER[rater][0] == "claude" else 1) as ex: list(ex.map(safe, todo))
    print(rater, "끝", flush=True)

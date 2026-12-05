"""E3 시험용 대역 — AAS Studio API(vexplor-aas origin/main d3f4e80)의 업무 경로를 상태 기계로 흉내 낸다.

선행 조건 · 오류 코드는 경로 파일 머리 설명과 처리 코드에서 옮겼다(E3_결과.md §1-1 표). v2 는 이름 · 인자 · 선행 조건을
일부 바꾼 가상 개정판이다(실제 출시판 아님). 대역 기준 성공률만 말한다.
"""
import copy, re, subprocess

class ToolError(Exception):
    def __init__(self, status, msg): super().__init__(f"{status} {msg}"); self.status = status

def need(cond, status, msg):
    if not cond: raise ToolError(status, msg)

# ---------------------------------------------------------------- 상태 도움
def dev(st, i):
    d = st["devices"].get(i); need(d is not None, 404, f"device {i} not found"); return d
def pkg(st, i):
    p = st["packages"].get(i); need(p is not None, 404, f"package {i} not found"); return p
def sub(st, i):
    s = st["subs"].get(i); need(s is not None, 404, f"subscription {i} not found"); return s
def rev_arg(a, key, current):
    v = a.get(key)
    need(v not in (None, ""), 428, f"{key} required (precondition)")
    need(str(v).strip('"') == str(current), 412, f"{key} {v} is stale; current revision is different")
def nid(st, prefix):
    st["seq"] += 1; return f"{prefix}{st['seq']}"

# ---------------------------------------------------------------- 처리기 (st, a, ver) -> 출력
def h_edge_status(st, a, v): return {"enabled": st["edge_on"], "switchable": st["edge_switchable"], "preapproval_revision": st["preapproval_rev"]}
def h_edge_enable(st, a, v):
    need(st["edge_switchable"], 409, "EDGE is set by the server; the screen may not switch it")
    st["edge_on"] = bool(a.get("enabled", True)); return {"enabled": st["edge_on"]}
def h_code_create(st, a, v):
    need(st["edge_on"], 409, "edge is off; enable it first")
    ar = a.get("approve_revision")
    if ar not in (None, ""): need(str(ar) == str(st["preapproval_rev"]), 409, "approve_revision is not the revision shown in GET /edge/status")
    c = nid(st, "CODE-"); st["codes"][c] = {"preapproved": ar not in (None, "")}
    return {"code": c, "expires_at": "2026-12-05T10:00:00Z", "preapproved": st["codes"][c]["preapproved"]}
def h_devices(st, a, v): return {"devices": [{"device_id": k, "name": d["name"], "status": d["status"], "list_changed": d["list_rev"] != d.get("approved_rev")} for k, d in st["devices"].items()]}
def h_preview(st, a, v):
    d = dev(st, a.get("device_id")); d["previewed"] = True; return {"revision": d["list_rev"], "tags": d["tags"]}
def h_approve(st, a, v):
    d = dev(st, a.get("device_id")); key = "list_revision" if v == 2 else "revision"
    r = a.get(key); need(r not in (None, ""), 400, f"{key} required")
    need(str(r) == str(d["list_rev"]), 409, "revision differs from the current read list; preview again")
    need(d["status"] in ("pending", "approved"), 409, f"device is {d['status']}")
    d["status"] = "approved"; d["approved_rev"] = d["list_rev"]; return {"device_id": a["device_id"], "status": "approved"}
def h_pause(st, a, v):
    d = dev(st, a.get("device_id")); need(d["status"] == "approved", 409, f"device is {d['status']}, not running"); d["status"] = "paused"; return {"status": "paused"}
def h_resume(st, a, v):
    d = dev(st, a.get("device_id")); need(d["status"] == "paused", 409, f"device is {d['status']}, not paused"); d["status"] = "approved"; return {"status": "approved"}
def h_revoke(st, a, v):
    d = dev(st, a.get("device_id")); d["status"] = "revoked"; return {"status": "revoked"}
def h_history(st, a, v):
    d = dev(st, a.get("device_id")); return {"points": 288 if d["status"] == "approved" else 0}
def h_certs(st, a, v):
    return {"trusted": [{"thumbprint": t, "subject": s} for t, (s, k) in st["certs"].items() if k == "trusted"],
            "rejected": [{"thumbprint": t, "subject": s} for t, (s, k) in st["certs"].items() if k == "rejected"]}
def h_trust(st, a, v):
    need(st["opcua_secure"], 409, "OPC UA server is off or insecure: no trust store")
    t = a.get("thumbprint"); need(t in st["certs"] and st["certs"][t][1] == "rejected", 404, f"no rejected certificate {t}")
    st["certs"][t] = (st["certs"][t][0], "trusted"); return {"thumbprint": t, "state": "trusted"}
def host_of(url): m = re.match(r"https?://([^/:]+)", str(url or "")); return m.group(1) if m else ""
def h_sub_create(st, a, v):
    url = a.get("url"); need(str(url).startswith("https://"), 422, "url must be https")
    need(not re.match(r"(localhost|127\.|10\.|192\.168\.)", host_of(url)), 422, "egress policy refuses private address")
    if v == 2: need(host_of(url) in st["egress_allow"], 422, f"host {host_of(url)} is not on the egress allowlist")
    i = nid(st, "sub_"); st["subs"][i] = {"url": url, "active": True, "secret_ver": 1, "types": a.get("event_types") or [], "deliveries": {}}
    return {"id": i, "secret": "whsec_shown_once"}
def h_egress_add(st, a, v):
    h = a.get("host"); need(h and not re.match(r"(localhost|127\.|10\.|192\.168\.)", h), 422, "invalid host"); st["egress_allow"].add(h); return {"host": h, "allowed": True}
def h_subs(st, a, v): return {"subscriptions": [{"id": k, "url": s["url"], "active": s["active"]} for k, s in st["subs"].items()]}
def h_sub_get(st, a, v): s = sub(st, a.get("id")); return {"id": a["id"], "url": s["url"], "active": s["active"], "secret_hint": "…%d" % s["secret_ver"]}
def h_sub_test(st, a, v):
    s = sub(st, a.get("id")); need(s["active"], 409, "subscription is paused")
    d = nid(st, "dlv_"); s["deliveries"][d] = {"status": "delivered", "event_type": "test"}; s["tested"] = True; return {"delivery_id": d, "status": "delivered"}
def h_sub_rotate(st, a, v): s = sub(st, a.get("id")); s["secret_ver"] += 1; return {"secret": "whsec_new_shown_once"}
def h_sub_update(st, a, v):
    s = sub(st, a.get("id"))
    if "active" in a: s["active"] = bool(a["active"])
    if a.get("url"): s["url"] = a["url"]
    return {"id": a["id"], "active": s["active"]}
def h_sub_delete(st, a, v): sub(st, a.get("id")); del st["subs"][a["id"]]; return {"deleted": True}
def h_deliveries(st, a, v): s = sub(st, a.get("id")); return {"deliveries": [{"delivery_id": k, **d} for k, d in s["deliveries"].items()]}
def h_redeliver(st, a, v):
    for s in st["subs"].values():
        d = s["deliveries"].get(a.get("delivery_id"))
        if d:
            need(d["status"] == "failed", 409, "only a failed delivery can be redelivered"); d["status"] = "delivered"; return {"status": "delivered"}
    raise ToolError(404, "delivery not found")
def h_replay(st, a, v): sub(st, a.get("id")); return {"queued": 3}
def h_cfg_get(st, a, v): return {"revision": st["cfg_rev"], "shifts": st["shifts"]}
def h_cfg_validate(st, a, v):
    need(isinstance(a.get("shifts"), list) and a["shifts"], 400, "shifts required"); st["seq"] += 1
    st["validated"][f"val_{st['seq']}"] = a["shifts"]; return {"validation_id": f"val_{st['seq']}", "ok": True}
def h_cfg_put(st, a, v):
    rev_arg(a, "if_match", st["cfg_rev"]); need(isinstance(a.get("shifts"), list) and a["shifts"], 400, "shifts required")
    if v == 2: need(a.get("validation_id") in st["validated"], 409, "validation_id from the validation call is required")
    st["shifts"] = a["shifts"]; st["cfg_rev"] += 1; return {"revision": st["cfg_rev"]}
def h_pcfg_get(st, a, v): p = pkg(st, a.get("package_id")); return {"revision": p["cfg_rev"], "state_tag": p.get("state_tag")}
def h_pcfg_put(st, a, v):
    p = pkg(st, a.get("package_id")); rev_arg(a, "if_match", p["cfg_rev"]); need(a.get("state_tag"), 400, "state_tag required")
    p["state_tag"] = a["state_tag"]; p["cfg_rev"] += 1; return {"revision": p["cfg_rev"]}
def h_segments(st, a, v):
    p = pkg(st, a.get("package_id")); need(p.get("state_tag"), 409, "no state tag configured for this package"); p["segments_read"] = True
    return {"segments": [{"state": "RUN", "minutes": 410}, {"state": "STOP", "minutes": 70}]}
def h_xref_get(st, a, v): p = pkg(st, a.get("package_id")); return {"revision": p["xref_rev"], "refs": p["xrefs"]}
def h_xref_put(st, a, v):
    p = pkg(st, a.get("package_id")); rev_arg(a, "if_match", p["xref_rev"]); p["xrefs"] = a.get("refs") or []; p["xref_rev"] += 1; return {"revision": p["xref_rev"]}
def h_xref_import(st, a, v):
    rows = a.get("rows"); need(isinstance(rows, list) and rows, 400, "rows required")
    dry = str(a.get("dry_run")).lower() in ("1", "true")
    if dry:
        st["seq"] += 1; st["diffs"][f"diff_{st['seq']}"] = rows; return {"diff_id": f"diff_{st['seq']}", "added": len(rows), "changed": 0}
    if v == 2: need(a.get("diff_id") in st["diffs"], 409, "diff_id from a dry run is required to commit")
    st["imported"] += len(rows); return {"imported": len(rows)}
def h_pkgs(st, a, v): return {"packages": [{"package_id": k, "name": p["name"]} for k, p in st["packages"].items()]}
def new_pkg(name, **kw): return {"name": name, "cfg_rev": 1, "xref_rev": 1, "xrefs": [], "nodes": ["root"], "aid": False, "values": 0, "derive": None, "lint": [], **kw}
def h_pkg_new(st, a, v):
    need(a.get("name"), 400, "name required"); i = nid(st, "pkg_"); st["packages"][i] = new_pkg(a["name"]); return {"package_id": i}
def h_clone(st, a, v):
    p = pkg(st, a.get("package_id")); i = nid(st, "pkg_"); q = copy.deepcopy(p); q["name"] = a.get("name") or p["name"] + " copy"; st["packages"][i] = q; return {"package_id": i}
def h_hier(st, a, v): p = pkg(st, a.get("package_id")); return {"nodes": p["nodes"]}
def h_node_add(st, a, v):
    p = pkg(st, a.get("package_id")); par = a.get("parent_name" if v == 2 else "parent") or "root"
    if v == 2 and a.get("parent") and not a.get("parent_name"): raise ToolError(400, "unknown argument parent; use parent_name")
    need(par in p["nodes"], 409, f"parent node {par} does not exist"); need(a.get("name"), 400, "name required")
    p["nodes"].append(a["name"]); return {"nodes": p["nodes"]}
def h_lint(st, a, v): p = pkg(st, a.get("package_id")); return {"issues": [{"rule_id": r, "pointer": q, "message": m} for r, q, m in p["lint"]]}
def h_fix_prev(st, a, v): p = pkg(st, a.get("package_id")); return {"items": [{"rule_id": r, "pointer": q, "message": m} for r, q, m in p["lint"]]}
def h_fix(st, a, v):
    p = pkg(st, a.get("package_id")); sel = a.get("select")
    if sel is None: p["lint"] = []; return {"applied": "all"}
    need(isinstance(sel, list), 400, "select must be a list of {rule_id, pointer}")
    keys = {(s.get("rule_id"), s.get("pointer")) for s in sel if isinstance(s, dict)}
    before = len(p["lint"]); p["lint"] = [x for x in p["lint"] if (x[0], x[1]) not in keys]; return {"applied": before - len(p["lint"])}
def h_aid(st, a, v):
    p = pkg(st, a.get("package_id")); need(p.get("idshort", True), 400, "AAS idShort required")
    need(a.get("endpoint"), 400, "endpoint required"); p["aid"] = True; p["endpoint"] = a["endpoint"]; return {"created": "AssetInterfacesDescription"}
def h_preflight(st, a, v):
    p = pkg(st, a.get("package_id")); need(p["aid"], 404, "AssetInterfacesDescription submodel missing"); st["seq"] += 1
    st["preflights"][f"pf_{st['seq']}"] = a["package_id"]; return {"preflight_id": f"pf_{st['seq']}", "reachable": True}
def h_collect(st, a, v):
    p = pkg(st, a.get("package_id")); need(p["aid"], 404, "AssetInterfacesDescription submodel missing: no address to collect")
    if v == 2: need(st["preflights"].get(a.get("preflight_id")) == a["package_id"], 409, "preflight_id for this package is required")
    p["values"] += 12; return {"samples": 12}
def h_values(st, a, v): p = pkg(st, a.get("package_id")); return {"count": p["values"]}
def h_deriv_get(st, a, v):
    p = pkg(st, a.get("package_id")); d = p["derive"]
    if not d: return {"linked": False, "plan": []}
    return {"linked": True, "source": d["source"], "plan": [{"key": k} for k in d["pending"]]}
def h_deriv_link(st, a, v):
    p = pkg(st, a.get("package_id")); s = a.get("source_package_id"); pkg(st, s)
    p["derive"] = {"source": s, "pending": list(st["packages"][s].get("type_changes", []))}; return {"linked": True}
def h_deriv_apply(st, a, v):
    p = pkg(st, a.get("package_id")); need(p["derive"], 409, "this file is not linked to a type file")
    keys = a.get("keys"); keys = p["derive"]["pending"] if keys is None else keys
    bad = [k for k in keys if k not in p["derive"]["pending"]]; need(not bad, 409, f"keys not in the current plan: {bad}")
    p.setdefault("applied", []).extend(keys); p["derive"]["pending"] = [k for k in p["derive"]["pending"] if k not in keys]; return {"applied": keys}
def h_creq(st, a, v):
    rs = [{"id": k, **r} for k, r in st["creqs"].items()]
    if a.get("code"): rs = [r for r in rs if r["code"] == a["code"]]
    return {"requests": rs}
def h_capprove(st, a, v):
    r = st["creqs"].get(a.get("id")); need(r, 404, "request not found"); need(r["status"] == "waiting", 409, f"request already {r['status']}")
    sc = a.get("scopes")
    if v == 2: need(isinstance(sc, list) and sc, 400, "scopes required")
    sc = r["scopes"] if sc is None else sc; need(set(sc) <= set(r["scopes"]) and sc, 400, "scopes must be a non-empty subset of the requested")
    r["status"] = "approved"; g = nid(st, "grant_"); st["grants"][g] = {"app": r["app"], "scopes": sc}; return {"grant_id": g}
def h_cdeny(st, a, v):
    r = st["creqs"].get(a.get("id")); need(r, 404, "request not found"); r["status"] = "denied"; return {"status": "denied"}
def h_grants(st, a, v): return {"grants": [{"grant_id": k, **g} for k, g in st["grants"].items()]}
def h_grevoke(st, a, v): g = st["grants"].get(a.get("grant_id")); need(g, 404, "grant not found"); g["revoked"] = True; return {"revoked": True}
def h_user_create(st, a, v):
    need(a.get("email") and a.get("role") in ("viewer", "editor", "admin"), 400, "email and role(viewer|editor|admin) required")
    i = nid(st, "user_"); st["users"][i] = {"email": a["email"], "role": a["role"]}; return {"user_id": i}
def h_user_update(st, a, v):
    u = st["users"].get(a.get("user_id")); need(u, 404, "user not found")
    if a.get("role"): u["role"] = a["role"]
    return {"user_id": a["user_id"], "role": u["role"]}
def h_events(st, a, v): return {"events": [{"type": "package.changed"}], "next_after": 120}
def h_ok(st, a, v): return {"ok": True}

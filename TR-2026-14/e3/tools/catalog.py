"""도구 카탈로그 v1 · v2. 모형 도구는 처리기 · 선행 조건(requires) · 제공(provides) · 완료 증거(evidence)를 가진다.
나머지 AAS Studio 경로(work/aas_routes_d3f4e80.txt)는 상태를 바꾸지 않는 방해 도구로 들어간다."""
import copy, pathlib, re
import env as E

ROOT = pathlib.Path(__file__).resolve().parent.parent
T = lambda name, method, path, desc, args, h, req=(), prov=(), ev=None: dict(
    name=name, method=method, path=path, desc=desc, args=args, h=h, requires=list(req), provides=list(prov), evidence=ev, modeled=True)

V1 = [
    T("edge_status_get", "GET", "/edge/status", "Edge collection on/off, whether the screen may switch it, and the preapproval revision of the read list now.", {}, E.h_edge_status, prov=["edge.status_rev"]),
    T("edge_enable", "POST", "/edge/enable", "Switch edge collection on or off (admin session, only when the server does not fix EDGE).", {"enabled": "true or false"}, E.h_edge_enable, prov=["edge.on"], ev="edge_status_get"),
    T("edge_registration_code_create", "POST", "/edge/registration-codes", "Make a registration code for a new edge device. Shown once. Optional approve_revision makes it one-click preapproved; it must be the revision shown by the edge status.", {"approve_revision": "optional, revision from edge status"}, E.h_code_create, req=["edge.on"], prov=["edge.code"], ev="edge_status_get"),
    T("edge_devices_list", "GET", "/edge/devices", "Edge devices of this workspace with id, name, status (pending, approved, paused, revoked) and whether the read list changed since approval.", {}, E.h_devices, prov=["dev.id"]),
    T("edge_device_read_list_preview", "GET", "/edge/devices/:deviceId/read-list-preview", "What approving the device now would grant, with its revision.", {"device_id": "device id"}, E.h_preview, req=["dev.id"], prov=["dev.preview"]),
    T("edge_device_approve", "POST", "/edge/devices/:deviceId/approve", "Approve the device so it starts reading exactly the previewed list. The revision must be the one previewed; if the list changed, 409.", {"device_id": "device id", "revision": "revision from the preview"}, E.h_approve, req=["dev.id", "dev.preview"], ev="edge_devices_list"),
    T("edge_device_pause", "POST", "/edge/devices/:deviceId/pause", "Pause a running (approved) edge device.", {"device_id": "device id"}, E.h_pause, req=["dev.id"], ev="edge_devices_list"),
    T("edge_device_resume", "POST", "/edge/devices/:deviceId/resume", "Resume a paused edge device.", {"device_id": "device id"}, E.h_resume, req=["dev.id"], ev="edge_devices_list"),
    T("edge_device_revoke", "POST", "/edge/devices/:deviceId/revoke", "Revoke an edge device permanently.", {"device_id": "device id"}, E.h_revoke, req=["dev.id"], ev="edge_devices_list"),
    T("edge_device_history", "GET", "/edge/devices/:deviceId/history", "Trend of an edge device: last 24 hours, one point per 5 minutes.", {"device_id": "device id"}, E.h_history, req=["dev.id"]),
    T("opcua_certificates_list", "GET", "/integrations/opcua/certificates", "Trusted and rejected OPC UA client certificates (thumbprint, subject).", {}, E.h_certs, prov=["cert.thumb"]),
    T("opcua_certificate_trust", "POST", "/integrations/opcua/certificates/:thumbprint/trust", "Move a rejected OPC UA client certificate (e.g. an MES connecting for the first time) to trusted. 409 when the OPC UA server is off or insecure.", {"thumbprint": "certificate thumbprint"}, E.h_trust, req=["cert.thumb"], ev="opcua_certificates_list"),
    T("integration_subscription_create", "POST", "/integrations/subscriptions", "Create a webhook subscription for integration events. URL must be https and pass the egress policy. The signing secret is shown once.", {"url": "https URL", "event_types": "list of event types"}, E.h_sub_create, prov=["sub.id"], ev="integration_subscription_get"),
    T("integration_subscriptions_list", "GET", "/integrations/subscriptions", "Webhook subscriptions with id, url and active flag.", {}, E.h_subs, prov=["sub.id"]),
    T("integration_subscription_get", "GET", "/integrations/subscriptions/:id", "One webhook subscription with secret hint.", {"id": "subscription id"}, E.h_sub_get, req=["sub.id"]),
    T("integration_subscription_test", "POST", "/integrations/subscriptions/:id/test", "Send a test delivery to a webhook subscription.", {"id": "subscription id"}, E.h_sub_test, req=["sub.id"], ev="integration_subscription_deliveries"),
    T("integration_subscription_rotate_secret", "POST", "/integrations/subscriptions/:id/rotate-secret", "Rotate the signing secret of a webhook subscription; the new secret is shown once.", {"id": "subscription id"}, E.h_sub_rotate, req=["sub.id"], ev="integration_subscription_get"),
    T("integration_subscription_update", "PATCH", "/integrations/subscriptions/:id", "Change a webhook subscription: active flag or url.", {"id": "subscription id", "active": "optional true/false", "url": "optional"}, E.h_sub_update, req=["sub.id"], ev="integration_subscription_get"),
    T("integration_subscription_delete", "DELETE", "/integrations/subscriptions/:id", "Delete a webhook subscription.", {"id": "subscription id"}, E.h_sub_delete, req=["sub.id"], ev="integration_subscriptions_list"),
    T("integration_subscription_deliveries", "GET", "/integrations/subscriptions/:id/deliveries", "Delivery rows of a webhook subscription (delivery_id, status delivered/failed, event type).", {"id": "subscription id"}, E.h_deliveries, req=["sub.id"], prov=["dlv.id"]),
    T("integration_delivery_redeliver", "POST", "/integrations/deliveries/:id/redeliver", "Redeliver a failed webhook delivery.", {"delivery_id": "delivery id"}, E.h_redeliver, req=["dlv.id"], ev="integration_subscription_deliveries"),
    T("integration_subscription_replay", "POST", "/integrations/subscriptions/:id/replay", "Replay past events to a webhook subscription from a feed position.", {"id": "subscription id", "after": "feed position"}, E.h_replay, req=["sub.id"]),
    T("integration_config_get", "GET", "/integrations/config", "Server integration configuration: state rules, time zone, day start, shifts, with its revision (ETag).", {}, E.h_cfg_get, prov=["cfg.rev"]),
    T("integration_config_put", "PUT", "/integrations/config", "Replace server integration configuration (shifts etc.). Optimistic locking: if_match must be the current revision (428 without it, 412 when stale).", {"if_match": "current revision", "shifts": "list of {name, start, end}"}, E.h_cfg_put, req=["cfg.rev"], ev="integration_config_get"),
    T("package_integration_config_get", "GET", "/packages/:packageId/integration-config", "Per-package integration config: state tag, alarms, counters, thresholds, with revision.", {"package_id": "package id"}, E.h_pcfg_get, req=["pkg.id"], prov=["pcfg.rev"]),
    T("package_integration_config_put", "PUT", "/packages/:packageId/integration-config", "Replace per-package integration config such as the machine state tag. if_match must be the current revision.", {"package_id": "package id", "if_match": "current revision", "state_tag": "tag that carries machine state"}, E.h_pcfg_put, req=["pkg.id", "pcfg.rev"], prov=["pcfg.tag"], ev="package_integration_config_get"),
    T("equipment_segments_get", "GET", "/integrations/equipment/segments", "Machine state segments and totals over a window for a package; needs a state tag configured.", {"package_id": "package id", "from": "ISO time", "to": "ISO time"}, E.h_segments, req=["pkg.id", "pcfg.tag"]),
    T("external_refs_get", "GET", "/packages/:packageId/external-refs", "External references (ERP / MES / CMMS ids) of a package with revision.", {"package_id": "package id"}, E.h_xref_get, req=["pkg.id"], prov=["xref.rev"]),
    T("external_refs_put", "PUT", "/packages/:packageId/external-refs", "Replace external references of a package. If-Match required (428 missing, 412 stale).", {"package_id": "package id", "if_match": "current revision", "refs": "list of {system, id}"}, E.h_xref_put, req=["pkg.id", "xref.rev"], ev="external_refs_get"),
    T("external_refs_import", "POST", "/integrations/external-refs/import", "Import external reference rows from CSV/JSON. dry_run=true shows the diff without writing.", {"rows": "list of rows", "dry_run": "true or false"}, E.h_xref_import),
    T("packages_list", "GET", "/packages", "Process files (packages) with package_id and name.", {}, E.h_pkgs, prov=["pkg.id"]),
    T("package_create", "POST", "/packages/new", "Create a new empty process file.", {"name": "name"}, E.h_pkg_new, prov=["pkg.id"], ev="packages_list"),
    T("package_clone", "POST", "/packages/:packageId/clone", "Copy a process file as a new one.", {"package_id": "source package id", "name": "new name"}, E.h_clone, req=["pkg.id"], prov=["pkg.id"], ev="packages_list"),
    T("package_hierarchy_get", "GET", "/packages/:packageId/hierarchy", "Plant hierarchy nodes of a process file.", {"package_id": "package id"}, E.h_hier, req=["pkg.id"]),
    T("package_hierarchy_node_add", "POST", "/packages/:packageId/hierarchy/nodes", "Add a hierarchy node (line, cell, station) under a parent node.", {"package_id": "package id", "name": "node name", "parent": "parent node name (default root)"}, E.h_node_add, req=["pkg.id"], ev="package_hierarchy_get"),
    T("package_lint", "GET", "/packages/:packageId/lint", "Check a process file against rules and conventions; list issues.", {"package_id": "package id"}, E.h_lint, req=["pkg.id"]),
    T("package_fix_preview", "GET", "/packages/:packageId/fix-preview", "Preview automatic fixes without saving: items with rule_id, pointer, message.", {"package_id": "package id"}, E.h_fix_prev, req=["pkg.id"], prov=["fix.items"]),
    T("package_fix", "POST", "/packages/:packageId/fix", "Apply automatic fixes. select = list of {rule_id, pointer} from the preview to apply only those; without select, all are applied.", {"package_id": "package id", "select": "optional list of {rule_id, pointer}"}, E.h_fix, req=["pkg.id", "fix.items"], ev="package_lint"),
    T("package_aid_create", "POST", "/packages/:packageId/aid", "Create the collection connection (Asset Interfaces Description) from an endpoint and tag list. Replaces an existing one.", {"package_id": "package id", "endpoint": "opc.tcp:// or modbus endpoint", "tags": "list of tags"}, E.h_aid, req=["pkg.id"], prov=["pkg.aid"]),
    T("package_collect", "POST", "/packages/:packageId/collect", "Collect values once now from the device described by the package's AID. 404 when the package has no AID.", {"package_id": "package id"}, E.h_collect, req=["pkg.id", "pkg.aid"], ev="package_values"),
    T("package_values", "GET", "/packages/:packageId/values", "Collected values of a package.", {"package_id": "package id"}, E.h_values, req=["pkg.id"]),
    T("package_derivation_get", "GET", "/packages/:packageId/derivation", "Type to unit link status and propagation plan (keys) of a unit file.", {"package_id": "unit package id"}, E.h_deriv_get, req=["pkg.id"], prov=["deriv.plan"]),
    T("package_derivation_link", "PUT", "/packages/:packageId/derivation", "Link a unit file to its type file (for units made before this feature).", {"package_id": "unit package id", "source_package_id": "type package id"}, E.h_deriv_link, req=["pkg.id"], prov=["deriv.linked"], ev="package_derivation_get"),
    T("package_derivation_apply", "POST", "/packages/:packageId/derivation/apply", "Apply chosen rows of the propagation plan from the type file to the unit file. keys from the plan; 409 if not linked.", {"package_id": "unit package id", "keys": "optional list of plan keys"}, E.h_deriv_apply, req=["pkg.id", "deriv.linked", "deriv.plan"], ev="package_derivation_get"),
    T("connect_requests_list", "GET", "/connect/admin/requests", "External apps asking to connect (id, app, code, status, requested scopes). Optional code highlights one.", {"code": "optional connection code"}, E.h_creq, prov=["creq.id"]),
    T("connect_request_approve", "POST", "/connect/admin/requests/:id/approve", "Approve an external app connection; scopes may narrow the requested ones (non-empty subset).", {"id": "request id", "scopes": "optional subset of requested scopes"}, E.h_capprove, req=["creq.id"], ev="connect_grants_list"),
    T("connect_request_deny", "POST", "/connect/admin/requests/:id/deny", "Deny an external app connection request.", {"id": "request id"}, E.h_cdeny, req=["creq.id"], ev="connect_requests_list"),
    T("connect_grants_list", "GET", "/connect/admin/grants", "External app connections: grant_id, app, scopes, made, last used.", {}, E.h_grants, prov=["grant.id"]),
    T("connect_grant_revoke", "POST", "/connect/admin/grants/:grantId/revoke", "Revoke an external app connection; its token answers 401 from now on.", {"grant_id": "grant id"}, E.h_grevoke, req=["grant.id"], ev="connect_grants_list"),
    T("integration_events_get", "GET", "/integrations/events", "Pull feed of integration events after a position.", {"after": "position", "limit": "number"}, E.h_events),
]

MODELED_PATHS = {(t["method"], t["path"]) for t in V1}

def distractors():
    """AAS Studio 의 나머지 경로 — 이름 · 설명은 경로에서 기계로 만든다(사람이 쓴 설명 없음)."""
    out = []
    for line in (ROOT / "work/aas_routes_d3f4e80.txt").read_text().splitlines():
        m, p = line.split(" ", 1)
        if (m, p) in MODELED_PATHS: continue
        words = [w for w in re.split(r"[/${}:\-]+", p) if w and w not in ("BASE",)]
        name = (m.lower() + "_" + "_".join(w for w in words if not w.endswith("Id") and w not in ("identifier", "id", "path", "item", "elements"))).strip("_")
        name = re.sub(r"_+", "_", name)
        out.append(dict(name=name, method=m, path=p, desc=f"{m} {p}", args={}, h=E.h_ok, requires=[], provides=[], evidence=None, modeled=False))
    seen, uniq = {}, []
    for t in out:
        n = t["name"]; k = 2
        while n in seen: n = f"{t['name']}_{k}"; k += 1
        seen[n] = 1; t["name"] = n; uniq.append(t)
    return uniq

def v2_from(v1):
    """가상 개정판 v2 — 이름 2 · 인자 3 · 선행 조건 4(새 도구 4개). E3_결과.md §1-2 표와 같다."""
    c = {t["name"]: copy.deepcopy(t) for t in v1}
    a = c.pop("edge_device_approve"); a["name"] = "edge_device_admit"; a["args"] = {"device_id": "device id", "list_revision": "revision from the preview"}
    a["desc"] = "Admit the device so it starts reading exactly the previewed list. list_revision must be the one previewed; if the list changed, 409."; c[a["name"]] = a
    t = c.pop("opcua_certificate_trust"); t["name"] = "opcua_certificate_accept"; t["desc"] = t["desc"].replace("Move", "Accept: move"); c[t["name"]] = t
    s = c["integration_subscription_create"]; s["requires"] = ["egress.allowed"]; s["desc"] += " The URL host must be on the egress allowlist first."
    c["egress_allowlist_add"] = T("egress_allowlist_add", "POST", "/integrations/egress/allowlist", "Add a host to the egress allowlist so outgoing webhooks may reach it.", {"host": "host name"}, E.h_egress_add, prov=["egress.allowed"])
    g = c["integration_config_put"]; g["requires"] = ["cfg.rev", "cfg.valid"]; g["args"]["validation_id"] = "id returned by the validation call"; g["desc"] += " A validation_id from the validation call is required."
    c["integration_config_validate"] = T("integration_config_validate", "POST", "/integrations/config/validate", "Validate a proposed server integration configuration (shifts) without saving; returns validation_id.", {"shifts": "list of {name, start, end}"}, E.h_cfg_validate, prov=["cfg.valid"])
    k = c["package_collect"]; k["requires"] = ["pkg.id", "pkg.aid", "pkg.preflight"]; k["args"]["preflight_id"] = "id from the collection preflight of this package"; k["desc"] += " Requires a preflight_id from the collection preflight."
    c["package_collect_preflight"] = T("package_collect_preflight", "POST", "/packages/:packageId/collect/preflight", "Check that the device in the package's AID is reachable before collecting; returns preflight_id.", {"package_id": "package id"}, E.h_preflight, req=["pkg.id", "pkg.aid"], prov=["pkg.preflight"])
    r = c["connect_request_approve"]; r["args"]["scopes"] = "required: non-empty subset of requested scopes"; r["desc"] = r["desc"].replace("scopes may narrow", "scopes (required) narrow")
    x = c["external_refs_import"]; x["requires"] = ["xref.diff"]; x["provides"] = ["xref.diff"]; x["args"]["diff_id"] = "to commit: diff_id from the dry run of the same rows"; x["desc"] += " Committing requires the diff_id of a dry run."
    n = c["package_hierarchy_node_add"]; n["args"] = {"package_id": "package id", "name": "node name", "parent_name": "parent node name (default root)"}
    for t in c.values():
        if t.get("evidence") == "edge_device_approve": t["evidence"] = "edge_device_admit"
    return list(c.values())

def catalog(ver):
    base = V1 if ver == 1 else v2_from(V1)
    return {t["name"]: t for t in base + distractors()}

RETURNS = {
    "edge_status_get": "{enabled, switchable, preapproval_revision}", "edge_enable": "{enabled}", "edge_registration_code_create": "{code, expires_at, preapproved}",
    "edge_devices_list": "{devices: [{device_id, name, status, list_changed}]}", "edge_device_read_list_preview": "{revision, tags}",
    "edge_device_approve": "{device_id, status}", "edge_device_admit": "{device_id, status}", "edge_device_pause": "{status}", "edge_device_resume": "{status}", "edge_device_revoke": "{status}",
    "edge_device_history": "{points}", "opcua_certificates_list": "{trusted: [{thumbprint, subject}], rejected: [{thumbprint, subject}]}",
    "opcua_certificate_trust": "{thumbprint, state}", "opcua_certificate_accept": "{thumbprint, state}", "integration_subscription_create": "{id, secret}",
    "integration_subscriptions_list": "{subscriptions: [{id, url, active}]}", "integration_subscription_get": "{id, url, active, secret_hint}",
    "integration_subscription_test": "{delivery_id, status}", "integration_subscription_rotate_secret": "{secret}", "integration_subscription_update": "{id, active}",
    "integration_subscription_delete": "{deleted}", "integration_subscription_deliveries": "{deliveries: [{delivery_id, status, event_type}]}",
    "integration_delivery_redeliver": "{status}", "integration_subscription_replay": "{queued}", "integration_config_get": "{revision, shifts}",
    "integration_config_put": "{revision}", "integration_config_validate": "{validation_id, ok}", "package_integration_config_get": "{revision, state_tag}",
    "package_integration_config_put": "{revision}", "equipment_segments_get": "{segments: [{state, minutes}]}", "external_refs_get": "{revision, refs}",
    "external_refs_put": "{revision}", "external_refs_import": "dry run: {diff_id, added, changed}; commit: {imported}", "packages_list": "{packages: [{package_id, name}]}",
    "package_create": "{package_id}", "package_clone": "{package_id}", "package_hierarchy_get": "{nodes}", "package_hierarchy_node_add": "{nodes}",
    "package_lint": "{issues: [{rule_id, pointer, message}]}", "package_fix_preview": "{items: [{rule_id, pointer, message}]}", "package_fix": "{applied}",
    "package_aid_create": "{created}", "package_collect_preflight": "{preflight_id, reachable}", "package_collect": "{samples}", "package_values": "{count}",
    "package_derivation_get": "{linked, source, plan: [{key}]}", "package_derivation_link": "{linked}", "package_derivation_apply": "{applied}",
    "connect_requests_list": "{requests: [{id, app, code, status, scopes}]}", "connect_request_approve": "{grant_id}", "connect_request_deny": "{status}",
    "connect_grants_list": "{grants: [{grant_id, app, scopes}]}", "connect_grant_revoke": "{revoked}", "egress_allowlist_add": "{host, allowed}",
    "integration_events_get": "{events, next_after}",
}

def spec_text(t):
    args = ", ".join(f"{k}: {v}" for k, v in t["args"].items()) or "none"
    ret = RETURNS.get(t["name"], "{ok}" if not t["modeled"] else "")
    return f"- {t['name']} ({t['method']} {t['path']}) — {t['desc']} Args: {args}. Returns: {ret}"

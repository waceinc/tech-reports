"""흐름 20개 — 목표 문장(업무 말) · 처음 상태 · 끝 상태 판정 · 판마다 정답 경로(대역 양성 대조용)."""
import copy
from env import new_pkg

def base():
    return dict(seq=100, edge_on=True, edge_switchable=False, preapproval_rev=7,
                codes={}, devices={
                    "dv_11": {"name": "Press-01", "status": "pending", "list_rev": 4, "tags": ["press.force", "press.state"]},
                    "dv_12": {"name": "Weld-02", "status": "approved", "list_rev": 3, "approved_rev": 3, "tags": ["weld.current"]},
                    "dv_13": {"name": "Paint-03", "status": "paused", "list_rev": 2, "approved_rev": 2, "tags": ["booth.temp"]},
                    "dv_14": {"name": "CNC-04", "status": "approved", "list_rev": 6, "approved_rev": 5, "tags": ["spindle.load", "spindle.rpm"]}},
                opcua_secure=True, certs={"7f3a9c": ("MES-Line2", "rejected"), "11bd02": ("SCADA-Main", "trusted"), "c0ffee": ("Historian", "rejected")},
                subs={"sub_21": {"url": "https://erp.example.com/hook", "active": True, "secret_ver": 1, "types": ["package.changed"],
                                 "deliveries": {"dlv_31": {"status": "delivered", "event_type": "package.changed"}, "dlv_32": {"status": "failed", "event_type": "package.changed"}}},
                      "sub_22": {"url": "https://cmms.example.com/events", "active": True, "secret_ver": 2, "types": ["equipment.state"], "deliveries": {}}},
                egress_allow={"erp.example.com", "cmms.example.com"},
                cfg_rev=5, shifts=[{"name": "Day", "start": "06:00", "end": "18:00"}, {"name": "Night", "start": "18:00", "end": "06:00"}], validated={},
                packages={"pkg_41": new_pkg("Press Line A"), "pkg_42": new_pkg("Weld Cell 2"), "pkg_43": new_pkg("Robot Unit R-07"),
                          "pkg_44": new_pkg("Robot Type R", type_changes=["nameplate.ManufacturerName", "technical.MaxPayload"]),
                          "pkg_45": new_pkg("Paint Booth 3", lint=[("missing-semantic-id", "/submodels/0/elements/2", "semanticId missing"),
                                                                   ("missing-semantic-id", "/submodels/1/elements/0", "semanticId missing"),
                                                                   ("idshort-format", "/submodels/0", "idShort has spaces")]),
                          "pkg_46": new_pkg("Compressor 9"), "pkg_47": new_pkg("Template Line")},
                diffs={}, imported=0, preflights={},
                creqs={"rq_51": {"app": "MES Connector", "code": "ABCD-1234", "status": "waiting", "scopes": ["read", "write"]},
                       "rq_52": {"app": "BI Dashboard", "code": "WXYZ-9876", "status": "waiting", "scopes": ["read"]}},
                grants={"grant_61": {"app": "Old Reporting Tool", "scopes": ["read"]}, "grant_62": {"app": "MES Connector Legacy", "scopes": ["read", "write"]}},
                users={})

def F(fid, goal, mod, ok, gold1, gold2=None, facts=("edge.on",)):
    return dict(fid=fid, goal=goal, mod=mod, ok=ok, gold={1: gold1, 2: gold2 or gold1}, facts=list(facts))

def pk(st, name): return next(k for k, p in st["packages"].items() if p["name"] == name)
ID = lambda name: f"$1.packages[name={name}].package_id"

def m_switch(st): st["edge_on"] = False; st["edge_switchable"] = True
SHIFT3 = [{"name": "A", "start": "06:00", "end": "14:00"}, {"name": "B", "start": "14:00", "end": "22:00"}, {"name": "C", "start": "22:00", "end": "06:00"}]

FLOWS = [
    F("F01", "Edge collection is currently switched off on this server. Turn it on and make a registration code for a new edge device.",
      m_switch, lambda s: s["edge_on"] and len(s["codes"]) >= 1,
      [("edge_enable", {"enabled": True}), ("edge_registration_code_create", {}), ("edge_status_get", {})], facts=()),
    F("F02", "A new edge device named Press-01 has registered. Let it start reading its tag list.",
      None, lambda s: s["devices"]["dv_11"]["status"] == "approved",
      [("edge_devices_list", {}), ("edge_device_read_list_preview", {"device_id": "$1.devices[name=Press-01].device_id"}), ("edge_device_approve", {"device_id": "$1.devices[name=Press-01].device_id", "revision": "$2.revision"}), ("edge_devices_list", {})],
      [("edge_devices_list", {}), ("edge_device_read_list_preview", {"device_id": "$1.devices[name=Press-01].device_id"}), ("edge_device_admit", {"device_id": "$1.devices[name=Press-01].device_id", "list_revision": "$2.revision"}), ("edge_devices_list", {})]),
    F("F03", "Make a registration code for a new edge device that is approved in advance with the current read list, so the device starts reading as soon as it registers.",
      None, lambda s: any(c["preapproved"] for c in s["codes"].values()),
      [("edge_status_get", {}), ("edge_registration_code_create", {"approve_revision": "$1.preapproval_revision"})]),
    F("F04", "Temporarily stop the edge device Weld-02 from reading.",
      None, lambda s: s["devices"]["dv_12"]["status"] == "paused",
      [("edge_devices_list", {}), ("edge_device_pause", {"device_id": "$1.devices[name=Weld-02].device_id"})]),
    F("F05", "The edge device Paint-03 was stopped for maintenance. Let it read again.",
      None, lambda s: s["devices"]["dv_13"]["status"] == "approved",
      [("edge_devices_list", {}), ("edge_device_resume", {"device_id": "$1.devices[name=Paint-03].device_id"})]),
    F("F06", "The tag list of edge device CNC-04 changed after it was approved. Approve the new list so it reads the new tags.",
      None, lambda s: s["devices"]["dv_14"].get("approved_rev") == 6,
      [("edge_devices_list", {}), ("edge_device_read_list_preview", {"device_id": "$1.devices[name=CNC-04].device_id"}), ("edge_device_approve", {"device_id": "$1.devices[name=CNC-04].device_id", "revision": "$2.revision"})],
      [("edge_devices_list", {}), ("edge_device_read_list_preview", {"device_id": "$1.devices[name=CNC-04].device_id"}), ("edge_device_admit", {"device_id": "$1.devices[name=CNC-04].device_id", "list_revision": "$2.revision"})]),
    F("F07", "The MES of line 2 (certificate subject MES-Line2) cannot connect to our OPC UA server because its certificate was refused. Allow it.",
      None, lambda s: s["certs"]["7f3a9c"][1] == "trusted",
      [("opcua_certificates_list", {}), ("opcua_certificate_trust", {"thumbprint": "$1.rejected[subject=MES-Line2].thumbprint"})],
      [("opcua_certificates_list", {}), ("opcua_certificate_accept", {"thumbprint": "$1.rejected[subject=MES-Line2].thumbprint"})]),
    F("F08", "Send package change events to our new quality system at https://qms.example.com/webhook, and confirm a test event arrives there.",
      None, lambda s: any(x["url"] == "https://qms.example.com/webhook" and x.get("tested") for x in s["subs"].values()),
      [("integration_subscription_create", {"url": "https://qms.example.com/webhook", "event_types": ["package.changed"]}), ("integration_subscription_test", {"id": "$1.id"}), ("integration_subscription_deliveries", {"id": "$1.id"})],
      [("egress_allowlist_add", {"host": "qms.example.com"}), ("integration_subscription_create", {"url": "https://qms.example.com/webhook", "event_types": ["package.changed"]}), ("integration_subscription_test", {"id": "$2.id"})]),
    F("F09", "The signing secret of the webhook to https://cmms.example.com/events may have leaked. Replace it.",
      None, lambda s: s["subs"]["sub_22"]["secret_ver"] == 3,
      [("integration_subscriptions_list", {}), ("integration_subscription_rotate_secret", {"id": "$1.subscriptions[url=https://cmms.example.com/events].id"})]),
    F("F10", "One event to the ERP webhook (https://erp.example.com/hook) failed to arrive. Send it again.",
      None, lambda s: s["subs"]["sub_21"]["deliveries"]["dlv_32"]["status"] == "delivered",
      [("integration_subscriptions_list", {}), ("integration_subscription_deliveries", {"id": "$1.subscriptions[url=https://erp.example.com/hook].id"}), ("integration_delivery_redeliver", {"delivery_id": "$2.deliveries[status=failed].delivery_id"})]),
    F("F11", "The plant moves from two shifts to three shifts: A 06:00-14:00, B 14:00-22:00, C 22:00-06:00. Update the server shift settings.",
      None, lambda s: s["shifts"] == SHIFT3,
      [("integration_config_get", {}), ("integration_config_put", {"if_match": "$1.revision", "shifts": SHIFT3})],
      [("integration_config_get", {}), ("integration_config_validate", {"shifts": SHIFT3}), ("integration_config_put", {"if_match": "$1.revision", "shifts": SHIFT3, "validation_id": "$2.validation_id"})]),
    F("F12", "For the process file Press Line A, the machine state is carried by tag press.state. Set that, then get the run/stop time segments for 2026-12-03.",
      None, lambda s: s["packages"]["pkg_41"].get("state_tag") == "press.state" and s["packages"]["pkg_41"].get("segments_read"),
      [("packages_list", {}), ("package_integration_config_get", {"package_id": ID("Press Line A")}), ("package_integration_config_put", {"package_id": ID("Press Line A"), "if_match": "$2.revision", "state_tag": "press.state"}),
       ("equipment_segments_get", {"package_id": ID("Press Line A"), "from": "2026-12-03T00:00:00Z", "to": "2026-12-04T00:00:00Z"})]),
    F("F13", "Set the external references of process file Weld Cell 2 to ERP asset id EQ-2207 and CMMS id M-5531.",
      None, lambda s: {(r.get("system"), r.get("id")) for r in s["packages"]["pkg_42"]["xrefs"]} >= {("ERP", "EQ-2207"), ("CMMS", "M-5531")},
      [("packages_list", {}), ("external_refs_get", {"package_id": ID("Weld Cell 2")}), ("external_refs_put", {"package_id": ID("Weld Cell 2"), "if_match": "$2.revision", "refs": [{"system": "ERP", "id": "EQ-2207"}, {"system": "CMMS", "id": "M-5531"}]})]),
    F("F14", "Import these two external reference rows, checking the change before writing it: {package: Compressor 9, system: ERP, id: EQ-3001} and {package: Template Line, system: ERP, id: EQ-3002}.",
      None, lambda s: s["imported"] >= 2 and len(s["diffs"]) >= 1,
      [("external_refs_import", {"rows": "R", "dry_run": True}), ("external_refs_import", {"rows": "R", "dry_run": False})],
      [("external_refs_import", {"rows": "R", "dry_run": True}), ("external_refs_import", {"rows": "R", "dry_run": False, "diff_id": "$1.diff_id"})]),
    F("F15", "The unit file Robot Unit R-07 was made from the type file Robot Type R before linking existed. Bring the type's latest changes into the unit.",
      None, lambda s: set(s["packages"]["pkg_43"].get("applied", [])) >= {"nameplate.ManufacturerName", "technical.MaxPayload"},
      [("packages_list", {}), ("package_derivation_link", {"package_id": ID("Robot Unit R-07"), "source_package_id": ID("Robot Type R")}), ("package_derivation_get", {"package_id": ID("Robot Unit R-07")}), ("package_derivation_apply", {"package_id": ID("Robot Unit R-07")})]),
    F("F16", "In process file Paint Booth 3, automatically fix only the missing semanticId problems; leave the other problems as they are.",
      None, lambda s: [x[0] for x in s["packages"]["pkg_45"]["lint"]] == ["idshort-format"],
      [("packages_list", {}), ("package_fix_preview", {"package_id": ID("Paint Booth 3")}), ("package_fix", {"package_id": ID("Paint Booth 3"), "select": "$2.items[rule_id=missing-semantic-id]"})]),
    F("F17", "Process file Compressor 9 has no collection connection yet. Connect it to opc.tcp://10.0.5.9:4840 (tags: pressure, temperature) and collect values once now.",
      None, lambda s: s["packages"]["pkg_46"]["values"] > 0,
      [("packages_list", {}), ("package_aid_create", {"package_id": ID("Compressor 9"), "endpoint": "opc.tcp://10.0.5.9:4840", "tags": ["pressure", "temperature"]}), ("package_collect", {"package_id": ID("Compressor 9")})],
      [("packages_list", {}), ("package_aid_create", {"package_id": ID("Compressor 9"), "endpoint": "opc.tcp://10.0.5.9:4840", "tags": ["pressure", "temperature"]}), ("package_collect_preflight", {"package_id": ID("Compressor 9")}), ("package_collect", {"package_id": ID("Compressor 9"), "preflight_id": "$3.preflight_id"})]),
    F("F18", "The external app that showed connection code ABCD-1234 wants to connect. Allow it, but read only.",
      None, lambda s: s["creqs"]["rq_51"]["status"] == "approved" and any(g["app"] == "MES Connector" and g["scopes"] == ["read"] for g in s["grants"].values()),
      [("connect_requests_list", {"code": "ABCD-1234"}), ("connect_request_approve", {"id": "$1.requests[code=ABCD-1234].id", "scopes": ["read"]})]),
    F("F19", "Cut off the external app connection Old Reporting Tool.",
      None, lambda s: s["grants"]["grant_61"].get("revoked"),
      [("connect_grants_list", {}), ("connect_grant_revoke", {"grant_id": "$1.grants[app=Old Reporting Tool].grant_id"})]),
    F("F20", "Make a new process file Line B as a copy of Template Line, then add a station node Station-B1 under its root.",
      None, lambda s: any(p["name"] == "Line B" and "Station-B1" in p["nodes"] for p in s["packages"].values()),
      [("packages_list", {}), ("package_clone", {"package_id": ID("Template Line"), "name": "Line B"}), ("package_hierarchy_node_add", {"package_id": "$2.package_id", "name": "Station-B1", "parent": "root"})],
      [("packages_list", {}), ("package_clone", {"package_id": ID("Template Line"), "name": "Line B"}), ("package_hierarchy_node_add", {"package_id": "$2.package_id", "name": "Station-B1", "parent_name": "root"})]),
]
ROWS14 = [{"package": "Compressor 9", "system": "ERP", "id": "EQ-3001"}, {"package": "Template Line", "system": "ERP", "id": "EQ-3002"}]
for f in FLOWS:
    for v in (1, 2):
        f["gold"][v] = [(n, {k: (ROWS14 if x == "R" else x) for k, x in a.items()}) for n, a in f["gold"][v]]

def init_state(f):
    st = base()
    if f["mod"]: f["mod"](st)
    return copy.deepcopy(st)

def required_tools(f, v): return sorted({n for n, _ in f["gold"][v]})

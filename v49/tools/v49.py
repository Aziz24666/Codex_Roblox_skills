#!/usr/bin/env python3
"""Offline V49 release-plan validator and cross-version compatibility auditor."""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

VERSION = "49.0.0"
REQUIRED_EVIDENCE = ("build","automated_tests","studio_smoke","multiplayer","place_compatibility","data_compatibility","security_review","rollback_rehearsal","operations_handoff")
DESIGN_FIELDS = ("release","project","places","compatibility","rollout","rollback")
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
SECRET_KEYS = {"api_key","apikey","access_token","token","secret","password","credential","credentials"}

def version_tuple(value: Any, label: str, errors: list[str]):
    if not isinstance(value,str) or not SEMVER.fullmatch(value):
        errors.append(f"{label} must be a stable semantic version (major.minor.patch).")
        return None
    return tuple(map(int,value.split(".")))

def obj(value,label,errors):
    if not isinstance(value,dict):
        errors.append(f"{label} must be an object."); return {}
    return value

def arr(value,label,errors):
    if not isinstance(value,list):
        errors.append(f"{label} must be an array."); return []
    return value

def boolean(value,label,errors):
    if not isinstance(value,bool): errors.append(f"{label} must be a boolean.")

def positive(value,label,errors):
    if isinstance(value,bool) or not isinstance(value,int) or value<=0: errors.append(f"{label} must be a positive integer.")

def safe_relative(value,label,errors):
    if not isinstance(value,str) or not value.strip():
        errors.append(f"{label} must be a non-empty relative path."); return
    p=value.replace("\\","/")
    if PurePosixPath(p).is_absolute() or PureWindowsPath(value).is_absolute() or PureWindowsPath(value).drive or any(x in {"",".",".."} for x in p.split("/")) or "\x00" in value:
        errors.append(f"{label} must be a normalized relative path without traversal.")

def safe_path(root:Path,relative:str)->Path:
    if not isinstance(relative,str) or not relative.strip(): raise ValueError("A non-empty relative path is required.")
    p=relative.replace("\\","/")
    if PurePosixPath(p).is_absolute() or PureWindowsPath(relative).is_absolute() or PureWindowsPath(relative).drive or any(x in {"",".",".."} for x in p.split("/")) or "\x00" in relative:
        raise ValueError(f"Unsafe relative path: {relative!r}")
    base=root.expanduser().resolve()
    target=(base/Path(*PurePosixPath(p).parts)).resolve()
    if not target.is_relative_to(base): raise ValueError(f"Path escapes selected root: {relative!r}")
    return target

def reject_secrets(value,path,errors):
    if isinstance(value,dict):
        for key,child in value.items():
            normalized=re.sub(r"[^a-z0-9]","",str(key).lower())
            if normalized in {re.sub(r"[^a-z0-9]","",x) for x in SECRET_KEYS}:
                errors.append(f"{path}.{key} must not contain credentials; use protected environment secrets.")
            reject_secrets(child,f"{path}.{key}",errors)
    elif isinstance(value,list):
        for i,child in enumerate(value): reject_secrets(child,f"{path}[{i}]",errors)

def validate_plan(plan:Any)->list[str]:
    e=[]
    if not isinstance(plan,dict): return ["Release plan root must be an object."]
    allowed={"schema_version","release","project","places","compatibility","rollout","rollback","evidence","approvals"}
    extra=sorted(set(plan)-allowed)
    if extra: e.append("Unsupported top-level fields: "+", ".join(extra)+".")
    if plan.get("schema_version")!=1 or isinstance(plan.get("schema_version"),bool): e.append("schema_version must be integer 1.")
    reject_secrets(plan,"plan",e)
    r=obj(plan.get("release"),"release",e)
    prev=version_tuple(r.get("previous_version"),"release.previous_version",e)
    cand=version_tuple(r.get("candidate_version"),"release.candidate_version",e)
    if prev is not None and cand is not None and cand<=prev: e.append("release.candidate_version must be newer than release.previous_version.")
    if not isinstance(r.get("change_summary"),str) or len(r.get("change_summary","").strip())<12: e.append("release.change_summary must contain at least 12 characters.")
    project=obj(plan.get("project"),"project",e); positive(project.get("universe_id"),"project.universe_id",e)
    default=project.get("default_place_key")
    if not isinstance(default,str) or not default.strip(): e.append("project.default_place_key must be non-empty.")
    places=arr(plan.get("places"),"places",e)
    keys=set(); ids=set(); roles={}; deps={}
    for i,raw in enumerate(places):
        label=f"places[{i}]"; p=obj(raw,label,e); key=p.get("key")
        if not isinstance(key,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,47}",key):
            e.append(f"{label}.key must be 2-48 lowercase letters/digits/underscore/hyphen, starting with a letter."); key=f"<invalid-{i}>"
        if key in keys: e.append(f"Duplicate place key: {key}.")
        keys.add(key)
        pid=p.get("place_id"); positive(pid,f"{label}.place_id",e)
        if isinstance(pid,int) and not isinstance(pid,bool):
            if pid in ids: e.append(f"Duplicate place_id: {pid}.")
            ids.add(pid)
        role=p.get("role")
        if role not in {"start","destination","hub","staging"}: e.append(f"{label}.role must be start, destination, hub, or staging.")
        else: roles[key]=role
        safe_relative(p.get("artifact_path"),f"{label}.artifact_path",e)
        if not isinstance(p.get("artifact_sha256"),str) or not SHA256.fullmatch(p.get("artifact_sha256","")): e.append(f"{label}.artifact_sha256 must be lowercase SHA-256 hex.")
        if p.get("publish_method") not in {"assets_api","studio_manual"}: e.append(f"{label}.publish_method must be assets_api or studio_manual.")
        for field in ("previous_place_version","target_place_version"): positive(p.get(field),f"{label}.{field}",e)
        before,after=p.get("previous_place_version"),p.get("target_place_version")
        if isinstance(before,int) and not isinstance(before,bool) and isinstance(after,int) and not isinstance(after,bool) and after<=before: e.append(f"{label}.target_place_version must exceed previous_place_version.")
        boolean(p.get("required"),f"{label}.required",e)
        rawdeps=arr(p.get("depends_on"),f"{label}.depends_on",e)
        if any(not isinstance(x,str) for x in rawdeps): e.append(f"{label}.depends_on entries must be strings.")
        filtered=[x for x in rawdeps if isinstance(x,str)]
        if len(filtered)!=len(set(filtered)): e.append(f"{label}.depends_on must not contain duplicates.")
        if key in filtered: e.append(f"{label} cannot depend on itself.")
        deps[key]=filtered
    if not places: e.append("places must contain at least one place.")
    if default not in keys: e.append("project.default_place_key must refer to a declared place.")
    starts=[k for k,v in roles.items() if v=="start"]
    if len(starts)!=1: e.append("Exactly one place must use role=start.")
    elif default!=starts[0]: e.append("project.default_place_key must reference the role=start place.")
    for k,ds in deps.items():
        for d in ds:
            if d not in keys: e.append(f"Place {k!r} depends on unknown place {d!r}.")
    visiting=set(); visited=set()
    def visit(k):
        if k in visiting: e.append(f"Place dependency cycle detected at {k!r}."); return
        if k in visited: return
        visiting.add(k)
        for d in deps.get(k,[]):
            if d in deps: visit(d)
        visiting.remove(k); visited.add(k)
    for k in deps: visit(k)
    c=obj(plan.get("compatibility"),"compatibility",e)
    minv=version_tuple(c.get("minimum_server_version"),"compatibility.minimum_server_version",e)
    if minv is not None and prev is not None and minv>prev: e.append("minimum_server_version cannot exceed release.previous_version.")
    contracts=arr(c.get("data_contracts"),"compatibility.data_contracts",e)
    if not contracts: e.append("compatibility.data_contracts must contain at least one contract.")
    names=set()
    for i,raw in enumerate(contracts):
        label=f"compatibility.data_contracts[{i}]"; item=obj(raw,label,e); name=item.get("name")
        if not isinstance(name,str) or not name.strip(): e.append(f"{label}.name must be non-empty.")
        elif name in names: e.append(f"Duplicate data contract name: {name}.")
        names.add(name if isinstance(name,str) else "")
        for f in ("current_version","candidate_version","write_version"): positive(item.get(f),f"{label}.{f}",e)
        readable=arr(item.get("readable_versions"),f"{label}.readable_versions",e)
        for x in readable: positive(x,f"{label}.readable_versions entry",e)
        old,new,write=item.get("current_version"),item.get("candidate_version"),item.get("write_version")
        if isinstance(old,int) and not isinstance(old,bool) and isinstance(new,int) and not isinstance(new,bool):
            if new<=old: e.append(f"{label}.candidate_version must exceed current_version.")
            if old not in readable or new not in readable: e.append(f"{label}.readable_versions must include current_version and candidate_version.")
        if isinstance(old,int) and not isinstance(old,bool) and isinstance(write,int) and not isinstance(write,bool) and write>old:
            e.append(f"{label}.write_version must not advance beyond current_version during rollback-compatible expansion.")
        if item.get("strategy") not in {"expand_contract","backward_compatible","forward_only"}: e.append(f"{label}.strategy is invalid.")
        boolean(item.get("rollback_safe"),f"{label}.rollback_safe",e)
        if item.get("strategy")=="forward_only" and item.get("rollback_safe") is True: e.append(f"{label} cannot claim rollback_safe for forward_only migration.")
    checks=obj(c.get("checks"),"compatibility.checks",e)
    for f in ("old_servers_compatible","data_migration_reviewed","config_compatibility_reviewed","cross_place_contracts_reviewed"):
        boolean(checks.get(f),f"compatibility.checks.{f}",e)
        if checks.get(f) is not True: e.append(f"compatibility.checks.{f} must be true.")
    roll=obj(plan.get("rollout"),"rollout",e)
    if roll.get("strategy") not in {"staged","all_at_once"}: e.append("rollout.strategy must be staged or all_at_once.")
    stages=arr(roll.get("stages"),"rollout.stages",e)
    if not stages: e.append("rollout.stages must not be empty.")
    last=0.0
    for i,raw in enumerate(stages):
        label=f"rollout.stages[{i}]"; s=obj(raw,label,e)
        if not isinstance(s.get("name"),str) or not s.get("name","").strip(): e.append(f"{label}.name must be non-empty.")
        pct=s.get("traffic_percent")
        if isinstance(pct,bool) or not isinstance(pct,(int,float)) or not 0<pct<=100: e.append(f"{label}.traffic_percent must be greater than 0 and at most 100.")
        elif pct<=last: e.append("rollout.stages traffic_percent values must increase strictly.")
        else: last=float(pct)
        for f in ("min_sessions","min_duration_minutes"): positive(s.get(f),f"{label}.{f}",e)
        for f in ("max_error_rate","min_success_rate"):
            v=s.get(f)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<v<=1: e.append(f"{label}.{f} must be greater than 0 and at most 1.")
        a,b=s.get("max_error_rate"),s.get("min_success_rate")
        if isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)) and not isinstance(b,bool) and a+b<1: e.append(f"{label} has contradictory thresholds.")
        boolean(s.get("manual_approval_required"),f"{label}.manual_approval_required",e)
        if s.get("manual_approval_required") is not True: e.append(f"{label}.manual_approval_required must be true.")
    if stages and isinstance(stages[-1],dict) and stages[-1].get("traffic_percent")!=100: e.append("Final rollout stage must declare traffic_percent=100.")
    stops=arr(roll.get("stop_conditions"),"rollout.stop_conditions",e)
    if not stops or any(not isinstance(x,str) or not x.strip() for x in stops): e.append("rollout.stop_conditions must contain non-empty strings.")
    if len(stops)!=len(set(x for x in stops if isinstance(x,str))): e.append("rollout.stop_conditions must not contain duplicates.")
    rb=obj(plan.get("rollback"),"rollback",e)
    rbv=version_tuple(rb.get("target_version"),"rollback.target_version",e)
    if rbv is not None and prev is not None and rbv!=prev: e.append("rollback.target_version must equal release.previous_version.")
    safe_relative(rb.get("artifact_path"),"rollback.artifact_path",e); safe_relative(rb.get("runbook"),"rollback.runbook",e)
    if rb.get("data_strategy") not in {"forward_fix_only","restore_snapshot","not_applicable"}: e.append("rollback.data_strategy is invalid.")
    for f in ("disable_feature_flags","restart_servers","human_approval_required"): boolean(rb.get(f),f"rollback.{f}",e)
    if rb.get("human_approval_required") is not True: e.append("rollback.human_approval_required must be true.")
    if rb.get("rehearsal_status") not in {"pending","passed","failed"}: e.append("rollback.rehearsal_status is invalid.")
    evidence=arr(plan.get("evidence"),"evidence",e); kinds=set()
    for i,raw in enumerate(evidence):
        label=f"evidence[{i}]"; item=obj(raw,label,e); kind=item.get("kind")
        if kind not in REQUIRED_EVIDENCE: e.append(f"{label}.kind is not a required evidence category.")
        elif kind in kinds: e.append(f"Duplicate evidence kind: {kind}.")
        kinds.add(kind if isinstance(kind,str) else "")
        if item.get("status") not in {"pending","passed","failed"}: e.append(f"{label}.status is invalid.")
        if item.get("artifact") not in (None,""): safe_relative(item.get("artifact"),f"{label}.artifact",e)
        if "note" in item and not isinstance(item.get("note"),str): e.append(f"{label}.note must be a string.")
    missing=sorted(set(REQUIRED_EVIDENCE)-kinds)
    if missing: e.append("Missing required evidence kinds: "+", ".join(missing)+".")
    approvals=obj(plan.get("approvals"),"approvals",e)
    for f in ("release_owner_approved","operations_owner_approved"): boolean(approvals.get(f),f"approvals.{f}",e)
    if not isinstance(approvals.get("approval_notes"),str): e.append("approvals.approval_notes must be a string.")
    return sorted(set(e))

def duplicate_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError(f"Duplicate JSON key: {k}")
        result[k]=v
    return result

def load_json(root:Path,relative:str):
    path=safe_path(root,relative)
    if not path.is_file(): raise ValueError(f"JSON file does not exist: {relative}")
    if path.stat().st_size>2_000_000: raise ValueError(f"JSON file exceeds 2 MB: {relative}")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=duplicate_pairs)

def fingerprint(plan):
    payload={k:plan[k] for k in DESIGN_FIELDS if k in plan}
    canonical=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256(canonical.encode()).hexdigest()

def leaves(value,prefix=""):
    if isinstance(value,dict):
        out={}
        for k in sorted(value): out.update(leaves(value[k],f"{prefix}.{k}" if prefix else str(k)))
        return out
    if isinstance(value,list):
        out={}
        for i,v in enumerate(value): out.update(leaves(v,f"{prefix}[{i}]"))
        return out
    return {prefix:value}

def compare_plans(baseline,candidate):
    be,ce=validate_plan(baseline),validate_plan(candidate)
    if be or ce: return {"status":"blocked","baseline_errors":be,"candidate_errors":ce,"changed_fields":[],"breaking_compatibility_review_required":True}
    before=leaves({k:baseline.get(k) for k in DESIGN_FIELDS}); after=leaves({k:candidate.get(k) for k in DESIGN_FIELDS})
    changed=sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))
    sensitive=any(k.startswith(("places","compatibility","rollback","rollout")) for k in changed)
    return {"status":"compared","same_design":not changed,"baseline_fingerprint":fingerprint(baseline),"candidate_fingerprint":fingerprint(candidate),"changed_fields":changed,"breaking_compatibility_review_required":sensitive,"note":"Structural comparison only; runtime compatibility is not verified."}

def build_report(plan):
    errors=validate_plan(plan); evid=plan.get("evidence",[]) if isinstance(plan,dict) else []
    states={x.get("kind"):x.get("status") for x in evid if isinstance(x,dict)}
    pending=sorted(x for x in REQUIRED_EVIDENCE if states.get(x) in (None,"pending"))
    failed=sorted(x for x in REQUIRED_EVIDENCE if states.get(x)=="failed")
    rb=plan.get("rollback",{}) if isinstance(plan,dict) else {}; ap=plan.get("approvals",{}) if isinstance(plan,dict) else {}
    if errors or failed or (isinstance(rb,dict) and rb.get("rehearsal_status")=="failed"): status="blocked"
    elif pending or not isinstance(rb,dict) or rb.get("rehearsal_status")!="passed": status="awaiting_evidence"
    elif not isinstance(ap,dict) or not (ap.get("release_owner_approved") is True and ap.get("operations_owner_approved") is True): status="awaiting_human_approval"
    else: status="ready_for_release_gate_review"
    return {
        "schema_version":1,"tool_version":VERSION,"status":status,"plan_valid":not errors,"validation_errors":errors,
        "evidence":{"required_kinds":list(REQUIRED_EVIDENCE),"pending_or_missing":pending,"failed":failed,"declared_statuses_only":True},
        "rollback_rehearsal_declared_status":rb.get("rehearsal_status") if isinstance(rb,dict) else None,
        "approvals_declared":{"release_owner":ap.get("release_owner_approved") is True if isinstance(ap,dict) else False,"operations_owner":ap.get("operations_owner_approved") is True if isinstance(ap,dict) else False},
        "external_verification":{"place_uploads_verified":False,"publish_operations_completed":False,"place_versions_verified":False,"studio_tests_executed":False,"production_traffic_verified":False,"rollback_executed":False,"human_approvals_authenticated":False},
        "limitations":["This offline report validates supplied declarations only; it does not call Roblox Open Cloud or Studio.","traffic_percent is a rollout target, not proof Roblox is routing that percentage of players.","Each place publish requires independent operation completion and revision confirmation.","A rollback plan is not executed by this tool."]
    }

def write_json(root,relative,value):
    target=safe_path(root,relative); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n",encoding="utf-8")

def command_doctor(a):
    root=a.root.resolve()
    required=("v49/VERSION","v49/schemas/release-plan.schema.json","v49/examples/release-plan.example.json","v49/tools/v49.py","v49/tools/patch_cumulative_package.py","v49/tools/audit_cumulative_package.py","v49/tests/test_v49.py")
    missing=[p for p in required if not (root/p).is_file()]
    if missing: print("FAIL: missing V49 files: "+", ".join(missing)); return 1
    version=(root/"v49/VERSION").read_text(encoding="utf-8").strip()
    if version!=VERSION: print(f"FAIL: expected {VERSION}, found {version!r}"); return 1
    print(f"PASS: V49 {VERSION} source layout."); return 0

def command_validate(a):
    errors=validate_plan(load_json(a.root,a.plan))
    if errors:
        for x in errors: print("FAIL: "+x)
        return 1
    print("PASS: release plan declarations are valid."); return 0

def command_audit(a):
    report=build_report(load_json(a.root,a.plan)); write_json(a.root,a.output,report)
    print(f"{report['status']}: report written to {a.output}")
    return 1 if report["validation_errors"] else 0

def command_fingerprint(a):
    plan=load_json(a.root,a.plan); errors=validate_plan(plan)
    if errors:
        for x in errors: print("FAIL: "+x)
        return 1
    print(fingerprint(plan)); return 0

def command_compare(a):
    report=compare_plans(load_json(a.root,a.baseline),load_json(a.root,a.candidate)); write_json(a.root,a.output,report)
    print(f"{report['status']}: {len(report['changed_fields'])} changed design fields.")
    return 0 if report["status"]=="compared" else 1

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="command",required=True)
    for name,helptext,func in (("doctor","check V49 source layout",command_doctor),("validate","validate release plan",command_validate),("audit","write release gate report",command_audit),("fingerprint","print design SHA-256",command_fingerprint),("compare","compare release plans",command_compare)):
        q=sub.add_parser(name,help=helptext); q.add_argument("--root",required=True,type=Path)
        if name in {"validate","audit","fingerprint"}: q.add_argument("--plan",required=True)
        if name=="audit": q.add_argument("--output",required=True)
        if name=="compare":
            q.add_argument("--baseline",required=True); q.add_argument("--candidate",required=True); q.add_argument("--output",required=True)
        q.set_defaults(func=func)
    a=p.parse_args()
    try: return a.func(a)
    except (OSError,ValueError,TypeError,json.JSONDecodeError) as exc: print("ERROR: "+str(exc)); return 2

if __name__=="__main__": raise SystemExit(main())

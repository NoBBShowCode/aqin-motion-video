"""Owner-controlled scope and draft operations shared by the CLI and stdio server."""
from copy import deepcopy
import math
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import uuid4

from .coordination import transaction
from .media import components, nodes, prepare
from .packages import MotionLibrary, run_audit
from .storage import Project, Workspace, canonical, save, sha, verified


class Refusal(ValueError):
    def __init__(self, code, **details):
        super().__init__(code)
        self.code, self.details = code, details


def require(ok, code, **details):
    if not ok:
        raise Refusal(code, **details)


def by_id(items, field):
    result = {item[field]:item for item in items}
    require(len(result)==len(items), "duplicate-id")
    return result


def scenes(obj):
    return by_id(obj["scenes"],"sceneId")


def fingerprint(obj):
    return sha(canonical(obj))


def grant(project, selection, assets=(), *, padding=1.5):
    """Trusted host only. There is deliberately no grant or accept tool in MCP."""
    with transaction(project):
        state=project.snapshot()
        require(selection and set(selection)<=scenes(state).keys(), "invalid-selection")
        require(set(assets)<=state.get("assets",{}).keys(), "invalid-assets")
        require(0<=padding<=10, "invalid-padding")
        record=dict(projectId=state["projectId"], sceneIds=list(selection), assetIds=list(assets),
                    paddingSeconds=padding, grantId=uuid4().hex)
        save(project.path/".aqin/grant.json",record,replace=True)
        return record


def diff(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(a.keys()|b.keys()):
            yield from diff(a.get(k),b.get(k),path+"/"+k)
    elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        for i,(x,y) in enumerate(zip(a,b)):
            yield from diff(x,y,path+"/"+str(i))
    elif a!=b:
        yield dict(path=path,human=a,draft=b)


def validate_value(prop, value, duration):
    if prop in ("text","assetId"):
        require(isinstance(value,str) and 0<len(value)<=4096,"invalid-value")
    elif prop in ("fill","color"):
        require(isinstance(value,str) and re.fullmatch(r"#[\da-fA-F]{6}",value),"invalid-color")
    elif prop.startswith("props."):
        require(len(canonical(value))<=16384,"invalid-component-prop")
    elif prop.startswith("tracks."):
        require(prop.split(".")[1] in ("x","y","opacity","scale","width","height")
                and isinstance(value,list) and 1<=len(value)<=1024,"invalid-track")
        last=-1
        for k in value:
            require(isinstance(k,dict) and set(k)=={"frame","value"} and type(k["frame"]) is int
                    and last<k["frame"]<duration,"invalid-keyframe",duration=duration)
            validate_value(prop.split(".")[1],k["value"],duration)
            last=k["frame"]
    elif prop in ("inFrame","outFrame"):
        require(type(value) is int and 0<=value<=duration,"invalid-frame")
    else:
        require(prop in ("x","y","fontSize","width","height","opacity","scale")
                and type(value) in (int,float) and math.isfinite(value) and abs(value)<=100000,"invalid-value")
        if prop=="opacity":
            require(0<=value<=1,"invalid-opacity")
        if prop in ("width","height","fontSize","scale"):
            require(value>0,"invalid-size")


def check_locks(state, sid, nid, prop):
    for lock in state.get("locks",[]):
        if lock.get("nodeId")=="brand" and prop in ("color","props.accent") and (
                nid=="signal" or (isinstance(nid,str) and nid.startswith("lane-"))):
            raise Refusal("locked",lockId=lock.get("lockId"),nodeId=nid,prop=prop)
        if lock.get("sceneId") not in (None,sid) or lock.get("nodeId") not in (None,nid):
            continue
        fields=lock.get("props") or ["*"]
        for key in fields:
            if (key=="*" or key==prop or key.startswith(prop+".") or prop.startswith(key+".")
                    or prop.removeprefix("tracks.")==key or prop.removeprefix("props.")==key):
                raise Refusal("locked",lockId=lock.get("lockId"),nodeId=nid,prop=prop)


def check_transform(state,sid,nid,prop):
    check_locks(state,sid,nid,prop)
    axis=prop.removeprefix("tracks.")
    if axis not in ("x","y","scale","width","height","opacity","inFrame","outFrame"):
        return
    scene=scenes(state).get(sid,{})
    node=next((n for n in nodes(scene.get("nodes",[])) if n["nodeId"]==nid),{})
    for child in nodes(node.get("children",[])):
        for affected in (("x","y","scale") if axis=="scale" else (axis,)):
            check_locks(state,sid,child["nodeId"],affected)


def component_schemas(project,state,selection):
    subset={"scenes":[s for s in state["scenes"] if s["sceneId"] in selection]}
    modules=components(subset,root=project.path)
    names=list(modules)
    if any(n.get("component")=="signal.mjs" for s in subset["scenes"] for n in nodes(s["nodes"])):
        names.append("signal.mjs")
    if not names:
        return {}
    stub=dict(canvas=dict(width=64,height=64,fps=60,durationFrames=2),
              scenes=[dict(sceneId="schema",startFrame=0,endFrame=2,nodes=[])])
    raw=run_audit([dict(project=stub,inspectModules=names)],modules)[0]
    return {name:{key:{k:v for k,v in spec.items() if k in
                 ("type","min","max","maxChars","minItems","maxItems","items","default","enum","label")}
                 for key,spec in schema.items()} for name,schema in raw.items()}


def module_key(node):
    return "signal.mjs" if node["component"]=="signal.mjs" else node["componentSha256"]+".mjs"


def apply_ops(project,base,scope,targets,ops):
    require(isinstance(targets,list) and targets and set(targets)<=set(scope["sceneIds"]),"out-of-scope")
    require(isinstance(ops,list) and 1<=len(ops)<=256,"invalid-operations")
    result=deepcopy(base)
    index=scenes(result)
    touched=set()
    for op in ops:
        require(isinstance(op,dict) and op.get("op") in ("set","replace") and
                not set(op)-{"op","nodeId","sceneId","prop","value"},"invalid-operation")
        sid,nid,prop=op["sceneId"],op.get("nodeId"),op["prop"]
        require(sid in targets and sid in index,"out-of-scope")
        require(isinstance(prop,str) and re.fullmatch(r"[\w-]+(?:\.[\w-]+)?",prop),"invalid-field")
        if prop in ("voice","audioPlan","editMap","narration-source","repairMode"):
            raise Refusal("original-audio-protected")
        check_transform(base,sid,nid,prop)
        scene=index[sid]
        value=deepcopy(op["value"])
        touched.add(sid)
        if prop in ("ownershipRefs","supportingRefs"):
            require(nid is None,"invalid-field")
            refs={r for s in base["scenes"] if s["sceneId"] in targets for r in s["ownershipRefs"]}
            groups=[value] if prop=="ownershipRefs" else value.values()
            require(all(isinstance(g,list) and set(g)<=refs for g in groups),"invalid-evidence")
            scene[prop]=value
            continue
        node=by_id(list(nodes(scene["nodes"])),"nodeId").get(nid)
        require(node is not None,"unknown-node")
        if prop=="assetId":
            require(value in scope["assetIds"] and node["type"]=="media-frame","asset-not-authorized")
        if prop=="text":
            require(node["type"] in ("text","subtitle-layer","card"),"invalid-field")
        validate_value(prop,value,scene["endFrame"]-scene["startFrame"])
        if "." in prop:
            field,key=prop.split(".")
            if field=="props":
                require(node["type"]=="component" and key in node.get("props",{}),"undeclared-prop")
            node.setdefault(field,{})[key]=value
        else:
            node[prop]=value
        require(node.get("inFrame",0)<node.get("outFrame",scene["endFrame"]-scene["startFrame"]),"invalid-span")
    require(touched==set(targets),"target-mismatch")
    try:
        return project._validate(result)
    except ValueError as exc:
        raise Refusal("invalid-evidence",reason=str(exc)) from exc


class Engine:
    def __init__(self, path):
        self.project=Project(path)
        self.grantfile=self.project.path/".aqin/grant.json"
        self.library=MotionLibrary(Workspace(self.project.path.parents[1]))

    def scope(self):
        require(self.grantfile.is_file(),"no-grant")
        scope=verified(self.grantfile)
        require(scope["projectId"]==self.project.info["projectId"],"out-of-scope")
        return scope

    def context(self):
        scope=self.scope()
        obj=self.project.snapshot()
        selected,refs=[],set()
        schemas=component_schemas(self.project,obj,scope["sceneIds"])
        def visible(n):
            fields={"nodeId","type","semanticRole","x","y","width","height","fontSize","inFrame","outFrame",
                    "text","fill","color","tracks","opacity","scale","isSchematic","trimStartFrame","startCueId"}
            if n.get("assetId") in scope["assetIds"]:
                fields.add("assetId")
            node={k:v for k,v in n.items() if k in fields}
            if n["type"]=="component":
                node.update(component=n["component"],props=n.get("props",{}),
                            editablePropsSchema=schemas[module_key(n)])
            return node
        for scene in obj["scenes"]:
            authorized=scene["sceneId"] in scope["sceneIds"]
            item={k:scene[k] for k in ("sceneId","startFrame","endFrame")}
            if authorized:
                refs.update(scene["ownershipRefs"])
                anchors=[{k:v for k,v in a.items() if k not in ("path","assetId","sourceSha256")
                          or (k=="assetId" and v in scope["assetIds"])} for a in scene.get("anchors",[])]
                item.update(ownershipRefs=scene["ownershipRefs"],supportingRefs=scene.get("supportingRefs",{}),
                            anchors=anchors,nodes=[visible(n) for n in nodes(scene["nodes"])])
            selected.append(dict(item,readOnly=not authorized))
        return dict(projectId=obj["projectId"],headRevisionId=obj["revisionId"],fingerprint=fingerprint(obj),
                    sceneIds=scope["sceneIds"],scenes=selected,assets=scope["assetIds"],
                    artDirection=obj.get("artDirection",{}),
                    locks=[l for l in obj.get("locks",[]) if l.get("sceneId") in [None,*scope["sceneIds"]]],
                    transcript=[dict(id=u["id"],text=u["text"]) for u in obj["contentEvidence"]["units"] if u["id"] in refs])

    def search(self,**query):
        self.scope()
        from .search import search
        return search(self.library,**query)

    def patch(self,baseRevisionId,targetSceneIds,operations,rationale="",fingerprint=None):
        p=self.project
        with transaction(p):
            scope=self.scope()
            require(isinstance(targetSceneIds,list) and set(targetSceneIds)<=set(scope["sceneIds"])
                    and all(op["sceneId"] in targetSceneIds for op in operations),"out-of-scope")
            head=p.snapshot()
            base=p.snapshot(baseRevisionId)
            actual=p.info["revisions"][baseRevisionId]
            require(fingerprint is None or actual==fingerprint,"fingerprint-mismatch")
            for op in operations:
                check_transform(head,op["sceneId"],op.get("nodeId"),op["prop"])
            state=apply_ops(p,base,scope,targetSceneIds,operations)
            name="draft-"+uuid4().hex
            p._draft(state,base=baseRevisionId,name=name)
            meta=dict(grantId=scope["grantId"],targets=targetSceneIds,operations=operations,
                      base=baseRevisionId,baseHash=actual,stateHash=sha(canonical(state)),rationale=rationale)
            save(p.path/".aqin"/(name+".json"),meta)
        return dict(draftId=name,baseRevisionId=baseRevisionId,stale=baseRevisionId!=head["revisionId"])

    def candidate(self,draftId):
        p=self.project
        scope=self.scope()
        require(re.fullmatch(r"draft-[a-f0-9]{32}",draftId) and draftId in p.info["activeDrafts"],"unknown-draft")
        meta=verified(p.path/".aqin"/(draftId+".json"))
        require(meta["grantId"]==scope["grantId"],"grant-expired")
        draft=p.load_draft(draftId)
        base=p.snapshot(meta["base"])
        head=p.snapshot()
        require(meta["base"]==draft["baseRevision"] and fingerprint(base)==meta["baseHash"]
                and fingerprint(draft["state"])==meta["stateHash"],"untrusted-external-mutation")
        proposed=apply_ops(p,base,scope,meta["targets"],meta["operations"])
        require(fingerprint(proposed)==meta["stateHash"],"untrusted-external-mutation")
        if base["revisionId"]!=head["revisionId"]:
            old,current,new=scenes(base),scenes(head),scenes(proposed)
            conflicts=[]
            for sid in meta["targets"]:
                if old[sid]!=current.get(sid):
                    conflicts.append(dict(sceneId=sid,changes=list(diff(current.get(sid),new[sid]))))
            if conflicts:
                raise Refusal("scene-conflict",preferred="human",headRevisionId=head["revisionId"],diff=conflicts)
            require(all(base.get(k)==head.get(k) for k in ("canvas","editMap","contentEvidence","assets"))
                    and [(s["sceneId"],s["startFrame"],s["endFrame"]) for s in old.values()]==
                        [(s["sceneId"],s["startFrame"],s["endFrame"]) for s in current.values()],
                    "timeline-conflict")
        return head,apply_ops(p,head,scope,meta["targets"],meta["operations"]),meta

    def review(self,state):
        with tempfile.TemporaryDirectory() as tmp:
            render,files,_=prepare(self.project,state,Path(tmp),delivery=True)
            try:
                report=run_audit([dict(project=render)],files)[0]
            except subprocess.CalledProcessError as exc:
                reason="insufficient-action-duration" if "insufficient-action-duration" in exc.stderr else "render-failed"
                raise Refusal(reason) from exc
            if state.get("audioPlan") is not None:
                from .audio import mix
                try:
                    report["audio"]=mix(self.project,state,report["soundEvents"],Path(tmp))["metrics"]
                except (KeyError,ValueError,subprocess.SubprocessError) as error:
                    report["ok"]=False
                    report["issues"].append(dict(kind="audio-check-failed",revisionId=state["revisionId"],
                                                 reason=str(error)[:160] if isinstance(error,ValueError) else "missing-or-invalid-audio"))
            return report

    def check(self,draftId):
        head,candidate,meta=self.candidate(draftId)
        report=self.review(candidate)
        scope=self.scope()
        report.pop("labels",None)
        report.pop("soundEvents",None)
        report["issues"]=[i if i.get("sceneId") in scope["sceneIds"] or i["kind"]=="audio-check-failed" else
                          dict(kind=i["kind"],readOnly=True) for i in report["issues"]]
        report["comparisons"]=[c for c in report["comparisons"] if any(
            s["sceneId"] in scope["sceneIds"] and s["startFrame"]<=c["frame"]<s["endFrame"] for s in candidate["scenes"])]
        return dict(report,draftId=draftId,headRevisionId=head["revisionId"],rebased=meta["base"]!=head["revisionId"])

    def preview(self,draftId,sceneId,paddingSeconds=1.5):
        from .delivery import preview
        before,after,meta=self.candidate(draftId)
        require(sceneId in meta["targets"] and 0<=paddingSeconds<=self.scope()["paddingSeconds"],"out-of-scope")
        return preview(self.project,before,after,sceneId,paddingSeconds)

    def accept(self,draftId):
        """Owner only. Recheck the current head after the expensive full seam audit."""
        head,state,meta=self.candidate(draftId)
        report=self.review(state)
        require(report["ok"],"audit-failed",issues=report["issues"][:5])
        p=self.project
        with transaction(p):
            latest,rechecked,_=self.candidate(draftId)
            require(head==latest and rechecked==state,"head-advanced")
            name="apply-"+uuid4().hex
            p._draft(state,base=head["revisionId"],name=name)
            rid=p._accept(name,"user",consumed=draftId)
        return dict(revisionId=rid,rebased=meta["base"]!=head["revisionId"])

    def try_repair(self,issueId,*,budget,estimatedCost,**patch):
        """Reserve one of two attempts across processes, without applying a draft."""
        require(isinstance(issueId,str) and issueId.strip(),"invalid-issue")
        require(all(type(n) is int and n>=0 for n in (budget,estimatedCost)),"invalid-budget")
        with transaction(self.project) as db:
            db.execute("CREATE TABLE IF NOT EXISTS repairs(issue TEXT PRIMARY KEY, rounds INTEGER, spent INTEGER, stop TEXT)")
            db.execute("INSERT OR IGNORE INTO repairs VALUES(?,0,0,NULL)",(issueId,))
            row=db.execute("SELECT * FROM repairs WHERE issue=?",(issueId,)).fetchone()
            spent=db.execute("SELECT SUM(spent) FROM repairs").fetchone()[0]
            single=budget
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='limits'").fetchone():
                from .jobs import JobCenter
                limits=db.execute("SELECT * FROM limits").fetchone()
                budget=min(budget,limits["total"]-JobCenter._exposure(db))
                single=limits["single"]
            reason=row["stop"] or ("round-limit" if row["rounds"]>=2 else
                                   "budget-limit" if spent+estimatedCost>budget or spent>=budget or estimatedCost>single else None)
            if reason:
                db.execute("UPDATE repairs SET stop=? WHERE issue=?",(reason,issueId))
                return dict(status="human-review",reason=reason)
            db.execute("UPDATE repairs SET rounds=rounds+1,spent=spent+? WHERE issue=?",(estimatedCost,issueId))
        try:
            draft=self.patch(**patch)
            report=self.check(draft["draftId"])
            reason="passed" if report["ok"] else ("round-limit" if row["rounds"]==1 else
                                                  "budget-limit" if spent+estimatedCost>=budget else None)
        except Refusal as error:
            reason=error.code
            draft,report={},None
            with transaction(self.project) as db:
                db.execute("UPDATE repairs SET spent=spent-? WHERE issue=?",(estimatedCost,issueId))
        if reason:
            with transaction(self.project) as db:
                db.execute("UPDATE repairs SET stop=? WHERE issue=?",(reason,issueId))
        return dict(status="ready" if reason=="passed" else "human-review" if reason else "retry",
                    reason=reason,report=report,**draft)

    def call(self,name,params):
        handlers=dict(aqin_get_selection_context=self.context,aqin_search_motions=self.search,
                      aqin_propose_draft_patch=self.patch,aqin_check_draft=self.check,aqin_render_seam_preview=self.preview)
        try:
            require(name in handlers,"unknown-tool")
            args=dict(params)
            if args.pop("projectId",self.project.info["projectId"])!=self.project.info["projectId"]:
                raise Refusal("out-of-scope")
            return {"ok":True,"data":handlers[name](**args)}
        except Refusal as exc:
            return {"ok":False,"error":{"code":exc.code,**exc.details}}
        except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,subprocess.SubprocessError) as exc:
            code="invalid-request"
            if any(t in str(exc) for t in ("untrusted-external-mutation","identity mismatch","asset changed")):
                code="untrusted-external-mutation"
            if isinstance(exc,subprocess.SubprocessError):
                code="worker-failed"
            return {"ok":False,"error":{"code":code}}

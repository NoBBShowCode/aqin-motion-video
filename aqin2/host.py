"""Desktop owner API. The workspace, revision files and job database are authoritative."""
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
import json
import re
import shutil
import tempfile
import threading
from uuid import uuid4

from . import designs, studio
from .catalog import Catalog
from .coordination import transaction
from .delivery import preview, submit_export
from .playback import make_playback
from .render_defaults import signature_enabled
from .gateway import Engine, Refusal, component_contracts, diff, fingerprint, grant, require, scenes
from .jobs import JobCenter, Step
from .core import digest
from .media import prepare
from .live import LiveCache
from .storage import asset_sha
from .packages import MotionLibrary, run_audit
from .storage import Workspace, read, save, verified, safe_name


def dependencies(p, rid):
    require(rid in p.info["revisions"],"unknown-revision")
    obj=verified(p.path/"revisions"/(safe_name(rid)+".json"))
    require(fingerprint(obj)==p.info["revisions"][rid],"untrusted-external-mutation")
    seen=set()
    for key,a in {"narration":obj["editMap"]["source"],**obj.get("assets",{})}.items():
        if "path" not in a:
            continue
        path=(p.path/a["path"]).resolve()
        if path in seen:
            continue
        seen.add(path)
        require(path.parent in (p.path/"source",p.path/"assets"),"invalid-asset")
        if not path.is_file() or asset_sha(path,interactive=True)!=a["sha256"]:
            yield dict(key=key,sha256=a["sha256"],path=a["path"],missing=not path.exists())


def deliveries(p):
    return [dict(id=path.parent.name,**{k:r[k] for k in ("revisionId","revisionSha256","verification","humanReview")},
                 review=read(path.parent/"owner-review.json") if (path.parent/"owner-review.json").exists() else None)
            for path in sorted((p.path/"exports").glob("rev-*/delivery-receipt.json"),reverse=True)
            for r in [read(path)]]


def review_drafts(e):
    p=e.project
    for did in p.info["activeDrafts"]:
        if not did.startswith("draft-"):
            continue
        try:
            before,after,meta=e.candidate(did)
            changes=[dict(sceneId=k,changes=list(diff(scenes(before)[k],scenes(after)[k]))) for k in meta["targets"]]
            yield dict(id=did,status="ready",base=meta["base"],diff=changes)
        except Refusal as exc:
            yield dict(id=did,status=exc.code,**exc.details)
        except (ValueError,OSError):
            yield dict(id=did,status="untrusted-external-mutation")


def status(center):
    p=center.project
    with transaction(p) as db:
        ids=[r[0] for r in db.execute("SELECT id FROM jobs ORDER BY rowid DESC")]
        limits=dict(db.execute("SELECT * FROM limits").fetchone())
        repairs=center._repairs(db)
    jobs=[]
    for key in ids:
        row=center.status(key)
        row["retryable"]=key in center.steps and row["status"] in ("failed","cancelled")
        row["finished"]=list(row["completed"])
        row["review"]=row["completed"].get("review")
        row.pop("completed")
        jobs.append(row)
    info=p.info
    return dict(jobs=jobs,limits=limits,actual=sum(j["actual"] for j in jobs),
                reserved=sum(j["reserved"] for j in jobs)+repairs,
                drafts=info["activeDrafts"],head=info["headRevision"])


@lru_cache(maxsize=32)
def schemas_for(path, identities):
    # Only static module identities are cached, not project state.
    from .storage import Project
    p=Project(path)
    state={"scenes":[dict(sceneId="inspect",nodes=json.loads(identities))]}
    result=component_contracts(p,state,["inspect"])
    # Show only controls consumed by this legacy camera variant. Keep the
    # original schema in the gateway so historical instances still validate.
    from .contracts import editorial_fields
    from .media import components
    for name,data in components(state,root=p.path).items():
        if b"function receipt(x,y,theta,si,stage)" not in data:
            continue
        contract=result.get(name,{})
        if contract.get("objects"):
            continue
        second=data.splitlines()[1:2]
        if second and second[0].startswith(b"const cfg="):
            try:
                kind=json.loads(second[0].split(b"=",1)[1].rstrip(b";"))["kind"]
                fields=contract["fields"]
                used=editorial_fields(kind,fields.get("k",{}).get("default"))
                contract["fields"]={k:v for k,v in fields.items() if k in used}
            except (ValueError,KeyError,TypeError):
                continue
    return result


def contracts(p,state):
    components=[{k:v for k,v in n.items() if k in ("type","component","componentSha256","componentPath")}
                for s in state["scenes"] for n in studio.nodes(s["nodes"]) if n["type"]=="component"]
    return schemas_for(p.path,json.dumps(components,sort_keys=True))


def schemas(p,state):
    return {key:value["fields"] for key,value in contracts(p,state).items()}


class Desktop:
    def __init__(self,root):
        self.ws=Workspace(root)
        self.library=MotionLibrary(self.ws)
        self.temp=tempfile.TemporaryDirectory(dir=self.ws.root/"cache")
        self.guard=threading.RLock()
        self.playback_lock=threading.Lock()
        self.centers={}
        self.live=LiveCache(self.ws.root)

    def close(self):
        for center in self.centers.values():
            center.pool.shutdown(wait=True)
        self.live.close()
        self.temp.cleanup()

    def center(self,pid):
        with self.guard:
            if pid not in self.centers:
                self.centers[pid]=JobCenter(self.ws.open(pid))
            return self.centers[pid]

    def upload(self,stream,size,extension):
        require(extension in (".motion",".zip",".mp4",".mov",".wav",".mp3",".m4a",".webm",".mkv",".flac",
                              ".jpg",".jpeg",".png",".webp",".aac",".ogg",".srt"),"unsupported-upload")
        require(0<size<=2**32 and (extension not in (".motion",".zip") or size<=64*1024**2),"invalid-size")
        path=Path(self.temp.name)/(uuid4().hex+extension)
        with path.open("xb") as dst:
            while size:
                chunk=stream.read(min(size,1024*1024))
                require(chunk,"incomplete-upload")
                dst.write(chunk)
                size-=len(chunk)
        return dict(upload=path.name)

    def file(self,key):
        require(re.fullmatch("[a-f0-9]{32}[.][a-z0-9]+",key),"invalid-upload")
        path=Path(self.temp.name)/key
        require(path.is_file(),"missing-upload")
        return path

    def media(self,q):
        if "live" in q:
            return self.live.resolve(q["live"])
        if "demo" in q:
            return designs.builtin_video(q["demo"])
        if "board" in q:
            name=q["board"]
            require(re.fullmatch(r"[0-9]{2}-[A-Z]-[a-z0-9-]+-[a-f0-9]{32}\.motion\.md\.zip",name),"invalid-board")
            path=self.ws.root/"exports"/name
            require(path.is_file() and path.resolve()==path,"missing-board")
            return path
        p=self.ws.open(q["pid"])
        folder=p.path/"exports"
        if "package" in q:
            require(re.fullmatch("dispatch-[a-f0-9]{32}\\.motion",q["package"]),"invalid-package")
            path=folder/q["package"]
        elif "preview" in q:
            folder=p.path/".aqin/previews"
            require(q["file"] in ("before.mp4","after.mp4","before.png","after.png"),"invalid-preview")
            path=folder/safe_name(q["preview"])/q["file"]
        elif "stem" in q:
            require(q["stem"] in ("voice.wav","sfx.wav","mix.wav"),"invalid-stem")
            path=folder/safe_name(q["id"])/"audio"/q["stem"]
        elif "original" in q:
            src=p.snapshot(q["original"])["editMap"]["source"]
            folder=p.path/"source"
            path=p.path/src["path"]
        else:
            require(q["file"] in ("video.mp4","delivery-receipt.json"),"invalid-delivery")
            path=folder/safe_name(q["id"])/q["file"]
        require(path.resolve().is_relative_to(folder) and path.is_file(),"missing-file")
        if "original" in q:
            from .audio import pcm,wav
            proxy=Path(self.temp.name)/(digest(path)["sha256"]+".wav")
            if not proxy.exists():
                dest=proxy.with_name(uuid4().hex+".preview.wav")
                wav(dest,pcm(path))
                dest.replace(proxy)
            return proxy
        if q.get("play")=="1" and path.suffix==".mp4":
            # Desktop decoders may lack lossless H.264/ALAC. Never replace the verified master.
            with self.playback_lock:
                if path.name=="video.mp4" and (path.parent/"delivery-receipt.json").is_file():
                    record=read(path.parent/"delivery-receipt.json")
                    ready=path.parent/"playback.mp4"
                    if (ready.is_file() and ready.resolve()==ready and
                            record.get("verification",{}).get("output_sha256")==digest(path)["sha256"] and
                            record.get("playback",{}).get("sha256")==digest(ready)["sha256"]):
                        return ready
                proxy=Path(self.temp.name)/(digest(path)["sha256"]+".mp4")
                if proxy.exists():
                    return proxy
                dest=proxy.with_name(uuid4().hex+".proxy.mp4")
                try:
                    make_playback(path,dest)
                    dest.replace(proxy)
                finally:
                    dest.unlink(missing_ok=True)
                return proxy
        return path

    def project(self,p,rid=None):
        info=p.info
        rid=rid or info["headRevision"]
        response=dict(info=info,path=str(p.path),revisionId=rid,deliveries=deliveries(p),missing=list(dependencies(p,rid)))
        if response["missing"]:
            return response
        state=p.snapshot(rid,interactive=True)
        if "crew" in state.get("artDirection",{}).get("director",{}):
            from .polish.quality import status as crew_status
            response["crewStatus"]=crew_status(p,state)
        eng=Engine(p.path)
        scope=eng.scope()["sceneIds"] if eng.grantfile.exists() else []
        from .audio import music_mode
        return dict(response,state=state,signatureEnabled=signature_enabled(state),
                    schemas=schemas(p,state),grant=scope,musicMode=music_mode(state),
                    subObjects={k:list(v["objects"].values()) for k,v in contracts(p,state).items()},
                    events=studio.validate_timing(deepcopy(state)),drafts=list(review_drafts(eng)))

    def api(self,action,d):
        if action=="planMotion":
            from .routing import plan
            return plan(self.library, d["brief"])
        if action=="polishCatalog":
            from .polish import UNITS, HOME, contract
            from .polish.proof import certified
            from base64 import b64encode
            proofs=certified()
            entries=[]
            for kind in UNITS:
                cover=HOME/"covers"/(kind+".jpg")
                entries.append(dict(**contract(kind),level=proofs.get(kind,{}).get("level","L2"),
                                    cover=b64encode(cover.read_bytes()).decode() if cover.exists() else None))
            return dict(units=entries)
        if action=="list":
            projects=[]
            for entry in self.ws.projects:
                item=dict(entry)
                if item["readOnly"]:
                    item.pop("openWith", None)
                    item["unavailable"] = True
                else:
                    try:
                        p=self.ws.open(item["projectId"])
                        item.update(head=p.info["headRevision"],deliveries=len(deliveries(p)))
                    except (OSError,ValueError):
                        item["unavailable"]=True
                projects.append(item)
            return dict(projects=projects[::-1],root=str(self.ws.root))
        if action=="import":
            with self.guard:
                result=self.library.ingest(self.file(d["upload"]))
            return result
        if action=="search":
            with self.guard:
                return designs.catalog(self.library,d)
        if action=="design":
            return designs.lookup(self.library,d)
        if action=="board":
            from .performance import SERIES
            from . import brandhouse,commerce
            key,layout=d["selection"],d["layout"]
            require(re.fullmatch(r"[0-9]{2}-[A-Z](?::[a-z0-9-]+)?",key) and (key.split(":")[0] in SERIES or brandhouse.family(key) or commerce.family(key)) and
                    layout in ("portrait","landscape"),"unsupported-board")
            folder=self.ws.root/"exports"
            folder.mkdir(exist_ok=True)
            require(folder.resolve()==folder,"invalid-board-directory")
            path=folder/(key.replace(":","-")+"-"+layout+"-"+uuid4().hex+".motion.md.zip")
            with self.guard:
                bridge=Catalog(self.library)
                if not bridge.index.exists():
                    bridge.scan()
                bridge.export_board(key,path,layout=layout,params=d.get("params"))
            return dict(filename=path.name,path=str(path))
        if action=="demo":
            return designs.demo_packet(self.library,d["key"],d["frame"],d["props"])
        if action=="create":
            require(d["name"].strip(),"name-required")
            uploads={k:self.file(v) for k,v in d["uploads"].items()}
            design=designs.lookup(self.library,d["design"]) if d.get("design") else None
            with self.guard:
                p=self.ws.create(d["name"])
                try:
                    if d.get("autoCut") is True:
                        from .autocut import new_episode
                        extra=set(uploads)-{"voice","music","srt"}
                        require("voice" in uploads and (not extra or
                                ((d.get("polish") is True or d.get("cinema") is True) and len(extra)<=32 and
                                 all(re.fullmatch(r"cutaway[0-9]{1,2}",k) for k in extra))),"invalid-episode-input")
                        state=new_episode(p,d,uploads)
                    elif d.get("reuseMotion") is True:
                        from .reuse import new_motion
                        state=new_motion(p,d,uploads,design)
                    else:
                        state=studio.new_state(p,d,uploads,design)
                    p.draft(state,base=None)
                    p.accept()
                except Exception:
                    # Unregister only this failed, newly initialized project.
                    idx=verified(self.ws.index)
                    idx["projects"]=[x for x in idx["projects"] if x["projectId"]!=p.info["projectId"]]
                    save(self.ws.index,idx,replace=True)
                    if p.path.resolve().parent==self.ws.root/"projects":
                        shutil.rmtree(p.path)
                    raise
            return self.project(p)
        center=self.center(d["pid"])
        p=center.project
        engine=Engine(p.path)
        rid=d.get("rid") or p.info["headRevision"]
        if action=="open":
            return self.project(p,rid)
        if action=="jobs":
            return status(center)
        if action=="projectBoard":
            # Rebuild from the reviewed catalog. Only declared text/colour values
            # cross from the snapshot, never a project module, media or transcript.
            from .performance import SERIES
            from .storage import canonical, sha
            scene=scenes(p.snapshot(rid))[d["sceneId"]]
            ref=scene["designRefs"][0]
            uid=ref["unitId"]
            layout=ref["layout"]
            from . import commerce
            if commerce.family(uid) and ref["packageId"]==commerce.KEY:
                template=commerce.lookup(uid,layout)
                require(template["ref"]["contentSha256"]==ref["contentSha256"],"stale-catalog-version")
                return self.api("board",dict(selection=uid,layout=layout,params=studio.index(scene)["motion"]["props"]))
            require(ref["packageId"] in SERIES and scene["productionMode"]=="direct-reuse","not-catalog-motion")
            manifest,_,unit=Catalog(self.library).unit(uid)
            require(sha(canonical(manifest))==ref["contentSha256"],"stale-catalog-version")
            from .reuse import player
            spec=player(Catalog(self.library),uid,layout)
            fields=next(u["params"] for u in spec["units"] if u["id"]==unit["sceneId"])
            values=studio.index(scene)["motion"]["props"]
            return self.api("board",dict(selection=uid,layout=layout,params={f["key"]:values[f["key"]] for f in fields}))
        if action=="crewReview":
            from .polish.quality import rereview
            rereview(p,rid)
            return self.project(p)
        if action=="crewPack":
            from .polish.quality import load_pack
            return load_pack(p,p.snapshot(rid))
        if action=="cinemaFrame":
            from .polish.screening import thumbnail
            return thumbnail(p,p.snapshot(rid),d["index"])
        if action=="signature":
            from .live import signature
            canvas=p.snapshot(rid,interactive=True)["canvas"]
            return signature(canvas["width"],canvas["height"],canvas["durationFrames"])
        if action=="masterPreview":
            state=p.snapshot(rid)
            return self.live.master(p,state,studio.validate_timing(deepcopy(state)))
        if action=="live":
            state=p.snapshot(rid,interactive=True)
            return self.live.manifest(p,state,studio.validate_timing(deepcopy(state)))
        if action=="liveClear":
            with tempfile.TemporaryDirectory(dir=self.temp.name) as tmp:
                return self.live.clear_frames(p,p.snapshot(rid,interactive=True),d["frame"],Path(tmp))
        if action=="frame":
            state=p.snapshot(rid,interactive=True)
            with tempfile.TemporaryDirectory() as tmp:
                spec,files,_=prepare(p,state,Path(tmp),still=d["frame"])
                return run_audit([dict(project=spec,stillFrame=d["frame"])],files)[0]
        if action=="recoverVisual":
            from .precision import recover_visual, staging
            missing=list(dependencies(p,rid))
            require(len(missing)==1 and missing[0]["sha256"]==d["sha256"] and missing[0]["missing"],
                    "请先重新关联其他缺失或摘要不符的文件")
            require(rid==p.info["headRevision"],"历史快照只允许重新关联原文件")
            state=p._record(rid)
            source=self.file(d["upload"])
            if d.get("confirmed") is not True:
                with staging(p,state,self.temp.name,[missing[0]["path"]]) as staged:
                    return recover_visual(staged,state,missing[0],source,d)
            recover_visual(p,state,missing[0],source,d)
            with transaction(p):
                require(p.info["headRevision"]==rid and "working" not in p.info["activeDrafts"],"head-advanced")
                p._draft(state,base=rid,name="working")
                p._accept("working","user")
            return self.project(p)
        if action=="relink":
            missing=next(x for x in dependencies(p,rid) if x["sha256"]==d["sha256"])
            path=self.file(d["upload"])
            require(digest(path)["sha256"]==d["sha256"],"asset identity mismatch")
            target=p.path/missing["path"]
            require(missing["missing"],"请先移走同名的错误素材")
            with path.open("rb") as src,target.open("xb") as dst:
                shutil.copyfileobj(src,dst)
            return self.project(p,rid)
        if action=="extract":
            return designs.extract_design(self.library,p,p.snapshot(rid),d["sceneId"])
        if action=="ackWarnings":
            job=center.status(d["job"])
            result=job["completed"].get("review",{})
            require(result.get("warnings") and job["metadata"]["revisionId"]==rid,"该版本未找到审片提示")
            save(center.directory(d["job"])/"warnings-ack.json",
                 dict(revisionId=rid,acknowledgedBy="user",warnings=result["warnings"]),replace=True)
            return dict(ok=True)
        if action=="cancel":
            center.cancel(d["job"])
            return status(center)
        if action=="retry":
            center.retry(d["job"])
            return status(center)
        if action=="budget":
            total,single=d["total"],d["single"]
            require(type(total) is int and type(single) is int and 0<=single<=total<=10**12,"invalid-budget")
            with transaction(p) as db:
                require(center._exposure(db)+center._repairs(db)<=total,"budget-already-reserved")
                db.execute("UPDATE limits SET total=?,single=?",(total,single))
            return status(center)
        if action=="audit":
            def inspect(key,done):
                report=engine.review(p.snapshot(rid))
                report.pop("labels",None)
                return report
            return dict(job=center.submit([Step("review",inspect)],metadata=dict(revisionId=rid,kind="audit")))
        if action=="export":
            return dict(job=submit_export(center,rid))
        if action=="owner-review":
            folder=p.path/"exports"/safe_name(d["id"])
            rec=read(folder/"delivery-receipt.json")
            require(rec["revisionId"]==rid and digest(folder/"video.mp4")["sha256"]==rec["verification"]["output_sha256"],
                    "invalid-delivery")
            require(d["decision"] in ("accepted","returned"),"invalid-decision")
            save(folder/"owner-review.json",dict(revisionId=rid,decision=d["decision"],notes=d["notes"]),replace=True)
            return self.project(p,rid)
        if action=="preview":
            before=after=p.snapshot(rid)
            if d.get("draft"):
                try:
                    before,after,_=engine.candidate(d["draft"])
                except Refusal as exc:
                    if exc.code!="scene-conflict":
                        raise
                    after=p._validate(p.load_draft(d["draft"])["state"])
            elif d.get("currentOnly") is not True and before["parentRevisionId"]:
                before=p.snapshot(before["parentRevisionId"])
            result=preview(p,before,after,d["sceneId"],d.get("padding",1.5),desktop=True,
                           current_only=d.get("currentOnly") is True and not d.get("draft"))
            return dict(preview=Path(result["after"]["video"]).parent.name,
                        start=result["firstFrame"],end=result["endFrameExclusive"])
        if action=="restore":
            p.restore(rid)
            return self.project(p)
        require(p.info["headRevision"]==rid,"head-advanced")
        if action in ("propose","commit"):
            from .precision import apply, compare, staging
            from .storage import canonical,sha
            before=p.snapshot(rid,interactive=True)
            state=deepcopy(before)
            command=d["command"]
            token=sha(canonical([rid,command]))
            source=self.file(command["upload"]) if command.get("upload") else None
            if action=="propose":
                with staging(p,before,self.temp.name) as staged:
                    result=apply(staged,state,command,source)
                    require(state!=before,"当前操作没有改动")
                    pictures=[]
                    if command["kind"] not in ("voice","voiceLock","music","effects","event"):
                        pictures=compare(staged,before,state,d["frame"])
                return dict(result=result,pictures=pictures,token=token)
            require(d.get("token")==token,"请重新预览")
            apply(p,state,command,source)
            require(state!=before,"当前操作没有改动")
            with transaction(p):
                require(p.info["headRevision"]==rid and "working" not in p.info["activeDrafts"],"head-advanced")
                p._draft(state,base=rid,name="working")
                p._accept("working","user")
            return self.project(p)
        if action=="edit":
            state=p.snapshot(rid)
            design=designs.lookup(self.library,d["design"]) if d.get("design") else None
            studio.change(p,state,d,schemas(p,state),design)
            if d.get("prop") in ("trimStartFrame","assetId"):
                from .precision import validate_media
                validate_media(p,state)
            if d.get("prop","").startswith("props."):
                s=scenes(state)[d["sceneId"]]
                with tempfile.TemporaryDirectory() as directory:
                    frame=s["startFrame"]
                    spec,files,_=prepare(p,state,Path(directory),still=frame)
                    run_audit([dict(project=spec,stillFrame=frame)],files)
            with transaction(p):
                require(p.info["headRevision"]==rid and "working" not in p.info["activeDrafts"],"head-advanced")
                p._draft(state,base=rid,name="working")
                p._accept("working","user")
        elif action=="grant":
            grant(p,d["sceneIds"],d.get("assets",[]))
        elif action=="revoke":
            with transaction(p):
                engine.grantfile.unlink(missing_ok=True)
        elif action=="accept":
            engine.accept(d["draft"])
        elif action=="discard":
            with transaction(p):
                info=p.info
                info["activeDrafts"].remove(d["draft"])
                save(p.pointer,info,replace=True)
        elif action in ("undo","redo"):
            p.restore(action=action)
        else:
            raise ValueError("unknown-action")
        return self.project(p)

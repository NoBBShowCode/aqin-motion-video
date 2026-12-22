"""Visual sourcing, shot design, timing and bounded repair for the optional director mode."""
from pathlib import Path
from tempfile import TemporaryDirectory

from . import cinema
from .footage import TYPES


class Index:
    def __init__(self, pool):
        self.pool=pool
        self.samples={}
        self.layers=[]
        self.repairs=[]
        self.engine="标签与时间规则"
        self.model=None
        if not pool.cards:
            return
        try:
            from .vision import Vision
            self.model=Vision()
        except Exception as exc:
            pool.log.append(dict(label="视觉模型",issue="当前使用标签匹配。请检查本地模型安装。",reason=type(exc).__name__))
            return
        self.engine="CLIP ViT-B/32 · U²-NetP"
        for i,(path,item) in enumerate(pool.cards):
            try:
                self.samples[i]=self.model.scan(path,item["start"],item["total"])
            except Exception as exc:
                pool.log.append(dict(label=item["label"],issue="画面采样失败，保留标签",reason=type(exc).__name__))

    def evidence(self,i,roles,duration):
        """Visual evidence is additive. Never replace an explicit category or source IN."""
        samples=self.samples.get(i,[])
        if not samples:
            return None
        from .vision import pick
        row=self.pool.cards[i][1]
        result=pick(samples,roles,row["start"],duration,row["total"],fixed=bool(row["start"]))
        if result is None:
            return False
        return result

    def split(self, key, position, index, single=False):
        """Preserve the source; pin alpha crops as ordinary, independently addressable assets."""
        pool=self.pool
        if not self.model:
            return []
        path,row=pool.cards[int(key[7:])-1]
        if row["total"] is not None:
            return []
        try:
            masks=self.model.layers(path)
        except Exception as exc:
            pool.log.append(dict(label=row["label"],issue="分层未完成，保留原始素材",reason=type(exc).__name__))
            return []
        if not masks or (single and len(masks)!=1):
            return []
        items=[]
        with TemporaryDirectory() as tmp:
            for j,(region,png) in enumerate(masks[:5]):
                label=f"layer{index:03d}-{j}"
                file=Path(tmp)/(label+".png")
                file.write_bytes(png)
                pool.assets[label]=pool.project.ingest(file)
                self.layers.append(dict(assetId=label,parent=key,frame=position,order=j,**region))
                items.append((label,0))
        return items

    def resolve(self, shot, i, layout):
        effect=shot["effect"]
        duration=shot["endFrame"]-shot["startFrame"]
        slots=shot["slots"]
        timed=[]
        roles={"receipt":"product","badge":"event","album":"event","recall":"brand","parts":"part",
               "clock":"operation","camera":"camera","sketch":"design"}
        for j,(key,start) in enumerate(slots):
            idx=int(key[7:])-1
            row=self.pool.cards[idx][1]
            spoken=next((k for k,r in TYPES.items() if r.search(shot["text"])),None)
            role="product" if effect=="sketch" and j else roles.get(effect) or spoken or row["role"]
            hit=self.evidence(idx,[role],duration)
            if hit and not start and row["total"] is not None and role in TYPES:
                start=hit["start"]
                shot.setdefault("retrieval",[]).append(dict(assetId=key,**hit))
            timed.append((key,start))
        shot["slots"]=timed
        if layout!="portrait":
            return
        # Keep the certified renderer for abstract diagrams and landscape contracts.
        if not timed and effect!="host":
            return
        p=shot["params"]
        kind={"receipt":"order","parts":"product","badge":"community","recall":"memory"}.get(effect,effect)
        if kind not in cinema.TITLES or (kind=="focus" and len(timed)!=2):
            return
        if kind=="order" and not p.get("after") and ("订单" not in p["heading"] or p["heading"]=="订单"):
            return
        inputs=timed
        if kind in {"product","order"} and len(timed)==1:
            layers=self.split(timed[0][0],shot["startFrame"],i,single=kind=="order")
            if layers:
                inputs=layers
                # Restore the relative positions from the actual masks, not an arbitrary radial layout.
                shot["registration"]=[r["box"] for r in self.layers[-len(layers):]]
        if kind=="host":
            inputs=[("voice",shot["startFrame"])]
        if kind=="path" and len(inputs)!=2:
            return
        if kind=="album" and len(inputs)>3:
            kind="community"
        # Source labels are always backed by the retained words.
        props=dict(a=p["heading"],beat=p["beat"],accent="#ed263c",scrim=0)
        if kind in ("order","product","proof","detail"):
            props["travel"]=58 if kind in ("order","product") else 32
        if kind=="order":
            props["pressure"]=68
        if kind=="product" and len(inputs)>1:
            props["spread"]=66
        if p.get("after") and p["after"]!=props["a"]:
            props["b"]=p["after"]
        if kind in ("focus","path"):
            props.update(a=p["before"],b=p["after"],c=p["heading"])
        elif kind=="order":
            if p.get("after"):
                props.update(b=p["after"])
            else:
                props.update(a=p["heading"].replace("订单","",1).strip() or p["heading"],b="订单")
        elif kind=="community":
            props["k"]=props.pop("b","现场")
        elif kind=="product":
            props.setdefault("k","产品细节")
        elif kind=="host":
            for k in ("cx","cy","zoom"):
                if k in p:
                    props[k]=p[k]
        elif kind=="memory":
            props.setdefault("k","")
            if not props["k"]:
                del props["k"]
        if kind=="sketch" and len(inputs)==1:
            props.pop("b",None)
        shot.update(camera=kind,cameraInputs=inputs,directionProps=props)

    def direct(self,shots,layout):
        from .crew import join_cut
        previous=None
        for i,s in enumerate(shots):
            s.pop("enterWipe",None)
            s.pop("exitWipe",None)
            if s.get("kind")!="polish":
                previous=None
                continue
            self.resolve(s,i,layout)
            if previous:
                join_cut(previous,s,previous.get("effect") in ("clock","receipt","path","camera"),self.pool.assets)
            previous=s
        # One bounded revision pass. A second pass only records unresolved problems.
        self.review(shots,True)
        self.remaining=self.review(shots,False)

    def review(self,shots,repair=False):
        issues=[]
        recent=None
        for i,s in enumerate(shots):
            current=s.get("camera") or s.get("effect") or s["kind"]
            if current==recent and current not in ("host","presenter","chapter"):
                issues.append(dict(no=i+1,issue="连续同构镜头，检查变化"))
            recent=current
            if s["endFrame"]-s["startFrame"]>420:
                issues.append(dict(no=i+1,issue="检查长镜头的信息密度"))
            props=s.get("directionProps")
            if not props:
                continue
            beat=props["beat"]
            end=s["endFrame"]-s["startFrame"]
            # Do not change speech or stretch complete 07-P motion windows.
            if end-beat<31 or beat<16:
                issues.append(dict(no=i+1,issue="落点阅读时间过短"))
                if repair and end>=47:
                    new=max(16,min(end-31,beat))
                    props["beat"]=s["params"]["beat"]=new
                    self.repairs.append(dict(no=i+1,issue="为动作保留阅读时间",before=beat,after=new))
            if current=="host" and props.get("zoom") and (abs(props.get("cx",50)-50)>17 or props.get("cy",25)<16):
                issues.append(dict(no=i+1,issue="边缘人脸不适合推近"))
                if repair:
                    self.repairs.append(dict(no=i+1,issue="保护靠边人脸",before=props["zoom"],after=0))
                    props["zoom"]=s["params"]["zoom"]=0
        return issues

    def report(self,shots):
        return dict(engine=self.engine,frames=sum(map(len,self.samples.values())),layers=len(self.layers),
                    regions=self.layers,repairs=self.repairs,issues=self.remaining,cards=cinema.board(shots),
                    samples={f"cutaway{i+1}":rows for i,rows in self.samples.items()})


def attach(project,shot,scene,events,index,*,timeline):
    kind=shot["camera"]
    inputs=shot["cameraInputs"]
    bindings=[dict(type="presenter-window",assetId=k) if k=="voice" else
              dict(type="media-frame",assetId=k,trimStartFrame=f,clock="asset-source") for k,f in inputs]
    cfg=dict(kind=kind,duration=shot["endFrame"]-shot["startFrame"],images=inputs,
             enter=shot.get("enterWipe",False),exit=shot.get("exitWipe",False))
    if shot.get("registration"):
        cfg["regions"]=shot["registration"]
    props=shot["directionProps"]
    if kind=="host":
        cfg["variant"]=3 if index%2 else 0
    scene["nodes"].append(cinema.mount(project,cfg,props,bindings))
    scene["supportingRefs"]["polish.props"]=scene["ownershipRefs"]
    from . import contract
    sounds=contract(shot["effect"])
    for offset,name,sound in [(0,"entry","whoosh" if cfg["enter"] else sounds["entry"]),
                              (props["beat"],"land",sounds["land"])]:
        if name=="entry" and kind=="host":
            continue
        cue="dir-"+name
        # Shot positions are on the edited clock. Store the corresponding source anchor.
        source_frame=timeline.convert(shot["startFrame"]+offset,inverse=True)
        scene["anchors"].append(dict(cueId=cue,clock="narration-source",frame=source_frame))
        events.append(dict(eventId=scene["sceneId"]+"-"+cue,boundSceneId=scene["sceneId"],
                           boundTrackAnchor=cue,soundId=sound,gain=.18 if offset else .13,
                           generatorSeed=4700+index*3+bool(offset),preserveTailAcrossCut=True))

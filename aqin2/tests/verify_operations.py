"""Acceptance checks on the disposable 6065-frame editorial fixture."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import subprocess
from aqin2.storage import Workspace, canonical, sha
from aqin2 import precision, studio
from aqin2.gateway import Refusal, apply_ops


def audit_first(project,state,folder):
    """Audit every frame of the merged shot in its original output clock."""
    from aqin2.media import prepare
    from aqin2.packages import run_audit
    end=state['scenes'][0]['endFrame']
    with TemporaryDirectory(dir=folder) as temp:
        spec,files,_=prepare(project,state,Path(temp),interval=(0,end),delivery=True)
        spec['scenes']=spec['scenes'][:1]
        spec['canvas']['durationFrames']=end
        ids={x['eventId'] for x in studio.validate_timing(state) if x['outputFrame']<end}
        spec['soundEvents']=[e for e in spec['soundEvents'] if e['eventId'] in ids]
        result=run_audit([dict(project=spec)],files)[0]
        assert result['ok'] and result['geometryFrames']==end,result.get('issues',[])[:3]
        return dict(frames=end,comparisons=len(result['comparisons']),warnings=len(result.get('warnings',[])))


def verify(root):
    ws=Workspace(root)
    p=ws.open(ws.projects[0]['projectId'])
    s=p.snapshot()
    meta=sha(canonical(s))
    rows={"base":s["revisionId"]}
    assert s["canvas"]["durationFrames"]==6065
    sid=s["scenes"][0]["sceneId"]
    def run(state,kind,source=None,project=p,**cmd):
        return precision.apply(project,state,dict(dict(kind=kind,sceneId=sid),**cmd),source)
    cap=deepcopy(s)
    indexed=[(x["sceneId"],n) for x in cap["scenes"] for n in precision.captions(x)]
    assert len(indexed)==56
    for scene,n in indexed[1:3]:
        studio.change(p,cap,dict(sceneId=scene,nodeId=n["nodeId"],kind="lock"),{})
    indexed[0][1]["styleOverrides"]=dict(color="#FFEE11")
    rows["style"]=run(cap,"styleBatch",scope="all",style=dict(color="#AACCEE",background="#09090BB0",
                      textAlign="left",font="AqinMono",highlight=dict(word="品牌",color="#EE2211",onsetFrame=0)))
    assert rows["style"]["changed"]==53,rows["style"]
    for x,y in zip(s["scenes"],cap["scenes"]):
        assert [(n["text"],*precision.interval(x,n)) for n in precision.captions(x)]==[(n["text"],*precision.interval(y,n)) for n in precision.captions(y)]
    assert cap["audioPlan"]==s["audioPlan"]
    try:
        run(deepcopy(s),"split",frame=76,strategy="hold")
    except Refusal as exc:
        assert '保护窗' in str(exc)
        rows["splitRejection"]=str(exc)
    else:
        raise AssertionError("protected split")
    for keep in ("first","last"):
        merged=deepcopy(s)
        rows["absorb-"+keep]=run(merged,"absorb",keep=keep)
        first=merged["scenes"][0]
        assert len(precision.captions(first))==len(precision.captions(s["scenes"][0]))+len(precision.captions(s["scenes"][1]))
        assert len({x["nodeId"] for x in first["nodes"]})==len(first["nodes"])
        assert [r for x in merged["scenes"] for r in x["ownershipRefs"]]==[r for x in s["scenes"] for r in x["ownershipRefs"]]
        assert merged["editMap"]==s["editMap"]
        if "--audit" in sys.argv:
            rows["absorb-"+keep]["audit"]=audit_first(p,merged,root)
            print(keep,rows["absorb-"+keep]["audit"],flush=True)
    swapped=deepcopy(s)
    rows["swap"]=run(swapped,"swap",sceneId="s05",target="s17")
    assert all(x["review"]=="needs-review" for x in rows["swap"]["scenes"])
    lock=deepcopy(s)
    studio.change(p,lock,dict(sceneId=sid,nodeId="editorial",subObjectId="left",kind="lock"),{})
    for child in ("left","right","slot-0"):
        op=dict(op="set",sceneId=sid,nodeId="editorial",subObjectId=child,prop="transformOverride.dy",value=42)
        try:
            apply_ops(p,lock,dict(sceneIds=[sid],assetIds=[]),[sid],[op])
        except Refusal as exc:
            assert child=="left" and exc.code=="locked"
            rows[child]="locked"
        else:
            assert child!="left"
            rows[child]="allowed"
    with TemporaryDirectory(dir=root) as folder:
        png=Path(folder)/"logo.png"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=green@0.6:s=140x220,format=rgba",
                        "-frames:v","1",str(png)],check=True)
        trial=deepcopy(s)
        with precision.staging(p,trial,folder) as stage:
            info=run(trial,"replace",png,project=stage,nodeId="editorial",slot=0,whole=True,filename=png.name)
            rows["replacement"]=info
            assert info["alpha"] and trial["scenes"][0]["nodes"][0]["motionBindings"][0]["whole"]
            assert trial["scenes"][1:]==s["scenes"][1:]
            before,after=precision.compare(stage,s,trial,45)
            assert before!=after
    assert meta==sha(canonical(p.snapshot()))
    rows["unchanged"]=True
    (root/"evidence"/"operations.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    print(rows["style"],rows["unchanged"])




def pixel_checks(p,state,output):
    import base64
    import cv2
    import numpy as np
    from aqin2.contracts import convert
    from aqin2.media import prepare
    from aqin2.packages import run_audit
    from aqin2.polish.proof import sample,swatch

    def first(s):
        return s['scenes'][0]['nodes'][0]

    base=p.snapshot(state["parentRevisionId"])
    assert first(base).get("contractVersion") is None
    jobs=[]
    resources={}
    names=[]
    with TemporaryDirectory(dir=output) as tmp,precision.staging(p,base,output) as stage:
        def shot(s,f,name):
            spec,files,_=prepare(stage,s,Path(tmp)/name,still=f)
            resources.update(files)
            jobs.append(dict(project=spec,stillFrame=f))
            names.append(name)
        shot(base,45,'legacy')
        tinted=deepcopy(base)
        assert tinted.get("runtimeCompat",1)==1
        precision.captions(tinted["scenes"][0])[0]["color"]="#102246"
        shot(tinted,45,'legacy-color')
        upgraded=deepcopy(base)
        precision.upgrade_colors(upgraded)
        convert(stage,upgraded["scenes"][0],first(upgraded))
        shot(upgraded,45,'upgrade')
        first(upgraded)["props"]["gradient"]=first(state)["props"]["gradient"]
        shot(upgraded,45,'gradient')
        shot(upgraded,105,'red')
        first(upgraded)["props"]["accent"]=first(state)["props"]["accent"]
        shot(upgraded,105,'green')
        precision.captions(upgraded["scenes"][0])[0]['color']='#FFEC39'
        shot(upgraded,45,'caption')
        for f in (5,45,130):
            shot(upgraded,f,'original-'+str(f))
            moved=deepcopy(upgraded)
            first(moved)["subObjectOverrides"]=first(state)["subObjectOverrides"]
            shot(moved,f,'moved-'+str(f))
        reports=run_audit(jobs,resources)
        samples={}
        for name,item in zip(names,reports):
            data=base64.b64decode(item['png'])
            (output/(name+'.png')).write_bytes(data)
            samples[name]=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
        def changes(a,b):
            return np.any(samples[a]!=samples[b],axis=2)
        result={}
        for title,a,b in [('upgrade','legacy','upgrade'),('gradient','upgrade','gradient'),
                         ('card','red','green'),('subtitle','gradient','caption')]:
            diff=changes(a,b)
            y,x=np.where(diff)
            result[title]=dict(pixels=int(diff.sum()),bounds=[int(x.min()),int(y.min()),int(x.max()),int(y.max())] if len(x) else [])
        print(result,flush=True)
        assert not changes('legacy','legacy-color').any()
        # The opt-in module adds Canvas state boundaries. Accept rounding by
        # one code value only, never on the legacy replay path above.
        result['upgrade']['peak']=int(cv2.absdiff(samples['legacy'],samples['upgrade']).max())
        assert result['upgrade']['peak']<=1 and result['upgrade']['pixels']<100
        assert result['gradient']['pixels']>5000 and not changes('upgrade','gradient')[720:].any()
        assert result['card']['pixels']>5000 and not changes('red','green')[:1200].any()
        assert result['subtitle']['pixels']>500 and not changes('gradient','caption')[:1500].any()
        for f in (5,45,130):
            diff=changes('original-'+str(f),'moved-'+str(f))
            assert diff.sum()>1000 and not diff[:540].any()
            result['product-'+str(f)]=int(diff.sum())
        resources={f"sample{i}.png":swatch(i) for i in range(7)}
        jobs=[]
        for kind in ('receipt','host','proof','album','parts'):
            for case in (0,1):
                doc,source=sample(kind,case)
                node=first(doc)
                (stage.path/'scenes'/node["component"]).write_bytes(source[node["component"]])
                convert(stage,doc["scenes"][0],node)
                resources[node["component"]]=(stage.path/'scenes'/node["component"]).read_bytes()
                jobs.append(dict(project=deepcopy(doc),stillFrame=54))
                node["subObjectOverrides"]=dict(heading=dict(transformOverride=dict(dy=40)))
                jobs.append(dict(project=doc,stillFrame=54))
        rows=run_audit(jobs,resources)
        for i in range(0,len(rows),2):
            def top(r):
                return next(x["box"]["top"] for x in r["boxes"] if x.get("subObjectId")=="heading" and x.get("interactiveOnly"))
            assert abs(top(rows[i+1])-top(rows[i])-40)<.001
        result['polishVariants']=len(rows)//2
        (output/'pixels.json').write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=="__main__":
    root=Path(sys.argv[1])
    if "--pixels" in sys.argv:
        ws=Workspace(root)
        p=ws.open(ws.projects[0]["projectId"])
        pixel_checks(p,p.snapshot(),root/"evidence")
    else:
        verify(root)

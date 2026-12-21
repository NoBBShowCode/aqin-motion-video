"""Aqin 2.0 native portrait series. No dependency on a bridge pack or source movie."""
from base64 import b64encode
from pathlib import Path
from ..storage import canonical, sha

HOME = Path(__file__).parent
KEY = "07-A"
VERSION = "0.2.0-candidate"
TITLE = "商业解说 · 暗色立体品牌屋"
RULE = "先展示结构，再提出章节问题，最后回到基座。保留进场与强调动作，只调整阅读停留。"
STYLE = dict(colors=["#ed1015", "#125bd4", "#9a9a9a", "#13161b", "#ffffff"],
             brandPalette=dict(primary="#ed1015"), material=["红色折面", "蓝色烤漆", "磨砂浮雕", "石材"],
             fontPolicy=dict(mode="preferred", fallback="Noto Sans SC"),
             geometry=dict(width=1080, height=1920), engine="Three.js r147")
TRACKS = [
    dict(enter=15, x=[265,213,123,87.5,58,36,19,8.5,2,0], zoom=.04892),
    dict(enter=18, x=[264.5,212.5,164.5,122.5,87,58,35.5,19,8,2,0], zoom=.04991),
    dict(enter=15, x=[264,212,164,87,57.5,35,19,8,2,0], zoom=.04956),
    dict(enter=18, x=[264,212,164,122.5,87,58,35,19,8,2,0], zoom=.04955),
]
QUESTIONS = [("产品卖给谁？","需求是什么？"), ("体验怎么做？","价值在哪里？"),
             ("团队怎么管？","成本怎么算？"), ("谁来传播？","如何被记住？")]
NAMES = ["产品定位","消费体验","经营管理","品牌传播"]
TAGS = ["商业解说","品牌屋","暗色立体","三维","3D","Three.js","商业分析","章节","品牌分析"]
SPECS = {**{f"story-{i}": ("story",i) for i in (4,3,2)},
         **{f"house-{i}": ("house",i) for i in (4,3,2)},
         **{f"chapter-0{i}": ("chapter",i) for i in range(1,5)}}


def family(uid):
    return isinstance(uid,str) and uid.split(":")[0]==KEY


def text(key,label,val,limit):
    return dict(key=key,label=label,type="text",value=val,maxLength=limit)


def describe(sid):
    kind,n=SPECS[sid]
    title=(f"立体章节 0{n} · "+NAMES[n-1] if kind=="chapter" else
           f"{n} 柱品牌屋 · "+("完整解说" if kind=="story" else "结构总览"))
    fields=[dict(key=k,label=l,value=v,type="color") for (k,l),v in
            zip([("accent","屋顶与强调色"),("blue","立柱"),("stone","基座")],STYLE["colors"])]
    steps=[]
    def append(role,length,protect,number=0):
        first=steps[-1]["end"] if steps else 0
        steps.append(dict(kind=role,start=first,end=first+length,protect=protect,number=number))
    if kind!="chapter":
        fields.extend([text("brand","品牌或栏目","商业观察",8),text("headline","标题上行","品牌屋",5),
                       text("subhead","标题下行","模型",5),text("category","说明","从定位到经营",15),
                       text("position","屋顶标注","定位",5),
                       text("pillars","支柱标注",["双支柱","三大支柱","四大支柱"][n-2],5)])
        append("house",189,91)
    chapters=[n] if kind=="chapter" else range(1,n+1) if kind=="story" else []
    if kind=="chapter":
        fields.append(text("lines","标题行数（1 或 2）","2",1))
    for j in chapters:
        for i,q in enumerate(QUESTIONS[j-1]):
            fields.append(text(f"q{j}{i}",f"第 {j} 章 · 第 {i+1} 行",q,8))
        append("chapter",[159,184,191,180][j-1],65,j)
    if kind=="story":
        fields.append(text("foundation","基座标注","供应体系",5))
        append("return",180,78)
    return dict(id=sid,pack=KEY,title=title,kind=kind,count=n if kind!="chapter" else 1,
                width=1080,height=1920,layout="portrait",start=0,end=steps[-1]["end"],
                frameCount=steps[-1]["end"],params=fields,steps=steps)


def timing(u):
    fixed=[];holds=[]
    for s in u["steps"]:
        k=s["start"]+s["protect"]
        fixed.append(dict(startFrame=s["start"],endFrame=k))
        holds.append(dict(startFrame=k,endFrame=s["end"]))
    return dict(duration=u["end"],minFrames=sum(s["protect"]+40 for s in u["steps"]),
                maxFrames=480*len(u["steps"]),protectedMotionWindows=fixed,elasticHoldWindows=holds)


def search(add,layout,count,duration):
    if layout!="portrait":
        return
    from .proof import certified
    verified=certified()
    for sid in SPECS:
        u=describe(sid)
        t=timing(u)
        k="chapters" if u["kind"]=="chapter" else "pillars"
        capacity={k:dict(min=u["count"],max=u["count"])}
        reasons=[]
        if count is not None and count not in (u["count"],{k:u["count"]}):
            reasons.append("cardinality")
        if duration is not None and not t["minFrames"]<=duration<=t["maxFrames"]:
            reasons.append("duration")
        intents=["chapter-title","章节问题"] if k=="chapters" else ["concept-decomposition","支柱","定位","结构拆解"]
        if u["kind"]=="story":
            intents+=["完整解说","章节","总结"]
        uid=KEY+":"+sid
        add([KEY,"#"+KEY,uid,"#"+uid,TITLE,u["title"],*TAGS,*intents],packageId=KEY,unitId=uid,
            series=TITLE,title=u["title"],selection=VERSION,layout=layout,
            level="L1" if reasons else "L3" if sid in verified else "L2",
            mode="ai-adapted" if reasons else "direct-reuse",reasons=reasons,cardinality=capacity,
            duration=[t["minFrames"],t["maxFrames"]],minFollowingFrames=0,
            design=dict(intents=intents,requiredPhases=[s["kind"] for s in u["steps"]]),
            source="builtin",dependencies=dict(entry={},exit={},audio={},**t))


def factory():
    # The sandbox disallows global randomness. r147 allocates UUIDs even for
    # static geometry. Bind only its own RNG calls to a local repeatable stream.
    vendor=(HOME/"three.min.js").read_text(encoding="utf8")
    if vendor.count("Math.random()")!=21:
        raise ValueError("Unexpected Three.js build")
    return ("const THREE=(()=>{const exports={},module={exports};let seed=147;"
            "function nextSeed(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;}\n"
            + vendor.replace("Math.random()", "nextSeed()") + "\nreturn exports;})();\n"
            + (HOME/"model.js").read_text(encoding="utf8")
            + "\n\nconst chapterTracks="+canonical(TRACKS).decode()+";\n"
            + (HOME/"player.js").read_text(encoding="utf8"))


def lookup(uid,layout):
    from .proof import certified
    if not family(uid) or not uid.startswith(KEY+":") or uid.split(":",1)[1] not in SPECS or layout!="portrait":
        raise ValueError("Unsupported 07-A unit or orientation")
    u=describe(uid.split(":",1)[1])
    t=timing(u)
    code=factory()
    spec=dict(code=code,controller=(HOME.parent/"board/performance.js").read_text(encoding="utf8"),
              units=[u],focus=124,rule=RULE,titles=[u["title"]],tail=0,**t)
    digest=sha(canonical([u,STYLE,t,sha(code.encode()),sha((HOME/"component.mjs").read_bytes())]))
    return dict(style={**STYLE,"brandPalette":dict(STYLE["brandPalette"])},native=False,counts=[u["count"]],
                preview=True,player=spec,props={},notes=TITLE+"。竖屏全画面动效，视频口播使用原声，另叠字幕。示例文案请替换。",
                dependencies=dict(steps=u["steps"],**t),editable=u["params"],
                ref=dict(packageId=KEY,unitId=uid,title=u["title"],version=VERSION,
                         contentSha256=digest,capabilityLevel=certified().get(u["id"],{}).get("level","L2"),source="builtin"))


def covers(row):
    sid=row["unitId"].split(":")[-1]
    if sid not in SPECS:
        return []
    kind,n=SPECS[sid]
    names=([sid] if kind=="chapter" else [f"house-{n}"])
    if kind=="story":
        names.extend(["chapter-01","chapter-0"+str(n)])
    return [b64encode(path.read_bytes()).decode("ascii") for name in names
            if (path:=HOME/"covers"/(name+".jpg")).is_file()]

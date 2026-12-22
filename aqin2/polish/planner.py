"""Retain complete native shots, then score cutaways at actual narration boundaries."""
import re
from statistics import median

from . import KEY, UNITS, contract, pin
from .footage import Pool, TYPES, subject_in
from .proof import certified

EDGE=" \n，。！？：；、,.:;!?"
CAUTION=re.compile(r"不(?:是|到|能|一定|超过|代表|等于)|并非|没有|如果|假如|可能|未必|[?？]|预计|大约|不足|至少|至多")
PAIR=re.compile(r"(?:从|由)([^，。！？；,.?!]{2,9}?)(?:变成|转向|走向|到)([^，。！？；,.?!]{2,9})(?:[，。！？；,.?!]|$)")
CONTRAST=re.compile(r"([^，。！？；,.?!]{2,8}?)(?:相比|对比|与|和)([^，。！？；,.?!]{2,8}?)(?:之间|有什么区别|的区别|哪个|相比|对比)")
ATTENTION=re.compile(r"(?:盯着|关注|看重|关注的|看的是)(?:的)?(?:都)?(?:是)?([^，。！？；,.?!]{2,6}?)[，。？！,!?]?(?:很少|却|后来|而|现在).{0,12}?(?:重心放在|转向|忽略了)([^，。！？；,.?!]{2,6}?)(?:的身上|身上|[，。！？；,.?!]|$)")
FOCUS=re.compile(r"(?:[A-Za-z][A-Za-z0-9.+-]{1,20}(?![A-Za-z0-9])|[\d.]+(?:万元|元|万|%|％|家|人|小时|分钟|秒)|"
                 r"品牌名字|广告|订单|复购|信任|成交|买卖|定位|口碑|流量|产品|效率|操作|时间|用户|社群|"
                 r"反馈|设计|经验|需求|客户|分享|共创|功能|解决|价格|原因|方法|成本|体验|目标|结果|价值|选择|关键|记住|利润)")
STOP=re.compile(r"大家好|欢迎|我是|感谢|评论区|关注我|点赞|下期|再见")
ORDER=re.compile(r"订单|下单|砸单|成交|买卖|出单|复购|卖货")
MEMORY=re.compile(r"记住|记忆|品牌名|商标|标识|铭记")
TIME=re.compile(r"时间|耗时|省时|等待|时长|分钟|小时|倒计时")
GROUP=re.compile(r"社群|社区|群体|会员|用户群|粉丝群|用户反馈|收集意见|口碑")


def words(text):
    return [m.group() for m in FOCUS.finditer(text)]


def moment(transcript, row, word):
    """Exact token onset or sentence onset. Never manufacture word timestamps from SRT."""
    a,b=row["startFrame"],row["endFrame"]
    if word and row["text"].count(word)==1:
        sentence=""
        frames=[]
        for f,token in transcript.get("tokens",[]):
            if a<=f<b:
                sentence+=token
                frames.extend([f]*len(token))
        if sentence.count(word)==1:
            return frames[sentence.index(word)]
    return a


def group(lines, region):
    """Never cut inside a cue or detach a short qualifier from the next sentence."""
    lo,stop=region["first"],region["last"]
    a,z=region["startFrame"],region["endFrame"]
    for i in range(lo+1,stop+1):
        b=z if i==stop else lines[i]["startFrame"]
        if i<stop:
            if b-a<114 or z-b<90:
                continue
            t=lines[i-1]["text"]
            if (re.search("盯着|看的是|关注的",t) and re.search("重心放在|转向|忽略了",lines[i]["text"])
                    and lines[i]["endFrame"]-a<461):
                continue
            if (len(t.strip(EDGE))<5 or t.strip(EDGE).endswith(("因为","但是","以及","而且","并且","和","比如"))) and b-a<255:
                continue
            if b-a<172 and not re.search(r"[。？！!?]$",t) and not (a==0 and ORDER.search(t)) and lines[i]["startFrame"]-lines[i-1]["endFrame"]<24:
                continue
        yield dict(region,startFrame=a,endFrame=b,first=lo,last=i,text="".join(c["text"] for c in lines[lo:i]))
        a,lo=b,i


def safe_host(faces, a, b, ratio, wide):
    boxes=[r["box"] for r in faces if a<=r["frame"]<b and r["box"]]
    if not boxes or not .91<ratio<1.1:
        return None
    if any(x<.09 or y<.055 or X>.91 or Y>.59 for x,y,X,Y in boxes):
        return None
    cx,cy=(round(50*median([r[i]+r[i+2] for r in boxes])) for i in (0,1))
    return dict(cx=cx,cy=cy,zoom=0 if wide else 7)


def decide(shot, pool, transcript, faces, ratio, wide, previous, ready):
    a,b=shot["startFrame"],shot["endFrame"]
    n=b-a
    if not 72<=n<=480:
        return None
    rows=transcript["lines"][shot["first"]:shot["last"]]
    text=shot["text"].strip(EDGE)
    if not text or STOP.search(text) or CAUTION.search(text):
        return None
    context="".join(x["text"] for x in transcript["lines"][max(0,shot["first"]-1):shot["first"]])
    if context and context[-1] not in "。！？!?" and CAUTION.search(context):
        return None
    first=rows[0]["text"].strip(EDGE)
    tokens=words(text)
    focus=tokens[-1] if tokens else ""
    heading=first if 2<=len(first)<=18 else (focus or "")
    options=[]
    def candidate(kind,ids=(),label=heading,keyword=focus,**extra):
        if kind not in ready or kind==previous or not label or len(label)>18:
            return
        if shot["kind"]=="quote" and not ids:
            return
        if len(set(ids))!=len(ids):
            return
        props=dict(heading=label,**extra)
        if keyword and keyword not in label and len(keyword)<=10 and "after" not in props:
            props["after"]=keyword
        if len(label)>14 and n<100:
            return
        endword=props.get("after")
        row=next((r for r in rows if endword and endword in r["text"]),rows[-1])
        at=moment(transcript,row,endword)-a
        props["beat"]=min(n-19,max(14,at if at>=14 else min(n//2,54)))
        options.append((kind,ids,props))
    def find(*roles):
        return pool.rank(text,n,roles)
    product=find("product")
    event=find("event")
    design=find("design")
    if pair:=PAIR.search(text) or CONTRAST.search(text) or ATTENTION.search(text):
        left,right=pair[1].strip(),pair[2].strip()
        if left and right and left!=right and not any(re.search(r"\d|[一二三四五六七八九十]个",x) for x in (left,right)):
            ids=[pool.rank(text,n,term=term) for term in (left,right)]
            picks=[x[0] for x in ids if x]
            if len(set(picks))!=2:
                picks=[]
            candidate("path" if PAIR.search(text) else "focus",picks,"变化路径" if PAIR.search(text) else "对比",
                      before=left,after=right)
    if ORDER.search(text):
        closing=rows[-1]["text"].strip(EDGE)
        candidate("receipt",product[:1],heading,closing if len(rows)>1 and len(closing)<=10 else ORDER.search(text).group())
    if TYPES["part"].search(text) or re.search("效率工具|产品定位|功能细节",text):
        parts=find("part")
        if parts or product:
            detail=next((r["text"].strip(EDGE) for r in rows if re.search("效率工具|产品定位|功能细节",r["text"])),heading)
            candidate("parts",(parts or product[:1])[:5],detail if len(detail)<=18 else heading)
    if TYPES["design"].search(text) and design:
        other=[i for i in product if i!=design[0]]
        design_word=TYPES["design"].search(text).group()
        design_title=next((r["text"].strip(EDGE) for r in rows if design_word in r["text"]),heading)
        candidate("sketch",design[:1]+other[:1],design_title if len(design_title)<=18 else heading,design_word)
    if clock:=TIME.search(text):
        timing=next((r["text"].strip(EDGE) for r in rows if TIME.search(r["text"])),heading)
        candidate("clock",find("operation")[:1],timing if len(timing)<=18 else heading,clock.group())
    if TYPES["camera"].search(text):
        camera_word=TYPES["camera"].search(text).group()
        candidate("camera",find("camera")[:1],keyword=camera_word)
    if GROUP.search(text):
        group_word=GROUP.search(text).group()
        candidate("badge",event[:3],group_word,heading if len(heading)<=10 else focus)
    if TYPES["event"].search(text) and len(event)>=2:
        candidate("album",event[:6])
    if memory:=MEMORY.search(text):
        word="品牌名字" if "品牌名字" in text else memory.group()
        candidate("recall",find("brand")[:1],"记住" if word!="记住" else heading,word)
    if TYPES["operation"].search(text):
        hits=find("operation")
        if hits:
            candidate("proof",hits[:1])
    if product and (TYPES["product"].search(text) or (pool.subject and subject_in(pool.subject,text))):
        name=pool.subject if pool.subject and subject_in(pool.subject,text) and len(pool.subject)<=18 else heading
        candidate("proof",product[:1],name)
    if (hits:=find()):
        candidate("proof",hits[:1])
    if (a==0 or tokens) and (view:=safe_host(faces,a,b,ratio,wide)):
        if len(tokens)>=2 and tokens[0]!=tokens[-1]:
            candidate("host",label=tokens[0],keyword=tokens[-1],**view)
        elif tokens and len(tokens[0])<=10:
            candidate("host",label=tokens[0],**view)
        else:
            candidate("host",**view)
    if not options:
        return None
    kind,ids,props=options[0]
    return dict(shot,kind="polish",unitId=KEY+":"+kind,effect=kind,params=props,slots=pool.bind(ids),
                reason=UNITS[kind][0]+" · "+props["heading"])


def plan(project,options,uploads,transcript,regions,faces,layout,sw,sh,*,script=None):
    ready=certified()
    wide=layout=="landscape"
    lines=transcript["lines"]
    pool=Pool(project,options,uploads,"".join(x["text"] for x in lines))
    if options.get("cinema") is True:
        from .direction import Index
        pool.lens=Index(pool)
    shots=[]
    ratio=(sw/sh)/(16/9 if wide else 9/16)
    for region in regions:
        if region["kind"] not in ("presenter","quote"):
            shots.append(region)
            continue
        for shot in ([region] if region["kind"]=="quote" else group(lines,region)):
            prev=shots[-1] if shots else {}
            chosen=decide(shot,pool,transcript,faces,ratio,wide,prev.get("effect"),ready)
            if chosen:
                if prev.get("effect") in ("clock","receipt","path"):
                    from .crew import join_cut
                    join_cut(prev,chosen,True,pool.assets)
                shots.append(chosen)
            elif shot["kind"]=="presenter" and prev.get("kind")=="presenter":
                prev.update(last=shot["last"],endFrame=shot["endFrame"],text=prev["text"]+shot["text"])
            else:
                shots.append(shot)
    for shot in shots:
        samples=[r for r in faces if shot["startFrame"]<=r["frame"]<shot["endFrame"]]
        shot.update(samples=len(samples),faces=sum(bool(r["box"]) for r in samples))
    if hasattr(pool,"lens"):
        from .crew import compose
        compose(pool.lens,shots,layout,script if script is not None else lines)
    return shots,pool,ready


def attach(project,shot,scene,layout,proofs,events,index,*,timeline):
    kind=shot["effect"]
    node,ref=pin(project,shot,layout,proofs[kind])
    scene.update(productionMode="direct-reuse",designRefs=[ref])
    scene["nodes"].append(node)
    scene["supportingRefs"]["polish.props"]=scene["ownershipRefs"]
    spec=contract(kind)
    cues=[("land",node["props"]["beat"],spec["land"],.20)]
    if kind!="host":
        cues.insert(0,("entry",0,"whoosh" if shot.get("enterWipe") else spec["entry"],.14))
    for j,(name,offset,sound,gain) in enumerate(cues):
        cue="polish-"+name
        # Shot positions are on the edited clock. Store the corresponding source anchor.
        source_frame=timeline.convert(shot["startFrame"]+offset,inverse=True)
        scene["anchors"].append(dict(cueId=cue,clock="narration-source",frame=source_frame))
        events.append(dict(eventId=scene["sceneId"]+"-"+cue,boundSceneId=scene["sceneId"],
                           boundTrackAnchor=cue,soundId=sound,gain=gain,generatorSeed=2700+index*3+j,
                           preserveTailAcrossCut=True))
    return ref


def mark(sub, transcript=None, row=None):
    """Edit-safe marker, returned separately so the original text stays accessible."""
    text=sub["text"]
    words_here=words(text)
    if not words_here or CAUTION.search(text) or "\n" in text:
        return None
    word=max(words_here,key=len)
    if text.count(word)!=1:
        return None
    a,b=sub["inFrame"],sub["outFrame"]
    start=a+(moment(transcript,row,word)-row["startFrame"] if transcript and row else 0)
    if b-start<12:
        return None
    width=lambda s: sum(.57 if ch.isascii() else 1 for ch in s)*sub["fontSize"]
    if width(text)>sub["width"]-10:
        return None
    length=round(width(word))+6
    x=round(sub["x"]+(sub["width"]-width(text))/2+width(text.partition(word)[0])-3)
    return dict(nodeId="mark-"+sub["nodeId"],type="group",semanticRole="background-decor",
                x=x,y=round(sub["y"]+sub["height"]/2+sub["fontSize"]*.61),height=max(4,round(sub["fontSize"]*.13)),
                width=length,fill="#ED1533",borderRadius="4px",inFrame=start,outFrame=b,
                tracks=dict(width=[dict(frame=start,value=1),dict(frame=start+10,value=length)]))

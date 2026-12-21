"""Evidence-driven, frame-indexed edit decisions for one talking-head recording."""
import re
from . import brandhouse
from .commerce.match import choose as commercial_shot
from .commerce.proof import certified as commercial_proofs
from .reuse import pin

NUM = {"两":2,"二":2,"三":3,"四":4,"一":1,"1":1,"2":2,"3":3,"4":4}
STRUCTURE = re.compile(r"(?<![\d第零一二三四五六七八九十百千万])([两二三四234])(?:个|大|根|条|种|项|步|点|类|组|块|层)?(支柱|柱子|阶段|要点|步骤|方法|原则|关键|原因|维度|策略|方面|问题|部分|环节|核心|模块|因素|建议|方向|重点|条件|层次|技巧|类别|方案|误区|变化|件事|大类|类|步|点)(?!钟|半|多|[零一二三四五六七八九十\d])")
ORDINAL = re.compile(r"^(?:接下来|然后|我们看|再看|那|这)?第([一二三四1234])(?:道坎|道关|个|根|大|条|步|点|章|部分|阶段|项|种|[，、。:：])")
METRIC = re.compile(r"(?<![\d.])(?:百分之)?(?:\d+(?:\.\d+)?|[一二三四五六七八九十百千万]+)(?:[%％万亿]?(?:到|至|[-~—])\d+(?:\.\d+)?)?(?:平方米|平方|公里|小时|分钟|万元|亿元|万人|万家|个月|天|元|家|倍|%|％|万|亿|公斤|千克|秒|㎡|GB|MB|km)")
RISK = re.compile(r"不是|并非|没有|不一定|不到|不超过|不能|如果|假如|可能|也许|别以为|低于|超过|至少|最多|约|大概|将近|接近|大于|小于|预算|预计|左右|以下|以上|[?？]")
DIRECT = re.compile(r"大家好|我觉得|我认为|我自己|评论区|关注我|下期|再见|不知道大家|欢迎|谢谢")
TAKEAWAY = re.compile(r"^(?:所以|总之|结论是|换句话说|记住|重点是|关键是|真正的|核心是|一句话|也就是说|结果是)")
EDGE = " ，。；！？!?,;：:、…"


def classify(text):
    t = text.strip(EDGE)
    if DIRECT.search(t) or RISK.search(text) or re.search(r"负(?:百分之|数|\d)|(?<![\d%％])[-−]\s*(?:百分之|\d)",t):
        return None
    if m:=STRUCTURE.search(t):
        return "house",NUM[m[1]],m.group(),m[2]
    if m:=re.search(r"(?<![第零一二三四五六七八九十百千万\d])([两二三四234])道(坎|关)(?!系)",t):
        return "house",NUM[m[1]],m.group(),m[2]
    if m:=ORDINAL.search(t):
        topic = re.sub(r"^(?:柱子|原因|问题|原则|方法|就是|是|[，、：: ])+","",t[m.end():])
        if 2<=len(topic)<=16 and not topic.startswith("不"):
            return "chapter",NUM[m[1]],topic,""
    if m:=re.search(r"(\d+)个?(?:到|至)(\d+)个",t):
        if not re.search("不|没|少于|近|仅|才有",t[:m.start()]):
            return "metric",0,m[1]+"到"+m[2]+"个",""
    if m:=METRIC.search(t):
        if len(m.group())<=14 and not METRIC.search(t,m.end()) and not re.search("不|没|少于|近|仅|才有",t[:m.start()]):
            return "metric",0,m.group(),""
    if TAKEAWAY.search(t) and 5<=len(t)<=18:
        return "quote",0,t,""
    return None


def cut(lines,frames,layout,faces=()):
    # Keep contiguous source time. Build an insert only if enough complete speech
    # fits the action plus its reading hold. Never splice an atomic animation.
    regions=[]
    commercial=commercial_proofs() if layout=="portrait" else {}
    used=0
    def section(a,b,lo,hi,mode,why,**props):
        if hi<=lo:
            return
        shots=[s for s in faces if a<=s["frame"]<b]
        hits=[s for s in shots if s["box"]]
        regions.append(dict(startFrame=a,endFrame=b,first=lo,last=hi,kind=mode,reason=why,
                         faces=len(hits),samples=len(shots),text="".join(x["text"] for x in lines[lo:hi]),**props))
    def keep(i,j,a,b):
        if i==j:
            return
        why="保留开场与说话人表情" if i==0 else "保留收尾和交流感" if j==len(lines) else "保留叙述语气和上下文"
        if not any(a<=s["frame"]<b and s["box"] for s in faces):
            why="保留原始画面，采样未检出正脸"
        section(a,b,i,j,"presenter",why)
    anchor=0
    for i,row in enumerate(lines):
        pair=bool(regions and regions[-1]["kind"]=="chapter" and i==used)
        if i<used:
            continue
        if (i>used or pair) and row["startFrame"]-anchor>=min(100,frames*.18):
            pick=commercial_shot(lines,i,frames,commercial)
            if pick:
                props,j,b=pick
                a=row["startFrame"]
                keep(used,i,anchor,a)
                section(a,b,i,j,"commerce",props.pop("reason"),**props)
                used,anchor=j,b
                continue
        if (i<=used and not pair) or i>=len(lines)-1:
            continue
        match=classify(row["text"])
        linked=False
        if (not match and ORDINAL.search(row["text"]) and i+2<len(lines)
                and row["text"].rstrip("，。 ").endswith(("是","为","：","道坎","道关"))):
            match=classify(row["text"].rstrip("，。 ")+lines[i+1]["text"])
            linked=bool(match and match[0]=="chapter")
        if not match:
            continue
        kind,n,focus,topic=match
        if pair and kind!="metric":
            continue
        if i and re.search("如果|不超过|不是|不到|并非|可能|大约|至少|超过|最多|只有$",lines[i-1]["text"].rstrip("，,")) and kind=="metric":
            continue
        a=row["startFrame"]
        if not pair and a-anchor<min(100,frames*.18):
            continue
        if kind in ("chapter","house") and layout=="landscape":
            kind="quote"
            focus=row["text"].strip(EDGE)
        sid={"house":"house-"+str(n),"chapter":"chapter-0"+str(n)}.get(kind)
        minimum=brandhouse.timing(brandhouse.describe(sid))["minFrames"] if sid else 85
        j=i+(2 if linked else 1)
        while (j<len(lines)-1 and lines[j]["startFrame"]-a<minimum and
               not commercial_shot(lines,j,frames,commercial) and
               not classify(lines[j]["text"]) and not DIRECT.search(lines[j]["text"])):
            j+=1
        b=lines[j]["startFrame"]
        if (kind=="metric" and j+1<len(lines) and b-a<300 and
                re.match(r"^(精选的|每|分别|其中|约为)",lines[j]["text"])):
            j+=1
            b=lines[j]["startFrame"]
        if b-a<minimum or b-a>480 or frames-b<50 or b-lines[j-1]["endFrame"]>35:
            continue
        # A long silence, a negative or a number without enough context stays on camera.
        if any(RISK.search(line["text"]) for line in lines[i+1:j]):
            continue
        keep(used,i,anchor,a)
        why={"house":f"明确列举 {n} 项，使用等量支柱","chapter":f"第 {n} 项，使用对应立体章节",
             "metric":"数值和单位一起强调，原声连续","quote":"提炼原句中的结论"}[kind]
        section(a,b,i,j,kind,why,focus=focus,topic=topic,number=n,unitId=("07-A:"+sid if sid else kind))
        used=j
        anchor=b
    keep(used,len(lines),anchor,frames)
    return regions


def bind_commerce(p,shot):
    from . import commerce
    design=commerce.lookup(shot["unitId"],"portrait")
    scene=design["player"]
    duration=shot["endFrame"]-shot["startFrame"]
    if design["ref"]["capabilityLevel"]!="L3" or not scene["minFrames"]<=duration<=scene["maxFrames"]:
        raise ValueError("07-B 未通过本次复用检查")
    expected={"heading","items"}
    if scene["units"][0]["id"]=="identity":
        expected.update(("accent","blue"))
    if set(shot["params"])!=expected:
        raise ValueError("自动复用必须替换全部演示文案")
    node=pin(p,scene,shot["params"])
    unit=scene["units"][0]
    if len(commerce.validate(unit))!=shot["number"]:
        raise ValueError("07-B 条目数与口播不一致")
    if unit["id"]=="quote":
        node["motionBindings"]=[dict(type="presenter-window",assetId="voice")]
    ref=dict(design["ref"],layout="portrait",chain=[unit["id"]],sample=False,tailFrames=0)
    return node,ref,{k:scene[k] for k in ("protectedMotionWindows","elasticHoldWindows")}


def bind_3d(p, shot):
    n=shot["number"]
    design=brandhouse.lookup(shot["unitId"],"portrait")
    scene=design["player"]
    focus=shot["focus"]
    if shot["kind"]=="chapter":
        mid=(len(focus)+1)//2 if len(focus)>5 else len(focus)
        edits={"lines":"2" if mid<len(focus) else "1",f"q{n}0":focus[:mid],f"q{n}1":focus[mid:] or " "}
        if edits["lines"]=="1":
            edits[f"q{n}1"]=focus
    else:
        topic=shot["topic"]
        edits=dict(brand="结构拆解",headline=focus[:-len(topic)] or str(n),subhead=topic,
                   category=focus,position=topic,pillars=f"{n} 项")
    node=pin(p,scene,edits)
    ref=dict(design["ref"],layout="portrait",chain=[scene["units"][0]["id"]],sample=False,tailFrames=0)
    return node,ref,{k:scene[k] for k in ("protectedMotionWindows","elasticHoldWindows")}


def keyframes(*items):
    return [dict(frame=f,value=v) for f,v in items]


def graphic(shot,w,h,index):
    """Native Layer A typography. The value, units and all keyframes stay editable."""
    metric=shot["kind"]=="metric"
    portrait=h>w
    ink="#F6F6F4"
    red="#F13835"
    nodes=[]
    def block(key,kind,x,y,width,height,**opts):
        role={"text":"foreground-text","group":"background-decor"}[kind]
        nodes.append(dict(nodeId=key,type=kind,semanticRole=role,x=round(x),y=round(y),
                          width=round(width),height=round(height),**opts))
    def label(key,txt,x,y,width,size,color,delay):
        block(key,"text",x,y,width,size*1.48,text=txt,fontSize=size,fontWeight=800,align="left",color=color,
            tracks=dict(y=keyframes((delay,y+36),(delay+12,y+4),(delay+20,y)),
                        opacity=keyframes((delay,0),(delay+9,1))))
    left=round(w*.085)
    edge=w-left*2
    top=round(h*(.21 if portrait else .18))
    block("ink","group",0,0,w,h,fill="#111318")
    block("strip","group",left,top-46,edge,2,fill="#44474C")
    block("accent","group",left,top-49,150,8,fill=red,tracks=dict(width=keyframes((0,1),(18,150))))
    label("section",("关键数据" if metric else "一句话") + f"   /   {index:02}",left,top,edge,38,red,0)
    focus=shot["focus"]
    if metric:
        numeric=re.match(r"[\d.到至~—%-]+",focus)
        value=numeric[0] if numeric else focus
        unit=focus[len(value):]
        if re.search(r"\d到\d|\d至\d",value):
            value=re.sub("[到至]","–",value)
        size=min(248,int(edge/(sum(.62 if t.isascii() else 1 for t in value)+.22)))
        label("value",value,left,top+84,edge,size,ink,4)
        if unit:
            label("unit",unit,left,top+94+int(size*1.48),edge,74,"#B4BDCA",11)
        amount=re.fullmatch(r"(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)",value)
        if portrait and amount and 0<float(amount[1])<float(amount[2]):
            ratio=float(amount[1])/float(amount[2])
            # Two linear scales share a zero, without implying a time series.
            for i,num in enumerate(amount.groups()):
                y=1150+140*i
                length=round((edge-235)*(ratio if i==0 else 1))
                delay=16+5*i
                block("rail"+str(i),"group",left,y,edge-235,38,fill="#282E38")
                block("measure"+str(i),"group",left,y,length,38,fill="#2063DC" if i==0 else red,
                      tracks=dict(width=keyframes((delay,1),(delay+19,max(1,length*.94)),(delay+28,length))))
                label("endpoint"+str(i),num,w-left-179,y-19,186,min(50,245//len(num)),ink,delay)
    else:
        mid=(len(focus)+1)//2
        size=min(128,int(edge/(mid+.4)))
        for k,part in enumerate([focus[:mid],focus[mid:]]):
            if part:
                label("line"+str(k),part,left,top+92+int(k*size*1.5),edge,size,ink if k==0 else red,4+k*6)
    return nodes

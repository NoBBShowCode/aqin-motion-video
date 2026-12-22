"""Compile only reviewed, catalog-pinned sources. No imported code enters the compiler."""
import base64
import re
from pathlib import Path

from .core import ROOT
from .packages import clean
from .storage import canonical

BOARD = Path(__file__).with_name("board")

# Public replacement copy for scenes lacking an inputExample in their frozen manifest.
EDITORIAL = {
    "recap-to-evidence-to-incident": ["上次的\n读书实验","笔记本","阅读手记 · 示意","试着留下一条线索","更多发现","读书记录 · 示意","整理练习 · 示意","翻开旧笔记","忘了出处","重读一遍","这次记上页码。"],
    "transfer-and-consequence": ["把书借给朋友","收获一份书单","阅读的回响","图书","朋友","新书单","叮","一起读","一起想","阅读交换 · 示意"],
    "claim-to-evolving-timeline": ["读得快","就记得牢？","读书进度 · 示意","每天留一点记录","想法在增长","试着再次打开","阅读","摘录","回顾","本周目标"],
    "simplify-and-interrupt": ["先定阅读目标","阅读计划 · 示意","每天读十页","每段写一条笔记","给每章画思维导图","找更多延伸阅读","读完这一章\n留下一个问题","一个小目标","分成四步","翻阅","圈画","整理","复述","查资料","看消息","换书单","阅读的节奏断了"],
    "evidence-to-handbook": ["翻开\n读书手记","从一页笔记开始","Notes","记下阅读过程","阅读记录","界面示意","记下原句","标注出处","做成索引","NOTES","原句 · 来源 · 想法","原句","出处","感想","下次阅读","留给未来的自己"],
    "animated-contents": ["一本书的六种读法","阅读索引 · 示意","精读","快读","听读","对读","复读","分享","阅读","示意页面","手记"],
    "closing-with-invitation": ["一起读一本书","共读手记","阅读小组","选一本书","记下想法","交换笔记","欢迎加入共读","阅读分享","手记","下次再见"],
    "basic-keyword": ["共读","同一本书，可以有不同的答案。"],
    "basic-points": ["三种读法","先浏览目录","再圈出原句","最后写下感想"],
    "basic-summary": ["留下线索","为下一次翻开这本书，留一个问题。"],
}
SHOWCASE = {
    "s01":["创作练习","记录中"],
    "s02":["02 · 多屏对照示意", *["组合 "+x for x in "ABCDEFGH"],"入门","进阶","基础","扩展","组合 I"],
    "s03":["03 · 审阅示意","入选样本","看见","差异","画面示意","首选","完成"],
    "s04":["作品陈列 · 示意","项 · 画面示意","场景练习"],
    "s05":["体验分享","讲述者","画面编辑器","回放","工作观察","画面方案","编辑器"],
    "s06":["起点","工作台","设计","手记","作者资料 · 示意"],
    "s07":["半天","两天","一小时","留出阅读时间"],
    "s08":["设计","手记","内容创作 · 示意","还在手动整理吗"],
    "s09":["画面工具","设计","手记","先展示问题，再把观察到的细节并排放在一起。"],
    "independent-artifact-review":["作品回看","作品示意","检查清单","画面是否清楚","标题是否可读","动作是否连贯","记录本次观察"],
}
SERIES = {
    "01-A": ("#2462EA","从主张进入三项证据，再归纳方法。让每个标题在动作完成后留出阅读时间。"),
    "01-B": ("#2462EA","让同一个容器承接要点、展示过程，再把三个步骤收回盒子。"),
    "01-C": ("#2462EA","把需要比较的内容摆在同一个舞台。用前后距离突出正在讲的对象。"),
    "01-D": ("#2462EA","用标题、页码和留白建立阅读顺序。保留跨页物件的身份，先看材料再下结论。"),
    "01-E": ("#2462EA","让关键词跟着重音出现。每次冲击只强调一层意思，落稳后再切到下一句。"),
    "02-A": ("#159C84","把表面矛盾放到纸面天平两端，先比较轻重，再展开可执行的步骤。"),
    "02-B": ("#1C9A82","从散开的纸片到聚拢的网络。保留纸片来源，让每一项都能追溯到交付物。"),
    "03-A": ("#6D9BFF","先交代多屏之间的关系，再将选中的成果推近。比较结论要有可以回看的依据。"),
    "04-A": ("#7CC8FF","用轨迹把输入、执行者和结果连起来。每次状态切换对应一次明确的操作。"),
    "05-A": ("#FF8A1F","角色先准备，再交接。让同一件物品留在画面里，给接收与确认动作留足时间。"),
    "06-A": ("#E8231E","让竖屏大字承担叙述，配合划线、回声和色块揭示结论。优先用短句。"),
}
LABELS = {"claim":"主张","question":"问题","keyword":"关键词","entry":"引入","focus":"焦点",
          "result":"结果","title":"标题","concept":"概念","answer":"答案","conclusion":"结论",
          "heading":"标题","explanation":"说明","context":"背景","response":"回应","chapter":"章节"}


def demo_copy(key, scene):
    from .legacy import adaptation
    sid=scene["id"]
    if scene.get("inputExample"):
        values=adaptation.expand_inputs(scene,dict(inputs=scene["inputExample"],cues={},slots={}))["slots"]
    elif key=="01-D":
        slots=[s for s in scene["slots"] if s.get("mustChange")]
        copy=EDITORIAL[sid]
        if len(slots)>len(copy):
            copy=copy+["阅读分享","Aqin","阅读手记"]
        values=dict(zip([s["id"] for s in slots],copy,strict=True))
    elif key=="03-A":
        ids=[s["id"] for s in scene["slots"] if s.get("mustChange")]
        values=dict(zip(ids,SHOWCASE[sid],strict=True))
        values.update(token_ceiling=1200,unit_cost_rate=.01,counter_alert_threshold=950,review_minutes=5,
                      account_days=14,account_hours=8,account_followers=30,account_income=0,growth_factor=2)
    else:
        raise ValueError("no reviewed demo copy for "+sid)
    if key=="01-B" and sid=="decompose-and-consolidate":
        values["text-07"]="阅读手记 · 示意"
    return values


def compile_unit(key, sc, block, index, overrides):
    """Review text spans via the existing 1.0 binder, then create typed slots, never eval."""
    from .legacy import bind_authored_block
    values=demo_copy(key,sc)
    fields,markers=[],{}
    for i,s in enumerate(sc["slots"]):
        if s["type"] not in ("text","dynamicText"):
            continue
        field=s["id"]
        text=values.get(field,s["sourceText"])
        if field not in values or text==s.get("sourceText"):
            if s.get("mustChange"):
                text="序章" if text=="01" else "示意"
                values[field]=text
            else:
                values.pop(field,None)
        if key=="03-A" and field not in values and s.get("inputPath") not in ("claim.subject","claim.destination","timeline.subject","before.subject"):
            continue
        name=s.get("inputPath",field)
        if field in overrides:
            prop,label,limit=overrides[field]
        elif key=="01-B":
            continue
        else:
            if name in ("chapterCount","brandLabel","presenterLabel","chapterTitle") or not text.strip():
                continue
            prop=f"u{index+1}p{i+1}"
            label=s.get("label") or LABELS.get(name) or text[:15]
            limit=s["maxChars"]
        text=clean(text.replace("<br>"," ").replace("//","").replace(" / "," · ").strip())[:limit]
        if not text or "\n" in text:
            continue
        mark=f"AQINFIELD{prop}END"
        values[field]=mark
        markers[mark]=prop
        fields.append(dict(key=prop,label=clean(label.replace("//","").strip()) or "文案",type="text",
                           value=text,maxLength=limit,slot=field,inputPath=name))
    if not fields:
        raise ValueError("missing editable copy: "+sc["id"])
    body,numbers=bind_authored_block(block,sc,values,sc["id"])
    # This authored slot lists two identical "0%" spans. One is the end of
    # a 50% CSS radius, only the displayed result is an editable number.
    if key=="06-A" and sc["id"]=="steps-to-uniformity":
        body=body.replace("border-radius:5AQINFIELDu2p11END;","border-radius:50%;")
    for marker,name in markers.items():
        body=re.sub(r"""(['"\x60])"""+marker+r"\1", 'aText("'+name+'")',body)
    return body,fields,numbers


def source_blocks(entry):
    from .legacy import scene_parts
    m,p=entry["manifest"],entry["path"]
    if m.get("sourceFormat")=="authored-unit/1":
        return "",{s["id"]:(p/s["sourceCodeFile"]).read_text(encoding="utf-8") for s in m["scenes"]}
    pre,blocks=scene_parts((p/"scenes.js").read_text(encoding="utf-8"))
    return pre,dict(zip((s["id"] for s in m["scenes"]),blocks,strict=True))


def public_art(key):
    public=ROOT/"examples"
    images=dict(presenter=BOARD/"presenter.svg",example=public/"portrait-catalog/evidence.svg",
                noise=public/"portrait-catalog/noise.svg")
    if key=="01-B":
        images["example"]=BOARD/"example.svg"
    for name in ("giver","receiver","notebook"):
        images[name]=public/f"vivid-sticker-preview/{name}.svg"
    return {k:"data:image/svg+xml;base64,"+base64.b64encode(v.read_bytes()).decode() for k,v in images.items()}


def factory(entry,layout,variants,overrides):
    key,p,m=entry["styleId"],entry["path"],entry["manifest"]
    def read(name):
        if name not in m["files"]:
            raise ValueError("missing frozen dependency "+name)
        return (p/name).read_text(encoding="utf-8")
    cfg=m.get("layouts",{}).get(layout,{})
    pre,blocks=source_blocks(entry)
    lib=read("lib.js")+"\n"+pre
    lib=lib.replace("AduNext&nbsp;", "Aqin&nbsp;").replace("// on air · 阿杜","主讲示意")
    lib=lib.replace("tc(t);","tc(window.PACK_OUTPUT_TIME);")
    lib=lib.replace("function raceAt(e, t, o = 1) {", "function raceAt(e, t, o = 1) { t=window.PACK_OUTPUT_TIME;")
    runtime="\n".join(read(n) for n in m.get("runtimeFiles",[]) if "font" not in n.lower())
    adapter=read(cfg["runtime"]) if cfg.get("runtime") else ""
    if key=="03-A" and not adapter and "showcase-layout.js" in m['files']:
        adapter=read("showcase-layout.js")
    if key=="01-B" and layout=="portrait":
        anchor="let k=sp.k,map=(x,y)=>native(x,y);"
        if adapter.count(anchor)!=1:
            raise ValueError("portrait layout requires review")
        adapter=adapter.replace(anchor,anchor+"""
  if(sceneId==='claim-into-container' && ![142,150,151].includes(e._x)
     && e._y!==660 && e._y!==145 && e._y!==148){
    map=(x,y)=>[native(x,y)[0],660+(y-sp.y0)*sp.sx];
    if(b?.tagName==='SVG'){wrap(e,map,sp.sx);continue;}
  }
""").replace("if(width>1350)", "if(e._x===1090)k=.64; if(width>1350)")
    css=read("style.css")+"\n"+(read(cfg["stylesheet"]) if cfg.get("stylesheet") else "")
    css=re.sub(r"@font-face\s*\{[^}]*\}","",css,flags=re.I).replace(":root",":host")
    css=re.sub(r"html\s*,\s*body\b|(?<![.\w-])body(?=\s*\{)", "#stage",css)
    css+="\n.gridD{will-change:transform}#stage{font-size:16px;font-weight:400;line-height:normal;display:block;text-align:left;white-space:normal}"
    units,info=[],[]
    pos=0
    colors=SERIES[key][0]
    for v in variants:
        sid=v["sceneId"]
        i,scene=next((i,s) for i,s in enumerate(m["scenes"]) if s["id"]==sid)
        body,params,numbers=compile_unit(key,scene,blocks[sid],i,overrides.get(sid,{}))
        params.append(dict(key="accent",label="强调色",type="color",value=colors))
        # Replace exact colour literals only. Shorthand, alpha and CSS composites keep their source values.
        body=re.sub(r"""(['"])"""+colors+r"\1", "accent",body,flags=re.I)
        body=re.sub(colors+r"\b","var(--accent)",body,flags=re.I)
        if key=="01-B":
            body=re.sub(r"#(?:78a2ff|6d9bff)\b","var(--tint)",body,flags=re.I)
        units.append('case '+canonical(sid).decode()+':{\n'+body+'\nbreak;\n}')
        info.append(dict(id=sid,width=cfg.get("width",1920),height=cfg.get("height",1080),layout=layout,
                         pack=m["id"],source=scene["source"],frameCount=v["sourceFrames"],params=params,
                         start=pos,end=pos+v["sourceFrames"],numbers=numbers,
                         wall=any(s["type"]=="wall-sprites" for s in scene["slots"])))
        pos+=v["sourceFrames"]
    images=public_art(key)
    css=re.sub(r"url\([^)]*noise[^)]*\)",'url('+images['noise']+')',css)
    css=re.sub(re.escape(colors)+r"\b","var(--accent)",css,flags=re.I)
    code=(BOARD/"player.js").read_text(encoding="utf-8")
    for marker,content in {"__PICTURES__":canonical(images).decode(),"__STYLESHEET__":canonical(css).decode(),
        "/*LIB*/":lib,"/*RUNTIME*/":runtime,"/*UNITS*/":"switch(id){\n"+"\n".join(units)+"\n}",
        "/*CLOCK*/":(ROOT/"scripts/macro_runtime.js").read_text(encoding="utf-8"),
        "/*LAYOUT*/":adapter}.items():
        code=code.replace(marker,content)
    code=code.replace("url(assets/noise.png)","url("+images["noise"]+")")
    code=re.sub(r"url\(sc/wall/[^;]*?\.jpg\)","url("+images["example"]+")",code)
    code=code.replace("im.src=s;","im.src=media(s);")
    code=re.sub(r"url\(assets/f_\d+\.jpg\)","url("+images["example"]+")",code)
    code=re.sub(r"(?<![.\w])MACRO_OUTPUT_T\b(?!:)","window.MACRO_OUTPUT_T",code)
    code=code.replace("await renderAt(0)","await window.renderAt(0)")
    code=code.replace("await imgWait()","await window.imgWait()")
    return code,info

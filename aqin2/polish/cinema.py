"""Additional original portrait direction, isolated from certified 07-P modules."""
from pathlib import Path
from ..storage import canonical,sha

MODULE=Path(__file__).with_suffix(".mjs")
NAMES={"k":"栏目","a":"主标题","b":"第二项","c":"强调语","accent":"强调色","blue":"辅助色",
       "beat":"重音帧","zoom":"推进百分比","cx":"水平焦点","cy":"垂直焦点","scrim":"字幕底部加深百分比",
       "travel":"分层运镜幅度（%）","pressure":"印章力度（%）","spread":"展开幅度（%）"}
TITLES={"order":"订单与实物","host":"真人运镜","memory":"品牌胶片","case":"开箱","detail":"操作特写",
        "case2":"使用现场","privacy":"场景取景","focus":"双画面移焦","product":"分层拆件","clock":"时间刻度",
        "community":"社群聚合","path":"双台轨迹","album":"实景照片组","sketch":"设计图纸","camera":"相机取景","proof":"实物展陈"}


def mount(project,cfg,props,bindings):
    fields={}
    duration=cfg["duration"]
    limits={"beat":duration-1,"cx":100,"cy":100,"zoom":16,"scrim":75,
            "travel":100,"pressure":100,"spread":100}
    for name,value in props.items():
        f=dict(label=NAMES[name],default=value)
        if name in limits:
            if type(value) is not int or not 0<=value<=limits[name]:
                raise ValueError("动作参数越界 "+name)
            f.update(type="integer",min=0,max=limits[name])
        elif name in ("accent","blue"):
            f.update(type="color")
        else:
            if not isinstance(value,str) or not value.strip() or len(value)>30:
                raise ValueError("标题需要 1 到 30 个字")
            f.update(type="string",maxChars=30)
        fields[name]=f
    if cfg["kind"] not in TITLES or not props.get("a"):
        raise ValueError("镜头类型或标题无效")
    meta=dict(componentId="cinema-"+cfg["kind"],version="3",editablePropsSchema=fields)
    body=b"export const meta="+canonical(meta)+b";\nconst cfg="+canonical(cfg)+b";\n"+MODULE.read_bytes()
    checksum=sha(body)
    path=project.path/"scenes"/(checksum+".mjs")
    if not path.exists():
        with path.open("xb") as fp:
            fp.write(body)
    if path.read_bytes()!=body:
        raise ValueError("组件摘要不匹配")
    return dict(nodeId="polish",type="component",component=path.name,componentSha256=checksum,
                semanticRole="foreground-card",props=props,motionBindings=bindings,x=0,y=0,width=1080,height=1920)


def board(shots):
    """A shot strip in timeline order. Never imply a visual fact just from text."""
    cards=[]
    for i,shot in enumerate(shots):
        kind=shot.get("camera") or shot.get("effect") or shot["kind"]
        lo=shot["startFrame"]
        hi=shot["endFrame"]
        at=lo+shot.get("params",{}).get("beat",(hi-lo)//2)
        title=TITLES.get(kind,shot.get("reason") or kind)
        cards.append(dict(no=i+1,startFrame=lo,endFrame=hi,beat=at,kind=kind,title=title,
                          line=shot["text"],media=[a for a,b in shot.get("slots",[])],
                          entry="连贯遮罩" if shot.get("enterWipe") else "切入",
                          exit="连贯遮罩" if shot.get("exitWipe") else "切出",
                          intent=shot.get("reason",title)))
    return cards

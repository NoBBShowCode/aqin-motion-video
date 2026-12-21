"""07-B commercial editorial units. No client imagery or old episode text in the library."""
from base64 import b64encode
from copy import deepcopy
from pathlib import Path
import re
from ..storage import sha, canonical

HOME = Path(__file__).parent
KEY = "07-B"
VERSION = "1.0.0-candidate"
TITLE = "商业解说 · 商品与经营"
RULE = "按本期事实换文字、数量和图像。单项用顿号分隔，名称与附注间用 | 。没有实物图时采用图形示意。"
STYLE = dict(colors=["#F32432","#1460D6","#16181D","#FAF8F1","#FFA239"],
             brandPalette=dict(primary="#F32432"),geometry=dict(width=1080,height=1920),
             fontPolicy=dict(mode="preferred",fallback="Noto Sans SC"),
             material=["石墨渐变","朱红标注","立体折面","剪影","黑白街景"])
TAGS=["商业解说","商品与经营","商业动效","信息图","经营分析"]
# Display name, search words, min/max entries, original frames, protected head, neutral example.
SPECS={
 "offer":("单品标价","产品定价 价格 多少钱 标价 商品展示",1,3,192,64,"今日上新","手冲咖啡|¥18、冷萃茶|¥12"),
 "sku":("SKU 清单","SKU 货盘 品类 列表 菜单 货架 商品清单",2,12,216,75,"在售清单","山茶|清香、榛果|醇厚、柠檬|清新、乌龙|回甘、香草|柔和、桂花|馥郁、可可|浓郁、白桃|鲜甜"),
 "basket":("客单价阶梯","客单价 价格带 分档 套餐 客单价阶梯 阶梯定价",2,4,222,82,"从单品到组合","单杯|12元、双杯|22元、分享装|38元"),
 "rounds":("融资时间轴","融资 时间线 时间轴 里程碑 发展历程 轮次",2,5,204,73,"三轮融资","三月|种子轮、六月|天使轮、九月|A轮"),
 "backers":("投资人剪影","投资人 领投 跟投 机构 出资 股东 投资方",1,4,174,58,"谁在投资","甲方|领投、乙方|跟投、丙方|跟投"),
 "margin":("毛利率区间","毛利率 利润率 折扣 百分比 区间 预测",1,3,198,63,"毛利率测算","保守估计|24%–30%、目标区间|32%–38%"),
 "steps":("立体阶梯","台阶 立体阶梯 递进 循环 闭环 流程 步骤",2,5,180,67,"增长循环","发现、尝试、复购、分享"),
 "facade":("招牌透视","门头 店铺 招牌 门店 选址 商圈 开店",1,3,192,58,"沿街小店","看得见、走得到"),
 "identity":("红蓝字效","品牌色 标志 红蓝 品牌视觉 识别 色彩 字效 Logo",1,4,168,56,"视觉记忆","红|醒目、蓝|沉稳"),
 "quote":("引语画框","引语 引用 金句 画中画 资料画面 画框",1,3,222,53,"现场观察","先看需求、再谈产品"),
 "follow":("关注收尾","关注 点赞 收藏 评论 片尾 订阅 结尾",1,3,180,61,"下期见","关注、收藏"),
}
ART={"offer","sku","basket","backers","facade","quote","follow","identity","margin","steps","rounds"}
MULTI={"offer","sku","basket","backers","rounds"}
PAIRED={"offer","basket","rounds","margin"}


def family(uid):
    return isinstance(uid,str) and uid.split(":")[0]==KEY


def describe(sid):
    title,keywords,low,high,duration,protect,heading,items=SPECS[sid]
    note="名称|数值" if sid in PAIRED else "名称或名称|附注"
    if sid=="rounds":
        note="时间|事件"
    if sid=="margin":
        note="口径|数值"
    return dict(id=sid,title=title,pack=KEY,kind=sid,layout="portrait",width=1080,height=1920,
                minItems=low,maxItems=high,paired=sid in PAIRED,multiple=sid in MULTI,
                start=0,end=duration,frameCount=duration,protect=protect,focus=protect+20,
                params=[dict(key="heading",type="text",label="主标题",maxLength=15,value=heading),
                        dict(key="items",type="text",label=f"条目（{low}–{high} 项，{note}，用顿号分开）",
                             maxLength=high*35,value=items),
                        dict(key="accent",type="color",label="强调色",value="#FFA239" if sid=="quote" else "#F32432"),
                        dict(key="blue",type="color",label="辅助色",value="#1460D6")])


def parse(sid, text):
    low,high=SPECS[sid][2:4]
    if not isinstance(text,str):
        raise ValueError("条目应为文字")
    data=[[v.strip() for v in re.split(r"[|｜]",row)] for row in text.split("、")]
    if not low<=len(data)<=high:
        raise ValueError(f"{SPECS[sid][0]}支持 {low}–{high} 项，用顿号分开")
    for row in data:
        if (len(row)>2 or (sid in PAIRED and len(row)!=2) or
                any(not v or len(v)>16 or re.search(r"[\x00-\x1f]",v) for v in row)):
            raise ValueError("每项用 名称|附注，每栏 1–16 字，不可空缺")
    return data


def validate(u):
    from ..specimen import set_values
    values={p["key"]:p["value"] for p in u["params"]}
    test=describe(u["id"])
    set_values([test],values)
    if test["params"]!=u["params"]:
        raise ValueError("invalid 07-B parameters")
    return parse(u["id"],values["items"])


def timing(u):
    a=u["protect"]
    return dict(duration=u["frameCount"],minFrames=a+40,maxFrames=480,
                protectedMotionWindows=[dict(startFrame=0,endFrame=a)],
                elasticHoldWindows=[dict(startFrame=a,endFrame=u["frameCount"])])


def factory():
    return (HOME/"player.js").read_text(encoding="utf8")


def contract(sid):
    u=describe(sid)
    t=timing(u)
    return dict(unitId=KEY+":"+sid,title=u["title"],entry={},exit={},audio={},
                cardinality=dict(items=dict(min=u["minItems"],max=u["maxItems"])),
                intents=[sid,*SPECS[sid][1].split()],minFrames=t["minFrames"],maxFrames=t["maxFrames"],
                motionWindows=t["protectedMotionWindows"])


def search(add,layout,count,duration):
    if layout!="portrait":
        return
    from .proof import certified
    verified=certified()
    for sid in SPECS:
        c=contract(sid)
        u=describe(sid)
        uid=c["unitId"]
        reasons=[]
        amount=count.get("items") if isinstance(count,dict) else count
        if count is not None and (type(amount)!=int or not u["minItems"]<=amount<=u["maxItems"] or
                                  isinstance(count,dict) and set(count)!={"items"}):
            reasons.append("cardinality")
        if duration is not None and not c["minFrames"]<=duration<=c["maxFrames"]:
            reasons.append("duration")
        add([KEY,"#"+KEY,uid,"#"+uid,TITLE,c["title"],*TAGS,*c["intents"]],packageId=KEY,
            unitId=uid,series=TITLE,title=c["title"],selection=VERSION,layout=layout,
            level="L1" if reasons else "L3" if sid in verified else "L2",
            mode="ai-adapted" if reasons else "direct-reuse",reasons=reasons,
            cardinality=c["cardinality"],duration=[c["minFrames"],c["maxFrames"]],minFollowingFrames=0,
            design=dict(intents=c["intents"],requiredPhases=[sid]),source="builtin",
            dependencies=dict(entry={},exit={},audio={},**timing(u)))


def lookup(uid,layout):
    from .proof import certified
    if not family(uid) or uid.partition(":")[2] not in SPECS or layout!="portrait":
        raise ValueError("07-B 仅支持原生竖屏及已登记单元")
    sid=uid.split(":")[1]
    u=describe(sid)
    t=timing(u)
    code=factory()
    spec=dict(code=code,controller=(HOME.parent/"board/performance.js").read_text(encoding="utf8"),
              units=[u],focus=u["focus"],rule=RULE,titles=[u["title"]],tail=0,**t)
    digest=sha(canonical([u,STYLE,t,sha(code.encode()),sha((HOME/"component.mjs").read_bytes())]))
    return dict(style=deepcopy(STYLE),native=False,counts=list(range(u["minItems"],u["maxItems"]+1)),
                preview=True,player=spec,props={},notes=RULE,dependencies=contract(sid),editable=u["params"],
                ref=dict(packageId=KEY,unitId=uid,title=u["title"],version=VERSION,contentSha256=digest,
                         capabilityLevel=certified().get(sid,{}).get("level","L2"),source="builtin"))


def covers(row):
    sid=row["unitId"].partition(":")[2]
    if sid not in SPECS:
        return []
    path=HOME/"covers"/(sid+".jpg")
    return [b64encode(path.read_bytes()).decode("ascii")] if path.is_file() else []


def bind_media(p,u,uploads,bindings,assets,frames):
    """Only use project-owned images or an explicitly bound recording, never a URL from a field."""
    maximum=len(validate(u)) if u["multiple"] else 1
    for name,path in uploads.items():
        if name in ("voice","music"):
            continue
        if name!="screen" and (not re.fullmatch(r"tile[1-9]\d?",name) or int(name[4:])>maximum):
            raise ValueError("素材数超过条目数量")
        if name=="screen" and "tile1" in uploads:
            raise ValueError("首图不能重复绑定")
        if Path(path).suffix.lower() not in (".png",".jpg",".jpeg",".webp"):
            if u["id"]!="quote" or name!="screen":
                raise ValueError("该素材槽仅接收图片")
            from ..autocut import review_sdr
            evidence=review_sdr(path,frames)
        else:
            evidence=None
        asset=p.ingest(path)
        if evidence:
            asset["reviewEvidence"]=evidence
        assets[name]=asset
        bindings.append(dict(type="media-frame",assetId=name,trimStartFrame=0))
    if any(b["type"]=="presenter-window" for b in bindings):
        from ..autocut import review_sdr
        review=review_sdr(uploads["voice"],frames)
        if review:
            assets["voice"]["reviewEvidence"]=review

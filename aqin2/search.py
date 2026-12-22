"""Deterministic search over reviewed v1 contracts and quarantined-by-default imports."""
import re
from functools import lru_cache
from .bridge import Bridge

SYNONYMS = {
    "concept-decomposition": "分工 分流 分解 拆解 任务 分类 有序",
    "aggregation": "聚合 堆积 任务太多 整理 汇总",
    "before-after-workflow": "有序 前后对比 工作流程",
    "evidence-result-observations": "证据 结果 录屏 实测",
    "multi-item-comparison": "多项对比 比较",
}


def matches(query, fields):
    if not query:
        return ["catalog"]
    q=query.casefold()
    exact=[str(v) for v in fields if q in str(v).casefold()]
    if exact or q.startswith("#"):
        return exact
    # Matching phrases are returned so the caller can inspect the recommendation.
    words=set(re.findall(r"[a-z0-9]+",q))
    words.update(q[i:i+2] for i in range(len(q)-1) if re.fullmatch(r"[一-鿿]{2}",q[i:i+2]))
    return sorted(w for w in words if any(w in str(v).casefold() for v in fields))


def search(library,intentQuery="",layout="portrait",itemCount=None,durationFrames=None,
           capabilityMin="L1",limit=100,tag=None,followingFrames=None,previous=None,following=None):
    if layout not in ("landscape","portrait") or capabilityMin not in ("L1","L2","L3") or not 1<=limit<=200:
        raise ValueError("invalid filters")
    if durationFrames is not None and (type(durationFrames)!=int or durationFrames<=0):
        raise ValueError("invalid duration")
    bridge=Bridge(library)
    # Reuse verified manifests within one query, recheck the files on the next search.
    bridge.package=lru_cache(maxsize=16)(bridge.package)
    installed = (bridge.root / "references/template-catalog.json").is_file()
    if installed and not bridge.index.exists():
        bridge.scan()
    results=[]
    def add(fields,**row):
        matched=matches(intentQuery,fields+[SYNONYMS[f] for f in fields if isinstance(f,str) and f in SYNONYMS])
        if matched and row["level"]>=capabilityMin and (not tag or tag in fields):
            results.append(dict(row,matched=matched[:6],effort={"L1":"rebuild","L2":"bind","L3":"edit"}[row["level"]]))
    for u in bridge.search(layout=layout) if installed else ():
        sid=u["unitId"]
        key=sid.split(":")[0]
        package,_=bridge.package(key)
        v=u["variants"][layout]
        counts=itemCount if itemCount is not None else {k:x["min"] for k,x in v["cardinality"].items()}
        chosen=bridge.select(sid,counts,durationFrames or v["sourceFrames"],layout=layout,
                             following_frames=followingFrames,previous=previous,following=following)
        fields=[sid,key,package["title"],*package["tags"],*package["legacyAliases"],*package["collections"],
                v["title"],v["role"],*v["intents"],*v["effects"],*v["requiredPhases"]]
        add(fields,packageId=key,unitId=sid,series=package["title"],title=v["title"],selection=v["selection"],layout=layout,
            level=chosen["level"],mode=chosen["productionMode"],reasons=chosen["reasons"],
            cardinality=v["cardinality"],duration=[v["minFrames"],v["maxFrames"]],
            minFollowingFrames=v["minFollowingFrames"],design=chosen["design"],source="builtin",
            dependencies={k:v[k] for k in ("entry","exit","audio","motionWindows","splitPolicy")})
    from . import brandhouse,commerce
    brandhouse.search(add,layout,itemCount,durationFrames)
    commerce.search(add,layout,itemCount,durationFrames)
    for path in sorted(library.root.iterdir()):
        if not re.fullmatch("[a-f0-9]{64}",path.name):
            continue
        card=library.get(path.name)
        cap=card["capability"]
        for u in card["units"] or [{}]:
            uid=u.get("unitId")
            proof=cap["units"].get(uid,{})
            level=proof.get("level",cap["level"])
            constraints=u.get("cardinality") or {}
            reasons=[]
            if itemCount is not None:
                if constraints:
                    counts=dict.fromkeys(constraints,itemCount) if type(itemCount)==int else itemCount
                    if set(counts)!=set(constraints) or any(not b["min"]<=counts[k]<=b["max"] for k,b in constraints.items()):
                        reasons.append("cardinality")
                elif itemCount not in proof.get("verifiedCounts",[]):
                    reasons.append("capacity-unverified")
            if durationFrames is not None:
                normal=card["timeline"].get("durationFrames")
                low=u.get("minFrames",normal)
                high=u.get("maxFrames",normal)
                if not low or not high or not low<=durationFrames<=high:
                    reasons.append("duration")
            size=cap.get("viewport",{})
            if size and (size["height"]>size["width"])!=(layout=="portrait"):
                continue
            for key,condition,neighbor in (("entry","requiresPrevious",previous),("exit","requiresNext",following)):
                required=u.get(key,{}).get(condition)
                if required and neighbor not in required:
                    reasons.append(condition)
            if reasons:
                level="L1"
            fields=[card["title"],card["packageId"],*card["tags"],*card.get("legacyAliases",[]),
                    *card.get("collections",[]),u.get("title",""),*u.get("intents",[]),card["notes"][:512]]
            add(fields,packageId=card["packageId"],version=card["version"],unitId=uid,
                title=u.get("title",card["title"]),contentSha256=path.name,source="import",
                mode="ai-adapted" if level=="L1" else "direct-reuse",level=level,
                reasons=reasons or cap["reasons"],editable=proof.get("editable",[]),
                design=dict(intents=u.get("intents",[]),requiredPhases=u.get("requiredPhases",[])),
                dependencies={k:u.get(k) for k in ("entry","exit","audio","motionWindows")})
    results.sort(key=lambda r:(-len(r["matched"]),-int(r["level"][1]),str(r["unitId"])))
    return dict(total=len(results),results=results[:limit])

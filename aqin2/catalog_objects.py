"""Opt-in precision adapter for content-pinned 01–06 drawings."""
import json
from pathlib import Path
from types import SimpleNamespace

from .designs import lookup
from .gateway import require
from .reuse import compile_node
from .storage import canonical, sha

# Only rewrite exact numeric expressions in the pinned drawing. A change to
# a source expression must fail closed, not silently leave a stale counter.
NUMBERS = {
    "02-B:calendar-to-delivery": [
        ("firstIndex", "日历首项", 1, 1, 90, "${i + 1}", "${i + props.firstIndex}", 2)],
    "03-A:s02": [
        ("tokenCeiling", "累计数量", 1200, 1, 99999, "* 1200; tv", "* props.tokenCeiling; tv", 1),
        ("alertAt", "警示阈值", 950, 0, 99999, "tk > 950", "tk > props.alertAt", 1),
        ("unitCost", "单位价格", .01, 0, 9999, "tk * 0.01", "tk * props.unitCost", 1)],
    "03-A:s03": [
        ("reviewMinutes", "审片分钟", 5, 1, 99, "Math.round(rp * 5)", "Math.round(rp * props.reviewMinutes)", 1)],
    "03-A:s06": [
        ("days", "天数", 14, 0, 9999, "77.0, 0, 14", "77.0, 0, props.days", 1),
        ("hours", "小时", 8, 0, 9999, "77.2, 0, 8", "77.2, 0, props.hours", 1),
        ("followers", "粉丝数", 30, 0, 99999, "77.7, 0, 30", "77.7, 0, props.followers", 1),
        ("income", "收入", 0, 0, 99999, "sv[3].textContent = String(0)", "sv[3].textContent = String(props.income)", 1)],
    "03-A:s08": [
        ("growth", "倍数", 2, 1, 999, "(2 - 1) * g", "(props.growth - 1) * g", 1)]}


def source(project, scene, module):
    from .performance import SERIES
    ref, = scene["designRefs"]
    require(ref["packageId"] in SERIES and ref["unitId"].split(":")[0]==ref["packageId"], "not-catalog")
    lib = SimpleNamespace(root=project.path.parent.parent/"library/motions")
    design = lookup(lib, dict(unitId=ref["unitId"],layout=ref["layout"]))
    spec = design["player"]
    require(ref["contentSha256"]==design["ref"]["contentSha256"] and
            ref["chain"]==[u["id"] for u in spec["units"]], "changed-catalog")
    marker = b"\nexport const meta="
    head, sep, tail = module.rpartition(marker)
    require(sep and head==spec["code"].encode(), "changed-drawing")
    meta = json.loads(tail.split(b";\n",1)[0])
    fields = meta["editablePropsSchema"]
    expected, _ = compile_node(spec,{k:v["default"] for k,v in fields.items()})
    require(expected==module, "changed-component")
    return design,meta


def convert(project, scene, node, module):
    design, meta = source(project,scene,module)
    uid = design["ref"]["unitId"]
    spec = design["player"]
    code = spec["code"]
    fields = meta["editablePropsSchema"]
    objects = []
    for key,field in fields.items():
        if field["type"]=="string":
            objects.append(dict(id=key,label=field["label"],kind="text",editableProps=[key],
                                capabilities=dict(move=True,rotate=True,scale=True,replaceAsset=False),
                                auditPolicy="strict-inside",groupParent=node["nodeId"]))
    for i,b in enumerate(node.get("motionBindings",[])):
        if b.get("slot") and b["type"]=="media-frame":
            b["slotKind"]=next(slot["kind"] for slot in spec["mediaSlots"] if slot["slot"]==b["slot"])
            objects.append(dict(id=f"slot-{i}",label=b["slot"],kind="media",slot=i,editableProps=[],
                                capabilities=dict(move=False,rotate=False,scale=False,replaceAsset=True),
                                auditPolicy="allow-bleed",groupParent=node["nodeId"]))
    for key,label,value,lo,hi,old,new,count in NUMBERS.get(uid,[]):
        require(code.count(old)==count and key not in fields,"counter-contract-changed "+key)
        fields[key] = dict(type="number" if type(value) is float else "integer",
                           default=value,min=lo,max=hi,label=label)
        node["props"][key]=value
        code=code.replace(old,new)
    hook="if(n.data.includes('AQINFIELD'))"
    require(code.count(hook)==1,"changed-token-renderer")
    code=code.replace(hook,r"""const token=/^AQINFIELD(\w+?)END$/.exec(n.data);
      if(token)n.parentElement.dataset.aqinField=token[1];
      """+hook)
    meta.update(version="2",subObjects=objects)
    base=Path(__file__).with_name("performance-component.mjs").read_text(encoding="utf8")
    base=base.replace("export async function renderAt(","async function originalDraw(")
    base=base.replace("export function getSemanticBounds(","function originalBounds(")
    data=(code.encode()+b"\nexport const meta="+canonical(meta)+b";\nconst units="+canonical(spec["units"])
          +b";\n"+base.encode()+b"\n"+Path(__file__).with_name("catalog-objects.mjs").read_bytes())
    digest=sha(data)
    path=project.path/"scenes"/(digest+".mjs")
    if not path.exists():
        path.write_bytes(data)
    require(path.read_bytes()==data,"component-identity-mismatch")
    node.pop("componentPath",None)
    node.update(component=path.name,componentSha256=digest,contractVersion=2,visualKind="catalog")
    return dict(kind="catalog",fields=list(fields),objects=[o["id"] for o in objects])

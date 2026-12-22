"""Rank complete atomic chains for an entire timed brief without editing a project."""
from functools import lru_cache
import re

from .catalog import Catalog
from .designs import lookup
from .gateway import require
from .storage import canonical, sha


def spoken_intent(text):
    """Only unambiguous structural cues, never infer quantities or prices."""
    if not isinstance(text, str) or re.search("不是|并非|不代表|未必|如果|除非", text):
        return None
    matches = [intent for intent, pattern in (
        ("concept-decomposition", "拆成|拆解|分解成|分为"),
        ("claim-method-proof-response", "方法.{1,36}(结果|证明|验证)"),
        ("evidence-result-observations", "数据表明|实测结果|对照结果"),
        ("keyword-emphasis", "关键词|重点是"),
        ("iteration-roadmap", "迭代计划|迭代路线"),
        ("plan-to-delivery", "排期.{1,24}交付"),
        ("three-step-instruction", "第一步.{1,36}第二步.{1,36}第三步"),
    ) if re.search(pattern, text)]
    return matches[0] if len(matches) == 1 else None


def routes(groups, policy):
    # Best prefix for a given last unit and (when required) series.
    best = {None: (0, [])}
    for choices in groups:
        step = {}
        for cost, prefix in best.values():
            for item in choices:
                unit = item["unitId"]
                style = unit.split(":")[0]
                different = prefix and prefix[-1]["unitId"].split(":")[0] != style
                if policy == "single" and different:
                    continue
                fee = cost + item["cost"] + (4 if different else 0)
                if prefix and unit == prefix[-1]["unitId"]:
                    fee += 8
                if unit not in step or fee < step[unit][0]:
                    step[unit] = (fee, prefix+[item])
        best = step
    if not best:
        return None
    score, result = min(best.values(), key=lambda k:k[0])
    return dict(cost=score, items=result, repeats=[
        i for i in range(1, len(result)) if result[i]["unitId"] == result[i-1]["unitId"]])


def plan(lib, brief):
    layout = brief["layout"]
    policy = brief.get("stylePolicy", "coherent-first")
    require(layout in ("portrait", "landscape") and policy in ("coherent-first","mixed","single"),
            "invalid-route-policy")
    segments = brief["segments"]
    require(isinstance(segments, list) and 0 < len(segments) <= 256, "invalid-segments")
    cat = Catalog(lib)
    cat.package = lru_cache(maxsize=16)(cat.package)
    units = list(cat.search(layout=layout))

    @lru_cache(maxsize=64)
    def describe(uid):
        design = lookup(lib, dict(unitId=uid, layout=layout))
        player = design["player"]
        return dict(unitId=uid, digest=design["ref"]["contentSha256"],
                    renderer=sha(player["code"].encode()),
                    chain=[u["id"] for u in player["units"]], level=design["ref"]["capabilityLevel"],
                    slots=[s["slot"] for s in player["mediaSlots"] if s["required"]],
                    cueIds=[x["id"] for x in player["cueOptions"] if x["required"]],
                    lower=player["minFrames"], upper=player["maxFrames"])

    groups, rejected, cursor = [], [], 0
    for index, seg in enumerate(segments):
        frames = seg["frames"]
        require(type(frames) is int and frames > 0 and seg.get("startFrame",cursor)==cursor,
                "discontinuous-segments")
        intent = seg.get("intent") or (None if seg.get("unitId") else spoken_intent(seg.get("text")))
        if not intent and not seg.get("unitId"):
            rejected.append(dict(segment=index, reasons=["ambiguous-intent"]))
            groups.append([])
            cursor += frames
            continue
        proposals = []
        for u in units:
            uid = u["unitId"]
            if seg.get("unitId") and seg["unitId"] != uid:
                continue
            v = u["variants"][layout]
            if intent and intent not in v["intents"]:
                continue
            if seg.get("style") and seg["style"] != uid.split(":")[0]:
                continue
            why = []
            if "phases" in seg and seg["phases"] != v["requiredPhases"]:
                why.append("phase-order")
            counts = seg.get("counts", {})
            if type(counts) is int:
                counts = dict.fromkeys(v["cardinality"], counts) if v["cardinality"] else {"items": counts}
            if (not isinstance(counts, dict) or set(counts) != set(v["cardinality"]) or
                    any(type(counts[k]) is not int or not b["min"] <= counts[k] <= b["max"]
                        for k,b in v["cardinality"].items())):
                why.append("cardinality")
            spec = describe(uid)
            if not spec["lower"] <= frames <= spec["upper"]:
                why.append("duration")
            if why:
                rejected.append(dict(segment=index, unitId=uid, reasons=why))
                continue
            missing = sorted(set(spec["slots"])-set(seg.get("evidence", {})))
            pending = sorted(set(spec["cueIds"])-set(seg.get("cueFrames", {})))
            cost = 100*len(missing) + 15*len(pending) + abs(frames-v["sourceFrames"])*3//frames
            proposals.append(dict(**spec, startFrame=cursor, endFrame=cursor+frames,
                                  missing=missing, pendingCues=pending, cost=cost))
        if not proposals:
            rejected.append(dict(segment=index, reasons=["no-eligible-chain"]))
        groups.append(proposals)
        cursor += frames
    require(brief.get("durationFrames",cursor)==cursor, "total-duration-mismatch")
    single, mixed = routes(groups, "single"), routes(groups, "mixed")
    selected = single if policy=="single" else mixed
    if policy=="coherent-first" and single and mixed:
        if single["cost"] <= mixed["cost"]+4:
            selected = single
    status = "blocked"
    if selected:
        status = "needs-binding" if any(a["missing"] or a["pendingCues"] for a in selected["items"]) else "review"
    return dict(schema="aqin-route/2.1", layout=layout, durationFrames=cursor,
                status=status, briefDigest=sha(canonical(brief)), chosen=selected, single=single,
                mixed=mixed, rejected=rejected, alternatives=groups)

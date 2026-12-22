"""Shot-specific prompts and contiguous review windows. All times are output frames."""
from collections import defaultdict
from copy import deepcopy


# Use the director's camera vocabulary, with the actual revision's text for the subject.
CHECKS = {
    "start": ("开场", "静音确认第一眼的主体，再对照每次入场、接触和提问的重音。", "标题和前景是否挡住实物，最后的视线能否接住下一镜？"),
    "store": ("外景", "给招牌和现场留出辨认时间，再引出问题。", "检查外景的水平线、主体位置和下一镜的空间方向。"),
    "shelf": ("结构与组装", "沿安装方向检查先后、接触和对齐，核对实拍与示意的切换。", "留意层板交叉、间距和转入仓储场景时的尺度变化。"),
    "leather": ("材质与针脚", "沿手部动作检查针尖入皮、线被拉紧和完成的针脚。", "微距对焦应跟住操作点，手指和文字不要遮住纹理。"),
    "dial": ("表盘微距", "找准指针、刻度和工具的动作，逐个听时钟声与画面是否同步。", "从表盘全貌到微距时核对表冠朝向、反光、比例和对焦。"),
    "network": ("网络与现场", "检查节点扩展顺序、连线落点及转回实拍的时机。", "从中心对象到网络再回到人物，核对注视点和示意标注。"),
    "freq": ("消费频次", "跟随拿取、结账或重复购买的动作，确认频次含义清楚。", "商品到收银台的转场保留购物方向，检查价签可读性。"),
    "carve": ("加工细节", "检查工具接触、材料变化和离开时刻，保留动作结果。", "刀口和工件接触处应可见，检查特写与全貌的光向。"),
    "mass": ("批量复制", "核对成品出现的节奏和数量，避免循环伪装实际产量。", "检查同类物件的间距、透视和输送方向。"),
    "comparePrice": ("比价", "逐次核对商品、价格、单位和焦点转移，示例与实价分清。", "屏幕透视跟住设备，两侧价格和对应商品不串位。"),
    "ledger": ("逐项扣减", "每笔扣减只发生一次，核对金额、正负号、余额和声响。", "保持金额列和小数点对齐，不让新条目遮住最终结果。"),
    "question": ("反问与对照", "先辨明两端，再听停顿与问句落点，检查是否有提前揭示。", "核对两个对象的视觉权重，避免焦点来回跳动。"),
    "range": ("产品分层", "按层次依次揭示可变属性，保留共同的基准产品。", "保持商品比例与基线，检查各层的文字和材质能否对应。"),
    "equation": ("公式推演", "逐项核对变量、运算符和单位，最后留足时间读完整关系。", "检查左右两端、等号和换行，避免符号与变量分离。"),
    "clock": ("时间刻度", "听每次计时落点，检查指针方向、起止和单位。", "固定表盘中心，检查指针和刻度是否错层。"),
    "album": ("照片组", "检查照片先后与阅读时间，避免同时抢焦。", "复核每张主图的边缘和遮挡顺序。"),
    "community": ("聚合", "检查参与者出现和汇聚顺序，保留中心结论。", "确认中间对象与四周照片互不遮挡。"),
    "sketch": ("图纸", "观察线条的绘制方向与对应实物的出现时机。", "确保引线落在对应部位，复核图纸比例。"),
}


def _sound_frames(state):
    """Use the export clock, including retimed track events and unbound output events."""
    events = state.get("audioPlan",{}).get("soundEvents",[])
    if not events:
        return {}
    from ..studio import validate_timing
    by_frame = defaultdict(list)
    for event in validate_timing(deepcopy(state)):
        frame = event.get("outputFrame")
        if type(frame) is not int or not 0 <= frame < state["canvas"]["durationFrames"]:
            raise ValueError("音效落点超出成片 "+str(event.get("eventId")))
        by_frame[frame].append({k:event.get(k) for k in ("eventId","soundId","boundTrackAnchor")})
    return by_frame


def _describe(kind, props, count, registered, subject):
    if kind in CHECKS:
        focus, action, space = CHECKS[kind]
        return (focus+" · "+subject if subject else focus, action, space)
    if kind == "order" and "pressure" in props:
        return ("落章", "印面加速接近，触纸时留墨并压纸，抬起后纸面回稳。核对顿音。",
                "跟住展台，近处凭条与远处光环形成视差。检查印迹及商品边缘。" if registered
                else "原片铺底，凭条在近景。检查印迹和标题是否挡住商品。")
    if kind == "product" and "travel" in props:
        if not registered:
            return ("产品画面","保留实物的比例与方向，检查各张照片的取景。" if count>1
                    else "观察产品细节，避免大幅推拉。","检查画面边缘、商品裁切和标题反差。")
        return ("部件关系" if count > 1 else "产品外形",
                "核对展开前的相对位置、落点与间隙，防止穿插。" if count > 1 else "单件保持完整，检查轮廓和接触阴影。",
                "跟住产品中心，检查背景网格、台面和实物的相对位移。")
    if kind in ("host","presenter"):
        return ("眼线与手势","让真人动作完成，检查推拉有没有抢走表情。","沿眼线取景，检查边缘、手势与字幕。")
    if kind in ("proof","detail","case","case2"):
        return ("实物或操作","看清动作的起因和结果，检查实拍起止帧。","检查原拍运镜与后期移动是否叠加，保留关键细节。")
    if kind in ("focus","path"):
        return ("对比两端","听到转折再转移焦点，落定后看清前后关系。","保持两端坐标，核对方向和阅读顺序。")
    focus = subject or kind or "主对象"
    action = "核对「"+focus+"」的入场、触发和落定，留足阅读时间。"
    space = ("检查多项素材的主次、比例和遮挡顺序。" if count>1 else
             "检查主体边缘、原片运镜和后期取景。" if count else "检查关键文字、视线和留白。")
    return focus, action, space


def _handoff(prev, current, shared):
    if prev is None:
        return dict(mode="open", check="静音看首帧，再听开场的第一个动作。")
    if prev.get("exitWipe") or current.get("enterWipe"):
        if not (prev.get("exitWipe") and current.get("enterWipe")):
            return dict(mode="unpaired", check="只有一侧声明遮罩，核对两镜首尾和实际组件。")
        return dict(mode="wipe", check="沿遮罩运动方向过切点，检查露边、停顿和反向回扫。")
    if shared:
        return dict(mode="subject", assets=sorted(shared), check="两镜有同源素材，核对主体身份、位置、动作方向和源入点。")
    if {prev.get("camera"), current.get("camera")} == {"order","product"}:
        return dict(mode="center", check="用商品重心衔接，比较切前切后的大小、光向和视线。")
    if current.get("camera") in ("host","presenter") or current.get("kind") == "presenter":
        return dict(mode="gaze", check="从上一镜焦点回到眼线，听原声气口和音效尾音。")
    return dict(mode="cut", check="说明切换的理由，检查声尾或形状能否接住下一镜。允许有意硬切。")


def plan(state):
    """Read current bindings and controls, including legacy projects without director metadata."""
    director = state.get("artDirection",{}).get("director",{})
    shots = director.get("shots",[])
    assets = state.get("assets",{})
    fps = state["canvas"]["fps"]
    sounds = _sound_frames(state)
    parents = {r["assetId"]:r["parent"] for r in
               director.get("polish",{}).get("cinema",{}).get("regions",[]) if r.get("parent")}
    rows, windows = [], []
    previous, last_media = None, {}
    for i, scene in enumerate(state["scenes"]):
        a, b = scene["startFrame"], scene["endFrame"]
        sid = scene["sceneId"]
        shot = shots[i] if i < len(shots) else {}
        kind = shot.get("camera") or shot.get("effect") or shot.get("kind")
        nodes = scene.get("nodes",[])
        node = next((n for n in nodes if n.get("nodeId")=="polish"),{})
        props = node.get("props",{})
        controls = {k:props[k] for k in ("pressure","travel","spread","zoom","cx","cy") if k in props}
        media = {}
        for n in nodes:
            for binding in (n,*n.get("motionBindings",[])):
                key = binding.get("assetId")
                if key and binding.get("type") == "media-frame":
                    source = parents.get(key,key)
                    media[assets.get(source,{}).get("sha256") or source] = key
        bridge = _handoff(previous,shot,{media[k] for k in media.keys() & last_media.keys()})
        subject = next((s.strip().split(" · ")[0][:22] for s in
                        (props.get("a"),props.get("heading"),scene.get("directionNote"),shot.get("text"))
                        if isinstance(s,str) and s.strip()),"")
        focus, action, space = _describe(kind, props, len(shot.get("registration",[])) or len(media),
                                         bool(shot.get("registration")), subject)
        if controls.get("travel") == 0:
            space = "分层运镜已关闭，核对固定机位下的遮挡、比例和光向。"
        hit = props.get("beat")
        cues = {c.get("cueId",c.get("id")):c["frame"] for c in scene.get("anchors",[]) if "frame" in c}
        cue = next((cues[k] for k in ("polish-land","dir-land") if k in cues),None)
        beat = a+hit if type(hit) is int else cue
        rows.append(dict(no=i+1, sceneId=sid, start=a, end=b, focus=focus, action=action, space=space, beat=beat,
                         controls=controls, handoff=bridge))
        local = {}
        def window(tag, frame, lo, hi, owner, note):
            local[frame] = dict(no=i+1, sceneId=sid, kind=tag, frame=frame, start=lo, end=hi,
                                owner=owner, check=note)
        if i:
            window("cut",a,max(state["scenes"][i-1]["startFrame"],a-round(.45*fps)),
                   min(b,a+round(.45*fps)),"edit",bridge["check"])
        else:
            window("open",a,a,min(b,a+round(1.5*fps)),"director",bridge["check"])
        if beat is not None and a < beat < b:
            window("beat",beat,max(a,beat-round(.55*fps)),min(b,beat+round(.55*fps)+1),"motion",action)
        elif b-a>1:
            window("view",(a+b)//2,max(a,(a+b)//2-fps//2),min(b,(a+b)//2+fps//2+1),"design",space)
        marks = defaultdict(list)
        for name, frame in cues.items():
            if name and name!="speech" and a<=frame<b:
                marks[frame].append(name)
        for frame in sorted(set(marks) | {f for f in sounds if a<=f<b}):
            if frame not in local:
                window("cue",frame,max(a,frame-round(.35*fps)),min(b,frame+round(.35*fps)+1),
                       "motion","核对动作、音效起点和尾音。")
            local[frame].update(anchors=marks[frame],sounds=sounds.get(frame,[]))
        if i==len(state["scenes"])-1 and b-1 not in local:
            window("end",b-1,max(a,b-fps),b,"edit","听完尾音，检查最后一个动作、字幕退场和末帧。")
        windows.extend(local[f] for f in sorted(local))
        previous, last_media = shot, media
    return dict(schema="aqin-motion-review/2", humanReview="pending", shots=rows, windows=windows,
                soundEvents=sum(map(len,sounds.values())))

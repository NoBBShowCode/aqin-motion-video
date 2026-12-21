from copy import deepcopy
import tempfile
import numpy as np

from aqin2.audio import wav
from aqin2.gateway import Engine, grant
from aqin2.legacy import evidence
from aqin2.storage import Workspace, Timeline
from aqin2.tests.test_packages import sample


def build(test):
    temp = tempfile.TemporaryDirectory()
    test.addCleanup(temp.cleanup)
    ws = Workspace(temp.name)
    p = ws.create("第二棒 test")
    def tone(name, hz, seconds):
        path = ws.root/name
        data = np.sin(np.arange(48000*seconds)*hz*2*np.pi/48000)*4000
        wav(path, np.repeat(data, 2).astype("<i2").tobytes())
        return p.ingest(path, source=name=="talk.wav")
    voice = tone("talk.wav", 440, 2)
    state = sample(["任务甲","任务乙"])
    ev = evidence.from_text("甲乙",[dict(start=0,end=1),dict(start=1,end=2)])
    first = state["scenes"][0]
    first.update(sceneId="s1",endFrame=60,ownershipRefs=[ev["units"][0]["id"]])
    first["nodes"].append(dict(type="subtitle-layer",nodeId="sub",text="甲",semanticRole="subtitle-safe-zone",
                               x=50,y=490,width=210,height=80))
    second = deepcopy(first)
    second.update(sceneId="s2",startFrame=60,endFrame=120,ownershipRefs=[ev["units"][1]["id"]])
    second["nodes"][-1]["text"]="乙"
    state["scenes"].append(second)
    state["canvas"]["durationFrames"]=120
    state.update(contentEvidence=ev, editMap=Timeline.create(voice,120).data,
                 assets={"voice":voice,"bgm":tone("music.wav",220,3)},
                 audioPlan=dict(music=dict(mode="track",assetId="bgm",assetOffsetSeconds=.2),
                                voice=dict(sourceAssetId="voice"),
                                soundEvents=[dict(eventId="land",boundSceneId="s1",boundTrackAnchor="card-0.landed",
                                                  soundId="whoosh",generatorSeed=13)]),
                 locks=[dict(lockId="safe",sceneId="s1",nodeId="sub",props=["x","y"])])
    p.draft(state,base=None)
    p.accept()
    grant(p,["s1"],["bgm"])
    return p,Engine(p.path)


def patch(prop="text",value="改后",node="card-0",sid="s1"):
    return dict(baseRevisionId="rev-0001",targetSceneIds=[sid],
                operations=[dict(op="set",prop=prop,value=value,nodeId=node,sceneId=sid)])

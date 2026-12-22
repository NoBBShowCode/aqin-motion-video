"""Verify precision upgrades against the archived check_variants inputs."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse

from aqin2.catalog import Catalog
from aqin2.contracts import convert
from aqin2.gateway import component_contracts
from aqin2.packages import MotionLibrary
from aqin2.storage import Workspace, read, sha


def verify(source):
    with TemporaryDirectory() as tmp:
        ws = Workspace(Path(tmp))
        p = ws.create("contract")
        n = 0
        for item in Catalog(MotionLibrary(ws)).search():
            uid = item["unitId"]
            for layout in item["variants"]:
                folder = source / (uid.replace(":","-")+"-"+layout)
                before = read(folder/"0.json")
                state = deepcopy(before)
                scene, = state["scenes"]
                node = scene["nodes"][0]
                assert Path(node["component"]).name==node["component"] and node["component"].endswith(".mjs")
                data = (folder/node["component"]).read_bytes()
                assert sha(data)==node["componentSha256"]
                path = p.path/"scenes"/node["component"]
                path.write_bytes(data)
                fields = dict(node["props"])
                result = convert(p,scene,node)
                assert path.read_bytes()==data and all(node["props"][k]==v for k,v in fields.items())
                schema = component_contracts(p,state,{scene["sceneId"]})[node["component"]]
                assert set(result["objects"])==set(schema["objects"])
                assert set(node["props"])==set(schema["fields"])
                assert node["componentSha256"]!=sha(data)
                n += 1
                print(uid,layout,len(result["objects"]),"PASS",flush=True)
        assert n==101


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    verify(cli.parse_args().source)

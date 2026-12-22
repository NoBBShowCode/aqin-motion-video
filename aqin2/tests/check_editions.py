"""Generate fresh native projects for all explicit editions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from aqin2.editions import editions,create
from aqin2.storage import Workspace,canonical
from aqin2.media import render_spec,components

def main():
    base = Path(sys.argv[1])
    for key,_,part in editions():
        if len(sys.argv)>2 and not key.startswith(sys.argv[2]):
            continue
        dest = base/key.replace("/","-")
        dest.mkdir(exist_ok=True, parents=True)
        for case,text in enumerate(["初春","秋日"]):
            values = {p["key"]:text[:p["maxLength"]] for p in part["model"]["params"]
                      if p["type"]=="text" and p["key"]!="target"}
            values["accent"] = ("#1A7C99","#AB3521")[case]
            with TemporaryDirectory() as folder:
                p = create(key, Path(folder), text, values)
                doc = Workspace(Path(folder)).open(p.info["projectId"]).snapshot()
                for name,data in components(doc, root=p.path).items():
                    (dest / name).write_bytes(data)
                (dest/f"{case}.json").write_bytes(canonical(render_spec(doc)))
        print(key,flush=True)


if __name__ == "__main__":
    main()

"""Verify the local installation and all catalog files without any user workspace."""
import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from aqin2.storage import Workspace
from aqin2.catalog import Catalog
from aqin2.editions import editions
from aqin2.performance import factory


def check():
    with TemporaryDirectory() as temp:
        ws = Workspace(Path(temp))
        library = SimpleNamespace(root=ws.motions)
        catalog = Catalog(library)
        assert len(catalog.scan()) == 11
        counts = []
        for layout in ("portrait", "landscape"):
            units = list(catalog.search(layout=layout))
            for unit in units:
                v = unit["variants"][layout]
                from aqin2.catalog import family
                fam = family(unit["unitId"].split(":")[0], v["selection"])
                _,compiled = factory(fam,layout,[v])
                assert compiled[0]["frameCount"] == v["sourceFrames"]
            counts.append(len(units))
        assert counts == [54,47]
        count = 0
        for _,entry,part in editions():
            info = part["model"]
            factory(entry,info["layout"],[dict(sceneId=info["id"],sourceFrames=info["frameCount"])])
            count += 1
        assert count == 48 and not ws.projects
        print(platform.system(),sys.version.split()[0],"catalog",counts,"editions",count)


if __name__=="__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--catalog-only",action="store_true")
    check()
    if not args.parse_args().catalog_only:
        for tool in ("ffmpeg","ffprobe","node"):
            if not shutil.which(tool):
                raise SystemExit("Missing "+tool)
        with TemporaryDirectory() as folder:
            subprocess.run([sys.executable,"-m","aqin2.desktop","--check","--workspace",folder],check=True)

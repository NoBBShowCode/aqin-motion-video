import sys,os,json,subprocess as sp,tempfile
from pathlib import Path
from aqin2.storage import Workspace
from aqin2.packages import MotionLibrary
from aqin2.specimen import source_for,choreography,SERIES
try:from aqin2.catalog import Catalog
except ModuleNotFoundError:from aqin2.bridge import Bridge as Catalog
out=Path(__file__).parent/sys.argv[1]
out.mkdir(exist_ok=True)
c=Catalog(MotionLibrary(Workspace(out/'ws')))
c.scan()
for style in SERIES:
 for layout in c.package(style)[1]:
  entry,m,u,v,_=source_for(c,style,layout)
  clips,demos,files=choreography(entry,v,{},layout)
  d=out/(style+'-'+layout)
  d.mkdir(exist_ok=True)
  for p,f in files.items():
   if p.startswith('demos/'): (d/Path(p).name).write_bytes(f)
  (d/'clips.json').write_text(json.dumps(clips),encoding='utf8')
sp.run(['node',str(out.parent/'capture.mjs'),str(out)],check=True)

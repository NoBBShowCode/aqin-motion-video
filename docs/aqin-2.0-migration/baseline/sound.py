import sys,tempfile,unittest,hashlib,json
from pathlib import Path
from aqin2.tests.fixture import build
from aqin2.audio import mix
t=unittest.TestCase()
p,_=build(t)
s=p.snapshot()
for gain in [0,-6]:
 s['audioPlan']['voice']['gainDb']=gain
 events=[dict(outputFrame=26,soundId='whoosh',generatorSeed=13,eventId='land')]
 with tempfile.TemporaryDirectory() as d:
  a=mix(p,s,events,Path(d))
  assert a['samples']==96000
  print(gain,{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(Path(d).glob('*.wav'))})
with tempfile.TemporaryDirectory() as d:
 events[0]['outputFrame']=119
 with t.assertRaisesRegex(ValueError,'insufficient-sfx-tail'):mix(p,s,events,Path(d))
t.doCleanups()

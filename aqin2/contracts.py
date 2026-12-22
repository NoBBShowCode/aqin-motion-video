"""Opt-in, content-addressed converters for the editorial and 07-P canvas compilers."""
import json
from pathlib import Path
from .storage import canonical, sha
from .media import components

TOOLS = Path(__file__).with_name("layers.mjs")
ORDER_GRADIENT = dict(angle=90, stops=[dict(offset=x/2, color=c) for x,c in
                                      enumerate(("#ff8580","#fb1220","#bd0410"))])


def replace(body, before, after):
    if body.count(before) != 1:
        raise ValueError("当前组件源码与升级适配器不匹配，保留旧版")
    return body.replace(before, after)


def patch_order(body):
    body=replace(body, "renderAt(_,p,{outputFrame})", "renderAt(local,p,clock)")
    start=body.index(" const {kind,duration:D,images,wipe}")
    end=body.index(" const c=ctx",start)
    body=body[:start]+""" const {kind,wipe}=cfg,D=clock.holdDuration??clock.sceneDuration,f=clock.sceneFrame,t=f/60,u=f/D,pi=Math.PI;
 const media=await Promise.all(clock.motionBindings.map(b=>load([b.assetId,0],
   b.type==='presenter-window'?clock.sourceFrame:b.trimStartFrame+clock.sceneFrame))),[im,im2,im3]=media;
 const {layer,slot,photoLayer,gradient}=layerTools(ctx,boxes=[],media,clock);
 """+body[end:]
    body=replace(body,"boxes=[{id:'field'","boxes.push({id:'field'")
    body=replace(body,"height:1920}}];","height:1920}});")
    body=replace(body,"const k=Math.max(b/img.naturalWidth,l/img.naturalHeight)*z;", """return photoLayer(img,x,y,b,l,()=>{
  const opt=slot(img);
  ox=opt.focalPoint?.x??ox;oy=opt.focalPoint?.y??oy;
  const k=(opt.fitMode==='contain'?Math.min:Math.max)(b/img.naturalWidth,l/img.naturalHeight)*z;""")
    body=replace(body,"dw,dh);c.restore()", "dw,dh);c.restore()})")
    start=body.index("c.fillText(s,x,y,width)")
    end=body.index("\n }\n function display",start)
    body=body[:start]+"""const ww=Math.min(width,c.measureText(s).width);
  const key=id==='to'?'c':id??['k','a','b','c'].find(k=>p[k]===s);
  layer(key,x-(align==='center'?ww/2:align==='right'?ww:0),y-.62*fs,ww,fs*1.24,()=>c.fillText(s,x,y,width),s);"""+body[end:]
    body=replace(body,"move(x,y,angle,s,()=>{\n    shadow(32","move(x,y,angle,s,()=>photoLayer(img,-b/2,-l/2,b,l,()=>{\n    shadow(32")
    body=replace(body,'b,l,1,ox,.5)\n  })','b,l,1,ox,.5)\n  }))')
    body=replace(body,'move(x,y,theta,si,()=>{',"""move(x,y,theta,si,()=>layer(x<270?'left':'right',-75,-142,150,290,()=>{""")
    body=replace(body,'   })\n }\n c.setTransform','   }))\n }\n c.setTransform')
    body=replace(body,"for(let i=10;i>0;i--)type", """const titleWidth=Math.min(465,172*p.b.length);
   layer('b',273-titleWidth/2,185,titleWidth+10,185,()=>{
   for(let i=10;i>0;i--)type""")
    body=replace(body,"grad(0,185,0,360,'#ff8580','#fb1220','#bd0410')","gradient(p.gradient)")
    body=replace(body,"'display','b');\n   pedestal","'display','b');},p.b);\n   pedestal")
    body=replace(body,"pump(im,0,262", """layer('slot-0',44,338+(1-a)*115,456,354,()=>{
   if(slot(im).whole)return photo(im,64,322+(1-a)*115,412,365,z);
   pump(im,0,262""")
    body=replace(body,".21-.23*u);",".21-.23*u);});")
    body=replace(body,"()=>{box(-123,-40,246,80,R,2);type(p.c,0,0,56,W,231)}))",
                 "()=>layer('c',-123,-40,246,80,()=>{box(-123,-40,246,80,R,2);type(p.c,0,0,56,W,231)},p.c)))")
    body=replace(body,"c.translate(-220,-275);","""return photoLayer(im,-220,-275,440,550,()=>{
       if(slot(im).whole)return photo(im,-220,-275,440,550);
       c.translate(-220,-275);""")
    body=replace(body,"440,550);c.restore()","440,550);c.restore()})")
    body=replace(body,"const masks=[","""if(slot(pic).whole){
     if(idx===(kind==='create'?1:0))photo(pic,x-100,y-80,200,160);
     return;
   }
   const masks=[""")
    body=replace(body,"at(1-v,()=>{pump(im,0,lx","at(1-v,()=>photoLayer(im,lx-106,438,212,232,()=>{pump(im,0,lx")
    body=replace(body,"591,1.31,.08)});","591,1.31,.08)}));")
    body=replace(body,"pump(im2,1,189","photoLayer(im2,95,548,331,201,()=>{pump(im2,1,189")
    body=replace(body,"317,657,2.42,.16);","317,657,2.42,.16);});")
    return body


def patch_polish(body):
    body=replace(body,'renderAt(frame,p,{outputFrame})','renderAt(frame,p,clock)')
    body=replace(body,'f=Math.round(frame),D=cfg.duration','f=clock.sceneFrame,D=clock.holdDuration??clock.sceneDuration')
    start=body.index('const media=await Promise.all(cfg.slots')
    end=body.index('  const [im,im2]',start)
    body=body[:start]+"""const media=await Promise.all(clock.motionBindings.map(b=>load(b.assetId,
    b.type==='presenter-window'?clock.sourceFrame:b.trimStartFrame+clock.sceneFrame)));
"""+body[end:]
    body=replace(body,"  box(0,0,w,h,grad", """  const {layer,slot,photoLayer}=layerTools(c,regions,media,clock);
  box(0,0,w,h,grad""")
    body=replace(body,"const r=(fit?", """return photoLayer(pic,x,y,b,d,()=>{
    const opt=slot(pic);
    if(opt.fitMode)fit=opt.fitMode==='contain';
    cx=opt.focalPoint?.x??cx;cy=opt.focalPoint?.y??cy;
    const r=(fit?""")
    body=replace(body,'dw,dh);c.restore()','dw,dh);c.restore()})')
    body=replace(body,'move(x,y,r,s,()=>{\n      c.shadowBlur','move(x,y,r,s,()=>photoLayer(pic,-b/2,-d/2,b,d,()=>{\n      c.shadowBlur')
    body=replace(body,'b,d,1,fit)\n    })','b,d,1,fit)\n    }))')
    start=body.index("c.fillText(value,x,y,max)")
    end=body.index("\n  }\n  function bracket",start)
    body=body[:start]+"""layer(key,center?x-len/2:x,y-.62*size,len,1.24*size,()=>c.fillText(value,x,y,max),value);"""+body[end:]
    body=replace(body,"side*.24,1,()=>{","side*.24,1,()=>layer(i?'right':'left',-86,-142,172,284,()=>{")
    body=replace(body,"      })\n    }\n    if(im)card(im,274","      }))\n    }\n    if(im)card(im,274")
    return body.replace("R+'47'","R.slice(0,7)+'47'")


def editorial_fields(kind,k):
    used=set("abk")|{"accent"}
    if kind in ("product","eyes","eyes2","path"):
        used.add("c")
    if kind=="memory":
        used.discard("k")
    if kind in ("camera","sketch"):
        used.discard("b")
    if kind=="host":
        used={"a"}
        if int(k) in (1,4,5,6,7):
            used.add("b")
        if int(k)!=5:
            used.add("accent")
        if int(k)==4:
            used.update(("c","blue"))
    if kind=="order":
        return {"a","b","c","gradient","accent"}
    return used


def convert(project,scene,node):
    module=next(iter(components(dict(scenes=[dict(nodes=[node])]),root=project.path).values()))
    if node.get("nodeId")=="motion" and b"\nconst units=" in module and b"function createPerformance(" in module:
        from .catalog_objects import convert as convert_catalog
        return convert_catalog(project,scene,node,module)
    first,second,body=module.decode().replace('\r\n','\n').split('\n',2)
    if not first.startswith('export const meta=') or not second.startswith('const cfg='):
        raise ValueError("该冻结组件仅整体/参数编辑，尚无匹配的 v2 适配器")
    meta=json.loads(first.split('=',1)[1].rstrip(';'))
    cfg=json.loads(second.split('=',1)[1].rstrip(';'))
    kind=cfg['kind']
    fields=meta['editablePropsSchema']
    objects=[]
    def obj(key,label,props=(),*,bleed=False,slot=None,pivot=None):
        objects.append(dict(id=key,label=label,kind="media" if slot is not None else "text" if props else "decor",
                            editableProps=[x for x in props if x in fields],groupParent=node["nodeId"],
                            capabilities=dict(move=True,rotate=True,scale=True,
                                              replaceAsset=slot is not None and kind!='host'),
                            auditPolicy='allow-bleed' if bleed else 'strict-inside',
                            **(dict(slot=slot) if slot is not None else {}),
                            **(dict(pivot=dict(x=pivot[0],y=pivot[1])) if pivot else {})))
    if "slots" in cfg and meta["componentId"].startswith("polish-"):
        body=patch_polish(body)
        scene.update(minFrames=72,maxFrames=480)
        for key in ("heading","before","after"):
            if key in fields:
                obj(key,fields[key]['label'],[key])
    elif "images" in cfg and 'function receipt(x,y,theta,si,stage)' in body:
        body=patch_order(body)
        k=node["props"].get("k")
        used=editorial_fields(kind,k)
        if kind=="host":
            cfg["variant"]=k
            body=replace(body,'Number(p.k)','Number(cfg.variant)')
        if kind=="order":
            fields["gradient"]=dict(type="gradient",label="主标题渐变",default=ORDER_GRADIENT)
            for key,label in zip(('a','b','c','accent'),('上方文案','主标题文字','底牌文字','底牌填充')):
                fields[key]['label']=label
        for key in list(fields):
            if key not in used:
                del fields[key]
                node["props"].pop(key,None)
        for key in ('k','a','b','c'):
            if key in fields:
                props=[key]
                if kind=='order':
                    props+=dict(b=['gradient'],c=['accent']).get(key,[])
                obj(key,fields[key]['label'],props,pivot=(546,545) if key=='b' and kind=='order' else None)
    else:
        raise ValueError("没有通过校验的组件升级适配器")
    for key,spec in fields.items():
        node["props"].setdefault(key,spec["default"])
    if kind in ("order","receipt"):
        obj("left","左侧小票",bleed=True)
        obj("right","右侧小票",bleed=True)
    for i,b in enumerate(node.get("motionBindings",[])):
        if (kind in ('order','product','path') and i==0 and 'images' in cfg) or (kind=='create' and i==1):
            b['contour']=True
        label='产品组' if b.get('contour') else '口播画面' if kind=='host' else f'素材 {i+1}'
        obj(f"slot-{i}",label,bleed=True,slot=i,pivot=(524,1010) if kind=='order' else None)
    for key in ("images","slots","at","source","duration"):
        cfg.pop(key,None)
    duration=scene['endFrame']-scene['startFrame']
    # Protect entrance, all authored beats and the exit wipe. Unknown choreography
    # is non-elastic until the compiler can prove a hold.
    last=dict(order=92,product=76,community=259,path=310,memory=190,case=44,case2=44,
              eyes=40,eyes2=40,detail=44,privacy=44,clock=95,community2=129,meet=51,
              sketch=42,camera=59,create=42).get(kind)
    if kind=="host":
        last={1:119,2:41,3:41,4:254,5:129,6:102,7:208}.get(int(cfg.get("variant",0)))
    if "beat" in fields:
        last=max(54,node["props"]["beat"]+12)
    last=min(duration,last or duration)
    end=duration-(13 if cfg.get("exit") or cfg.get("wipe")=="out" else 0)
    if not scene.get('protectedMotionWindows'):
        fixed=[dict(startFrame=0,endFrame=last if last<end else duration)]
        holds=[]
        if last<end:
            holds.append(dict(startFrame=last,endFrame=end))
            if end<duration:
                fixed.append(dict(startFrame=end,endFrame=duration))
        scene.update(protectedMotionWindows=fixed,elasticHoldWindows=holds)
    meta.update(version="2",subObjects=objects)
    code=(b'export const meta='+canonical(meta)+b';\nconst cfg='+canonical(cfg)+b';\n'
          +TOOLS.read_bytes()+b'\n'+body.encode())
    key=sha(code)
    path=project.path/'scenes'/(key+'.mjs')
    if not path.exists():
        path.write_bytes(code)
    node.pop("componentPath",None)
    node.update(component=path.name,componentSha256=key,contractVersion=2,visualKind=kind)
    return dict(kind=kind,fields=list(fields),objects=[o['id'] for o in objects])

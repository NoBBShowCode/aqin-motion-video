"""Local navigation and lightweight search covers for the unpacked guides."""
import base64
from html import escape
from io import BytesIO
from functools import lru_cache
from .performance import SERIES


def publish(bridge,prepared):
    root=bridge.path/"boards"
    catalog={}
    for key,layout,path,m in prepared:
        link=path.relative_to(root).as_posix()
        series=catalog.setdefault(key,dict(title=m["title"],units=m["units"],paths={}))
        series["paths"][layout]=link
    cards=[]
    for key, row in catalog.items():
        links=row["paths"]
        def orientations(suffix=""):
            return "".join(f'<a href="{escape(links[k])}/preview.html{suffix}">{title}</a>'
                           for k,title in (("landscape","横屏"),("portrait","竖屏")) if k in links)
        items=[]
        for i,u in enumerate(row["units"],1):
            items.append(f'<li><span>{escape(u["title"])}</span><nav>{orientations("#clip-"+str(i))}</nav></li>')
        path=escape(links.get("landscape",links["portrait"]))
        pics="".join(f'<img loading="lazy" src="{path}/assets/reference-{i}.jpg" alt="参考画面 {i}">' for i in (1,2,3))
        cards.append(f"""<article><div class="pics">{pics}</div>
          <section><header><h2><small>#{key}</small> {escape(row['title'])}</h2><nav>{orientations()}</nav></header>
          <p>{escape(SERIES[key][1])}</p><details><summary>{len(items)} 个完整镜头组</summary>
          <ul>{"".join(items)}</ul></details></section></article>""")
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Motion 工作室 · 样式板</title><style>
    *{box-sizing:border-box}body{max-width:1320px;margin:0 auto;background:#f4f5f2;color:#202425;padding:4vw;
    font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif}h1,h2{margin:0;line-height:1.3}h1{font-size:clamp(32px,5vw,60px)}
    h2{font-size:20px}b,small{font:600 14px monospace;color:#186756}b{display:block;margin-bottom:16px;letter-spacing:2px}
    main{display:grid;gap:24px;grid-template-columns:repeat(auto-fit,minmax(min(100%,450px),1fr));align-items:start;margin-top:32px}
    article{background:white;border-radius:18px;overflow:hidden;border:1px solid #dee2df}section{padding:22px}
    .pics{display:flex;gap:2px;background:#e6e8e9;align-items:stretch}.pics img{min-width:0;flex:1;aspect-ratio:16/10;object-fit:contain}
    header,li,nav{display:flex;align-items:center;justify-content:space-between;gap:8px}nav{flex-shrink:0}
    ul{list-style:none;padding:0}li{font-size:14px;padding:10px 0;border-top:1px solid #eee}
    p{color:#5b6664}summary{cursor:pointer;color:#176453;font-weight:600}
    a{color:#175f4e;background:#edf6ef;border-radius:9px;padding:6px 12px;font-weight:600;text-decoration:none}
    a:hover{background:#175f4e;color:white}@media(max-width:510px){header{flex-wrap:wrap}section{padding:14px}}
    </style><b>AQIN / MOTION.MD</b><h1>动效样式板</h1>
    <p>按画幅打开系列预览，或展开完整镜头组定位到指定段落。修改参数后可在 Motion 工作室创建项目和导出。</p>
    <main>"""+"".join(cards)+"</main></html>"
    out=root/"index.html"
    if out.resolve().parent!=root.resolve():
        raise ValueError("invalid gallery location")
    out.write_text(page,encoding="utf8")
    return out


@lru_cache(maxsize=320)
def _cover(path,mtime_ns,size):
    from PIL import Image
    with Image.open(path, formats=["JPEG"]) as image:
        if image.size not in [(1920,1080),(1080,1920)]:
            raise ValueError("unexpected reference dimensions")
        image.draft("RGB",(240,240))
        image.thumbnail((256,280))
        buf=BytesIO()
        image.save(buf,"JPEG",quality=82)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def add_covers(lib,rows):
    """Only return a small, freshly encoded image. Never serve library scripts to the host."""
    from .bridge import Bridge
    from .specimen import guide_path
    try:
        from PIL import Image
    except ImportError:
        return
    bridge=Bridge(lib)
    groups={}
    for r in rows:
        if r["source"]!="builtin":
            continue
        key,layout=r["packageId"],r["layout"]
        from . import brandhouse,commerce
        if key in (brandhouse.KEY,commerce.KEY):
            images=(brandhouse if key==brandhouse.KEY else commerce).covers(r)
            if images:
                r["covers"]=images
            continue
        if (key,layout) not in groups:
            manifest,_=bridge.package(key)
            units=manifest["units"]
            path=guide_path(bridge,({"styleId":key},manifest,units,None,None),layout)
            groups[key,layout]=(path,{u["unitId"]:i for i,u in enumerate(units)})
        path,indices=groups[key,layout]
        images=[]
        for n in (1,2,3):
            jpg=path/"assets"/f'reference-{3*indices[r["unitId"]]+n}.jpg'
            if not jpg.is_file() or not jpg.resolve().is_relative_to(bridge.path.resolve()) or jpg.stat().st_size>4*1024**2:
                break
            try:
                stat=jpg.stat()
                images.append(_cover(jpg,stat.st_mtime_ns,stat.st_size))
            except (OSError, ValueError, Image.DecompressionBombError):
                break
        if images:
            r["covers"]=images

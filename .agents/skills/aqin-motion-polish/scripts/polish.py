"""独立口播导演工具与可选制作引擎。所有路径相对调用目录。"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import director_core as core
import engine_bridge as bridge
import screen


def parser():
    app=argparse.ArgumentParser(description=__doc__)
    commands=app.add_subparsers(dest="action",required=True)
    def native(name):
        sub=commands.add_parser(name)
        sub.add_argument("--engine",choices=("auto","standalone",*bridge.ADAPTERS),default="auto")
        sub.add_argument("--repo",help="指定本机制作引擎仓库")
        return sub
    native("capabilities")
    sub=commands.add_parser("plan")
    sub.add_argument("--srt",required=True)
    sub.add_argument("--video",help="绑定原片摘要")
    sub.add_argument("--fps",type=int,default=60)
    sub.add_argument("--library")
    sub.add_argument("--subject",default="")
    sub.add_argument("--out",required=True)
    sub=commands.add_parser("check")
    sub.add_argument("--plan",required=True)
    sub.add_argument("--out")
    sub=commands.add_parser("shortlist")
    for key in ("plan","library","entity","out"):
        sub.add_argument("--"+key,required=True)
    for key in ("watch","review"):
        sub=commands.add_parser(key) if key=="watch" else native(key)
        sub.add_argument("--plan" if key=="watch" else "--snapshot",required=True)
        sub.add_argument("--video",required=True)
        sub.add_argument("--reference")
        sub.add_argument("--out",required=True)
        sub.add_argument("--watch",required=key=="watch",help="本地回看页 .html")
    sub=native("route")
    sub.add_argument("--workspace",required=True)
    sub.add_argument("--brief",required=True)
    sub.add_argument("--out")
    sub=native("create")
    sub.add_argument("--brief",help="本期分段选镜或 07 数量与字段 JSON")
    sub.add_argument("--template",help="已提炼的目录模板，与本期 brief 一起使用")
    sub.add_argument("--asset",action="append",default=[],metavar="名称=文件")
    sub.add_argument("--repair-basic",help="本次已确认空白窗口 JSON")
    sub.add_argument("--ofl-font",help="已核实授权的字幕 TTF")
    sub.add_argument("--exact-font-sha256")
    sub.add_argument("--no-signature",action="store_true")
    sub.add_argument("--video",required=True)
    sub.add_argument("--workspace",required=True)
    sub.add_argument("--name")
    sub.add_argument("--subject",default="")
    sub.add_argument("--source-page")
    sub.add_argument("--remember-footage",action="store_true")
    sub.add_argument("--quality-target",type=int,default=85)
    sub.add_argument("--cutaway",action="append",default=[])
    inputs=sub.add_mutually_exclusive_group()
    inputs.add_argument("--srt")
    inputs.add_argument("--plan")
    music=sub.add_mutually_exclusive_group()
    music.add_argument("--music")
    music.add_argument("--no-music",action="store_true")
    music.add_argument("--keep-mix",action="store_true")
    for name in ("status","preview","rereview","export","listen","extract","propose","apply"):
        sub=native(name)
        sub.add_argument("--project",required=True)
        if name in ("preview","extract","propose"):
            sub.add_argument("--shot",type=int,required=True,help="镜号从 1 开始")
        if name in ("preview","listen","extract","propose"):
            sub.add_argument("--out",required=True)
        if name in ("propose","apply"):
            mode=sub.add_mutually_exclusive_group(required=True)
            mode.add_argument("--segment",help="换镜的本期选镜与绑定 JSON")
            mode.add_argument("--upgrade",action="store_true",help="预览或确认目录组件的对象升级")
            sub.add_argument("--asset",action="append",default=[],metavar="名称=文件")
        if name=="apply":
            sub.add_argument("--saved",required=True,help="已对照确认的 proposal.json")
        if name=="export":
            sub.add_argument("--reference",help="动态回看的本地参考片")
    return app


def execute(args):
    a=vars(args).copy()
    action=a.pop("action")
    engine=a.pop("engine","auto")
    repo=a.pop("repo",None)
    if action=="capabilities":
        return bridge.capabilities(engine,repo)
    if action=="plan":
        out=a.pop("out")
        plan=core.build(**a)
        core.write(out,plan)
        return dict(out=out,**core.check(plan))
    if action in ("check","shortlist"):
        plan=core.read(args.plan)
        report=core.check(plan)
        if action=="shortlist":
            report=core.match(plan,core.read(args.library),args.entity)
        if args.out:
            core.write(args.out,report)
        return report
    if action in ("watch","review"):
        report=screen.run(engine,repo,**a)
        motion=report["motionReview"]
        return dict(out=args.out,watch=args.watch,frames=report["frames"],
                    windows=len(motion["windows"]),framesChecked=motion["framesChecked"],
                    alerts=len(motion["alerts"]),humanReview=motion["humanReview"])
    if a.get("shot",1)<1:
        raise ValueError("镜号从 1 开始")
    return bridge.call(engine,repo,action,a)


if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf8")
    try:
        result=execute(parser().parse_args())
        print(json.dumps(dict(protocol=bridge.API,ok=True,result=result),ensure_ascii=False,allow_nan=False))
    except (ValueError,OSError,RuntimeError,KeyError,TypeError) as exc:
        print(json.dumps(dict(protocol=bridge.API,ok=False,error=str(exc)),ensure_ascii=False))
        raise SystemExit(2)

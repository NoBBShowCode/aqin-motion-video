"""Local review page for an editorial plan or a rendered production revision."""
import argparse
import json
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
from director_core import digest,read,write


def write_watch(output, report, video, reference=None):
    # Local playback only. Keep arbitrary scene labels out of executable HTML.
    payload = dict(review=report["motionReview"],fps=report["fps"],revision=report["revision"],
                   video=video.resolve().as_uri(),reference=reference.resolve().as_uri() if reference else None,
                   files=report["files"])
    template = Path(__file__).with_name("watch.html").read_text("utf8")
    data = json.dumps(payload,ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf8") as fp:
        fp.write(template.replace("/*REVIEW_DATA*/",data))


def run(engine,repo,*,video,out,watch=None,reference=None,snapshot=None,plan=None):
    video=Path(video).resolve(strict=True)
    reference=Path(reference).resolve(strict=True) if reference else None
    out=Path(out)
    watch=Path(watch) if watch else None
    if out.exists():
        raise ValueError("报告已存在，请另选路径")
    if watch and (watch.exists() or watch.suffix.lower()!=".html" or watch.resolve()==out.resolve()):
        raise ValueError("请用新的独立 .html 路径保存回看页")
    if bool(plan)==bool(snapshot):
        raise ValueError("需要计划或工程快照中的一项")
    files={key:digest(path) for key,path in (("video",video),("snapshot",snapshot),
                                             ("plan",plan),("reference",reference)) if path}
    if plan:
        from plan_review import review_plan
        report=review_plan(read(plan),video,files)
        report["plan"]=Path(plan).name
    else:
        from engine_bridge import call
        report=call(engine,repo,"review",dict(video=str(video),snapshot=str(snapshot),
                                              reference=str(reference) if reference else None))
        report.update(snapshot=Path(snapshot).name,fps=read(snapshot)["canvas"]["fps"])
    report.update(video=video.name,files=files,reference=reference.name if reference else None)
    if watch:
        write_watch(watch,report,video,reference)
    write(out,report)
    return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo")
    for name in ("snapshot","video","reference","out"):
        ap.add_argument("--"+name,type=Path,required=name!="reference")
    ap.add_argument("--watch",type=Path,help="额外生成本机动态回看页（HTML），关联原成片")
    args=ap.parse_args()
    try:
        report=run("aqin2",**vars(args))
    except (ValueError,OSError,RuntimeError) as exc:
        ap.error(str(exc))
    motion=report["motionReview"]
    print("motion windows",len(motion["windows"]),"frames checked",motion["framesChecked"],
          "alerts",len(motion["alerts"]),"human review",motion["humanReview"])
    print("frames",report["frames"],"samples",len(report["samples"]),
          "warnings",report["issues"],"holds",len(report["lowMotion"]),"report",args.out)


if __name__=="__main__":
    main()

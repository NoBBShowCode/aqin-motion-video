"""Review an Aqin 2.0 export against a revision, optionally with a style reference."""
import argparse
import json
from pathlib import Path
import sys


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo",type=Path,default=Path.cwd())
    for name in ("snapshot","video","reference","out"):
        ap.add_argument("--"+name,type=Path,required=name!="reference")
    args=ap.parse_args()
    if args.out.exists():
        ap.error("报告已存在，请另选路径")
    if not (args.repo/"aqin2/polish/screening.py").is_file():
        ap.error("请用 --repo 指向带导演精修功能的 Aqin 2.0 仓库")
    sys.path.insert(0,str(args.repo.resolve()))
    from aqin2.polish.screening import review_cut
    state=json.loads(args.snapshot.read_text("utf-8-sig"))
    report=review_cut(state,args.video,args.reference)
    report.update(video=args.video.name,snapshot=args.snapshot.name,
                  reference=args.reference.name if args.reference else None)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",encoding="utf8") as fp:
        json.dump(report,fp,ensure_ascii=False,indent=2)
    print("frames",report["frames"],"samples",len(report["samples"]),
          "warnings",report["issues"],"holds",len(report["lowMotion"]),"report",args.out)


if __name__=="__main__":
    main()

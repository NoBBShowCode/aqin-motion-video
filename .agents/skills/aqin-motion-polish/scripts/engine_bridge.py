"""Versioned JSON boundary. Local adapters are registered here, never loaded from a plan."""
import json
from importlib import import_module
import os
from pathlib import Path
import subprocess
import sys

API = "motion-engine/1"
SCRIPTS = Path(__file__).resolve().parent
ADAPTERS = {"aqin2": "aqin_backend"}


def capabilities(engine, repo):
    info=dict(protocol=API, director=["plan","check","shortlist","watch"],
              engine="standalone",repo=None,python=sys.executable,available=[],
              detection="files",planSchema="motion-plan/1")
    if engine=="standalone":
        return info
    for name,module in ADAPTERS.items():
        if engine not in ("auto",name) or not (SCRIPTS/"adapters"/(module+".py")).is_file():
            continue
        adapter=import_module("adapters."+module)
        found=adapter.discover(repo)
        if found:
            return dict(info,engine=name,**found)
    if engine!="auto" or repo:
        raise ValueError(f"未找到指定的制作引擎 {engine}，请核对适配器和 --repo")
    return info


def call(engine,repo,action,params):
    info=capabilities(engine,repo)
    if action not in info["available"]:
        if info["repo"]:
            raise ValueError(f"当前引擎缺少 {action}，请核对 Aqin 2.1 接口")
        raise ValueError(f"{action} 需要制作引擎。独立模式支持 plan、check、watch 和素材筛选。")
    # The engine has its own interpreter and dependencies. Keep Unicode and exceptions out
    # of the transport framing. Never retry a failed write against a different workspace.
    request=dict(protocol=API,action=action,params=params,repo=info["repo"])
    adapter=SCRIPTS/"adapters"/(ADAPTERS[info["engine"]]+".py")
    proc=subprocess.run([info["python"],"-I","-B","-X","utf8",str(adapter)],
                        input=json.dumps(request,ensure_ascii=False),stdout=subprocess.PIPE,
                        encoding="utf8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:
        reply=json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError(f"引擎没有返回有效 JSON，退出码 {proc.returncode}") from exc
    if reply.get("protocol")!=API:
        raise RuntimeError("引擎接口版本不匹配")
    if proc.returncode or not reply.get("ok"):
        raise RuntimeError(reply.get("error","引擎执行失败"))
    return reply["result"]

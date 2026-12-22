"""aqin CLI and aqin-engine stdio service. No write/approval RPC outside draft scope."""
import argparse
import json
import sys
from pathlib import Path
from .gateway import Engine

STRING={"type":"string"}
IDS={"type":"array","items":STRING}
INT={"type":"integer"}
TOOLS={
    "context get":("aqin_get_selection_context","Read authorized scenes, evidence, assets and locks.",{},[]),
    "motion plan":("aqin_plan_motions","Rank atomic scenes across the complete native catalog.",
                   dict(brief=dict(type="object")),["brief"]),
    "motion search":("aqin_search_motions","Match intent and reuse capacity against local Motion assets.",
        dict(intentQuery=STRING,layout={"enum":["portrait","landscape"]},itemCount={"type":["integer","object"]},
             durationFrames=INT,limit=INT,tag=STRING,capabilityMin=STRING,followingFrames=INT,
             previous=STRING,following=STRING),[]),
    "draft patch":("aqin_propose_draft_patch","Propose a draft. Use the base revision and fingerprint from context.",
        dict(baseRevisionId=STRING,targetSceneIds=IDS,fingerprint=STRING,rationale=STRING,
             operations=dict(type="array",items=dict(type="object",properties=dict(
                 op={"enum":["set","replace"]},sceneId=STRING,nodeId=STRING,subObjectId=STRING,prop=STRING,value={}),
                 required=["op","sceneId","prop","value"],additionalProperties=False))),
        ["baseRevisionId","targetSceneIds","operations"]),
    "draft check":("aqin_check_draft","Audit draft determinism and geometry.",dict(draftId=STRING),["draftId"]),
    "draft preview":("aqin_render_seam_preview","Generate local before/after seam clips and stills.",
        dict(draftId=STRING,sceneId=STRING,paddingSeconds={"type":"number"}),["draftId","sceneId"])
}
SCHEMAS=[dict(name=name,description=desc,inputSchema=dict(type="object",properties=dict(projectId=STRING,**props),
          required=required,additionalProperties=False)) for name,desc,props,required in TOOLS.values()]
VERSIONS=("2025-11-25","2025-06-18","2025-03-26","2024-11-05")


def send(data):
    print(json.dumps(data,ensure_ascii=False,allow_nan=False),flush=True)


def serve(engine):
    initialized=False
    for line in sys.stdin:
        ident=None
        try:
            request=json.loads(line)
            if not isinstance(request,dict) or request.get("jsonrpc")!="2.0":
                raise ValueError()
            if "id" not in request:
                continue
            ident=request["id"]
            method=request["method"]
            args=request.get("params",{})
            if method=="initialize":
                version=args.get("protocolVersion")
                result=dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                            serverInfo=dict(name="aqin-engine",version="2.0.0"),
                            capabilities={"tools":{"listChanged":False}})
                initialized=True
            elif method=="ping":
                result={}
            elif not initialized:
                send(dict(jsonrpc="2.0",id=ident,error=dict(code=-32002,message="Not initialized")))
                continue
            elif method=="tools/list":
                result={"tools":SCHEMAS}
            elif method=="tools/call":
                if args["name"] not in {s["name"] for s in SCHEMAS}:
                    raise ValueError()
                value=engine.call(args["name"],args.get("arguments",{}))
                result=dict(isError=not value["ok"],structuredContent=value,
                            content=[dict(type="text",text=json.dumps(value,ensure_ascii=False))])
            else:
                send(dict(jsonrpc="2.0",id=ident,error=dict(code=-32601,message="Unknown method")))
                continue
            send(dict(jsonrpc="2.0",id=ident,result=result))
        except (KeyError,TypeError,ValueError,AttributeError) as exc:
            code=-32700 if isinstance(exc,json.JSONDecodeError) else -32602
            send(dict(jsonrpc="2.0",id=ident,error=dict(code=code,message="Invalid request or parameters")))


def main():
    for stream in (sys.stdin,sys.stdout):
        stream.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(prog="aqin")
    parser.add_argument("--project",type=Path,required=True)
    parser.add_argument("command",nargs="+")
    parser.add_argument("--json",default="{}",help="JSON object or - for stdin")
    args=parser.parse_args()
    command=" ".join(args.command)
    try:
        engine=Engine(args.project)
        if command=="stdio":
            return serve(engine)
        if command not in TOOLS:
            parser.error("expected stdio or "+", ".join(TOOLS))
        result=engine.call(TOOLS[command][0],json.loads(sys.stdin.read() if args.json=="-" else args.json))
    except (OSError,ValueError,KeyError):
        if command=="stdio":
            print("Invalid project",file=sys.stderr)
            return 1
        result={"ok":False,"error":{"code":"invalid-project-or-input"}}
    send(result)
    return 0 if result["ok"] else 1


if __name__=="__main__":
    sys.exit(main())

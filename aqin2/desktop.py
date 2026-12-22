"""One loopback-only authenticated desktop session."""
import argparse
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
from urllib.parse import urlsplit, parse_qsl

from .gateway import Refusal
from .host import Desktop, status
from .storage import canonical

HERE=Path(__file__).parent.resolve()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def auth(self):
        headers=self.headers
        origin=self.server.origin
        return (headers.get_all("Host")==[origin[7:]] and
                headers.get_all("Origin",[]) in ([],[origin]) and
                headers.get("Sec-Fetch-Site","none") in ("none","same-origin") and
                len(headers.get_all("Authorization",[]))==1 and
                secrets.compare_digest(headers["Authorization"].encode(),"Bearer ".encode()+self.server.token.encode()))

    def start(self,code,mime,length=None):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'nonce-"+self.nonce+
                         "' blob:; font-src blob:; style-src 'unsafe-inline'; img-src data: blob:; media-src blob:; connect-src 'self' blob:; "
                         "frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
        if length is not None:
            self.send_header("Content-Length",str(length))
        self.end_headers()

    def reply(self,value,code=200):
        data=canonical(value)
        self.start(code,"application/json; charset=utf-8",len(data))
        self.wfile.write(data)

    def events(self,center):
        self.start(200,"text/event-stream; charset=utf-8")
        last=None
        for i in range(120):
            if self.server.stopping.is_set():
                return
            body=canonical(status(center))
            if body!=last or i%15==0:
                self.wfile.write(b"data: "+body+b"\n\n")
                self.wfile.flush()
                last=body
            self.server.stopping.wait(.45)

    def handle_api(self):
        self.nonce=secrets.token_hex(16)
        if not self.auth():
            return self.reply({"error":"forbidden"},403)
        url=urlsplit(self.path)
        query=dict(parse_qsl(url.query))
        host=self.server.desktop
        if self.command=="GET":
            if url.path=="/":
                html=(HERE/"web/index.html").read_text(encoding="utf-8")
                icon=b64encode((HERE/"web/aqin.svg").read_bytes()).decode("ascii")
                html=html.replace("__AQIN_ICON__","data:image/svg+xml;base64,"+icon)
                for marker,ext in (("/*CSS*/","css"),("/*JS*/","js")):
                    parts=[(HERE/"web"/(name+"."+ext)).read_text(encoding="utf-8") for name in (("main","studio","precision") if ext=="css" else ("studio","live","transform","precision","timeline","main"))]
                    html=html.replace(marker,"\n".join(parts))
                body=html.replace("__NONCE__",self.nonce).replace("__TOKEN__",self.server.token).encode()
                self.start(200,"text/html; charset=utf-8",len(body))
                self.wfile.write(body)
                return
            if url.path=="/events":
                return self.events(host.center(query["pid"]))
            if url.path=="/media":
                path=host.media(query)
                with path.open("rb") as f:
                    self.start(200,mimetypes.guess_type(path)[0] or "application/octet-stream",path.stat().st_size)
                    shutil.copyfileobj(f,self.wfile)
                return
        if self.command=="POST" and url.path.startswith("/api/"):
            size=int(self.headers["Content-Length"])
            if url.path=="/api/upload":
                return self.reply(host.upload(self.rfile,size,query["ext"]))
            if not 0<size<=2**20 or self.headers.get_content_type()!="application/json":
                return self.reply({"error":"invalid-body"},400)
            data=json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(data,dict):
                return self.reply({"error":"object-required"},400)
            return self.reply(host.api(url.path[5:],data))
        self.reply({"error":"not-found"},404)

    def request_api(self):
        try:
            self.handle_api()
        except (ConnectionError,TimeoutError):
            pass
        except Refusal as error:
            self.reply(dict(error=error.code,**error.details),409)
        except subprocess.SubprocessError as error:
            self.reply({"error":str(getattr(error,"stderr",None) or error)[:350]},422)
        except Exception as error:
            self.reply({"error":str(error)[:350] or type(error).__name__},422)

    do_GET=do_POST=do_OPTIONS=do_HEAD=do_PUT=do_DELETE=request_api


class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    def __init__(self,workspace):
        super().__init__(("127.0.0.1",0),Handler)
        self.origin="http://127.0.0.1:"+str(self.server_port)
        self.token=secrets.token_urlsafe(32)
        self.desktop=Desktop(workspace)
        self.stopping=threading.Event()

    def server_close(self):
        if hasattr(self,"stopping"):
            self.stopping.set()
            self.desktop.close()
        super().server_close()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true",help="Open a headless application window and verify authenticated startup")
    parser.add_argument("--motion",action="store_true",help="Open the Motion template library directly")
    parser.add_argument("--workspace",type=Path,default=Path.home()/"Aqin")
    parser.add_argument("--serve",action="store_true",help="Print one session descriptor on private stdout, stop on stdin EOF")
    args=parser.parse_args()
    # Do not let FFmpeg inherit a live control pipe, including through v1 helpers.
    if args.serve:
        control=os.fdopen(os.dup(0),"rb")
        with open(os.devnull,"rb") as null:
            os.dup2(null.fileno(),0)
        if os.name=="nt":
            import ctypes, msvcrt
            ctypes.windll.kernel32.SetStdHandle(-10,ctypes.c_void_p(msvcrt.get_osfhandle(0)))
    with Server(args.workspace) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        session=canonical(dict(origin=server.origin,token=server.token,check=args.check,motion=args.motion))
        try:
            if args.serve:
                print(session.decode(),flush=True)
                with control:
                    control.readline()
            else:
                subprocess.run(["node",str(HERE/"desktop.mjs")],input=session.decode(),encoding="utf-8",check=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        finally:
            server.shutdown()
            thread.join()


if __name__=="__main__":
    main()

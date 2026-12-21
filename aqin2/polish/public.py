"""Optional public HTTPS page importer. No uploads, credentials, inherited proxies or transcript queries."""
from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPException
import ipaddress
from pathlib import Path
import re
import socket
import ssl
from time import monotonic
from urllib.parse import urljoin, urlsplit, urldefrag

from .footage import IMAGES, VIDEO, TYPES


def address(url):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.port not in (None,443) or u.username is not None:
        raise ValueError("仅支持公开 HTTPS 页面")
    return u


def fetch(url, limit, deadline, hosts):
    for _ in range(3):
        u=address(url)
        if u.hostname not in hosts or monotonic()>=deadline:
            raise ValueError("页面域名或时间超限")
        # Resolve once and connect directly to the checked public address, including redirects.
        ips=[row[4][0] for row in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)]
        if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast for ip in ips):
            raise ValueError("不读取内网地址")
        timeout=max(.2,min(7,deadline-monotonic()))
        with socket.create_connection((ips[0],443),timeout=timeout) as sock:
            context=ssl.create_default_context()
            conn=HTTPSConnection(u.hostname,timeout=timeout,context=context)
            try:
                conn.sock=context.wrap_socket(sock,server_hostname=u.hostname)
                conn.request("GET", (u.path or "/")+("?"+u.query if u.query else ""),
                             headers={"User-Agent":"Aqin/2.0 media preview","Accept-Encoding":"identity"})
                r=conn.getresponse()
                if r.status in (301,302,303,307,308):
                    url=urljoin(url,r.getheader("Location",""))
                    continue
                if r.status!=200:
                    raise ValueError("页面未返回媒体")
                data=bytearray()
                while len(data)<=limit and monotonic()<deadline:
                    chunk=r.read(65536)
                    if not chunk:
                        return url,r.getheader("Content-Type","").split(";")[0],bytes(data)
                    data.extend(chunk)
                raise ValueError("素材过大或下载超时")
            finally:
                conn.close()
    raise ValueError("跳转次数过多")


class Gallery(HTMLParser):
    def __init__(self,page):
        super().__init__()
        self.page=page
        self.media={}

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        primary=tag=="meta" and a.get("property") in ("og:image","og:video")
        if tag not in ("img","source","video") and not primary:
            return
        for field in (["content"] if primary else ["src","data-src","poster"]):
            if not a.get(field):
                continue
            link=urldefrag(urljoin(self.page,a[field]))[0]
            path=urlsplit(link).path
            if Path(path).suffix.lower() not in IMAGES|{".mp4",".webm"}:
                continue
            label=(a.get("alt") or a.get("title") or Path(path).stem)[:140]
            if re.search(r"avatar|sprite|icon|tracking|banner|支付|支付方式|旗帜",label,re.I):
                continue
            if primary or any(r.search(label) for r in TYPES.values()):
                self.media.setdefault(link,(label,primary))


def collect(pool,url):
    # One explicitly selected page. Candidates are stored as files only inside this new project.
    deadline=monotonic()+28
    errors=(OSError,ValueError,HTTPException,UnicodeError)
    try:
        root=address(url).hostname.removeprefix("www.")
        page,mime,body=fetch(url,5*1024**2,deadline,{root,"www."+root})
        if mime!="text/html":
            raise ValueError("需要 HTML 网页")
        parser=Gallery(page)
        parser.feed(body.decode("utf8","replace"))
        parser.close()
    except errors:
        pool.log.append(dict(issue="未能读取公开素材页，已保留本地选镜"))
        return
    import tempfile
    pool.temp=tempfile.TemporaryDirectory()
    allowed={root,"www."+root,"cdn."+root,"images."+root,"cdn.shopify.com"}
    for i,(link,(label,primary)) in enumerate(list(parser.media.items())[:10]):
        if monotonic()>=deadline:
            break
        try:
            ext=Path(address(link).path).suffix.lower()
            target,mime,data=fetch(link,(24 if ext in VIDEO else 6)*1024**2,deadline,allowed)
            if (mime not in ("image/jpeg","image/png","image/webp","video/mp4","video/webm")
                    or len(data)<4096):
                continue
            # Reject text playlists and masquerading local references before invoking a decoder.
            if not (data.startswith((b"\x89PNG\r\n\x1a\n",b"\xff\xd8\xff",b"\x1aE\xdf\xa3"))
                    or data[8:12]==b"WEBP" or data[4:8]==b"ftyp"):
                continue
            path=Path(pool.temp.name)/(str(i)+ext)
            path.write_bytes(data)
            pool.add(path,dict(label=label,subject=pool.subject,role="product" if primary else "auto",
                               start=0,source=target,page=page,origin="page",rights="发布前核实授权与内容"))
        except errors:
            continue
    if not any(row["origin"]=="page" for _,row in pool.cards):
        pool.log.append(dict(issue="网页没有可用的静态媒体标签，已保留本地选镜"))

"""Extract candidate URLs from saved HTML or rank checked clips for one episode.
Standard library only. Never downloads, approves rights, or edits a project.
"""
import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def web_url(base, raw):
    u = urldefrag(urljoin(base, raw.strip()))[0]
    parts = urlsplit(u)
    if parts.scheme in ("http", "https") and parts.hostname and not parts.username and not parts.password:
        return u


class MediaParser(HTMLParser):
    def __init__(self, url):
        super().__init__()
        self.page = url
        self.items = {}

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "meta":
            if (attrs.get("property") or attrs.get("name")) not in (
                "og:image", "og:video", "og:video:url", "twitter:image"
            ):
                return
            fields = ["content"]
        elif tag in ("img", "video", "source"):
            fields = ["src", "data-src", "poster", "srcset", "data-srcset"]
        else:
            return
        for key in fields:
            val = attrs.get(key) or ""
            # Skip embedded images and stylesheet data. Review dynamic galleries separately.
            if not val.strip() or val.lstrip().lower().startswith("data:"):
                continue
            candidates = re.split(r",\s+", val) if key.endswith("srcset") else [val]
            for part in candidates:
                if not part.strip():
                    continue
                url = web_url(self.page, part.split()[0])
                if url:
                    self.items.setdefault(url, dict(page=self.page, url=url, element=tag,
                                                   hint=(attrs.get("alt") or "")[:160]))


def match(story, library, entity):
    if not entity.strip() or library["entity"] != entity or (story.get("subject") and story["subject"]!=entity):
        raise ValueError("素材主体不一致，请分品牌运行")
    rows = story.get("shots") or story.get("lines")
    fps = story.get("fps", 60)
    if not rows or type(fps) is not int or fps <= 0 or library.get("fps") != fps:
        raise ValueError("分镜和素材清单需要相同的正整数 fps")
    clips = []
    ids = set()
    for c in library["clips"]:
        if c.get("checked") is not True or c.get("entity", entity) != entity:
            continue
        if not c.get("source") or c.get("kind") not in ("video", "image", "illustration"):
            raise ValueError("已核对素材必须有来源和类型")
        if not c.get("id") or c["id"] in ids:
            raise ValueError("候选片段需要独立 id")
        ids.add(c["id"])
        if c["kind"] == "video" and not (0 <= c["inFrame"] < c["outFrame"]):
            raise ValueError("视频源区间无效")
        if not isinstance(c.get("tags"), list) or not all(isinstance(x, str) and x.strip() for x in c["tags"]):
            raise ValueError("tags 应为短语数组")
        clips.append(c)
    out = []
    for ix, s in enumerate(rows):
        duration = s["endFrame"] - s["startFrame"]
        if duration <= 0:
            raise ValueError("镜头时长无效")
        ranked = []
        if s.get("entity", entity) == entity:
            for c in clips:
                if c["kind"] == "video" and c["outFrame"]-c["inFrame"] < duration:
                    continue
                hits = sorted({t.strip().casefold() for t in c["tags"] if t.strip().casefold() in s["text"].casefold()})
                if hits:
                    score = sum(len(t) ** 1.4 for t in hits if not any(t != k and t in k for k in hits))
                    ranked.append(dict(id=c["id"], kind=c["kind"], source=c["source"],
                                       inFrame=c.get("inFrame", 0), hits=hits, score=round(score, 3),
                                       rights=c.get("rights", "未核实")))
        ranked.sort(key=lambda v: (-v["score"], v["id"]))
        out.append(dict(index=ix, startFrame=s["startFrame"], endFrame=s["endFrame"],
                        text=s["text"], candidates=ranked[:4]))
    return dict(entity=entity, fps=fps, review="pending", shots=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    collect = commands.add_parser("extract")
    collect.add_argument("page")
    collect.add_argument("html", type=Path)
    pick = commands.add_parser("match")
    pick.add_argument("story")
    pick.add_argument("library")
    pick.add_argument("--entity", required=True)
    for sub in (collect, pick):
        sub.add_argument("--out", required=True, type=Path)
    a = parser.parse_args()
    if a.action == "extract":
        if not web_url("", a.page):
            parser.error("page 需要原始网页 URL")
        p = MediaParser(a.page)
        p.feed(a.html.read_text(encoding="utf-8-sig", errors="replace"))
        p.close()
        result = list(p.items.values())
    else:
        result = match(read(a.story), read(a.library), a.entity)
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

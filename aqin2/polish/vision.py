"""Optional, CPU-only visual search. Model inference never sends episode data off device."""
import json
import os
import re
import sys
from pathlib import Path

import cv2
import numpy as np

HOME = Path(os.environ.get("AQIN_VISION_HOME") or
            Path(os.environ.get("LOCALAPPDATA", Path.home()/".cache"))/"Aqin"/"vision")
PROMPTS = {
    "product": "a commercial studio photo of a product and its packaging",
    "part": "a macro photograph of separate parts of a product on a white background",
    "operation": "a person using a product with their hands at work",
    "event": "a group of people together at a community event",
    "design": "a pencil sketch of a product on paper",
    "brand": "a close up of a company logo",
    "camera": "a photographer holding a camera",
    "other": "a landscape with sky and trees",
}


def tokens(prompt, vocab, ranks):
    """CLIP word merges for the fixed ASCII photo prompts only."""
    seq = [49406]
    for word in re.findall("[a-z]+", prompt.lower()):
        out = [*word[:-1], word[-1]+"</w>"]
        while len(out) > 1:
            pairs = list(zip(out, out[1:]))
            best = min(pairs, key=lambda v: ranks.get(v, 10**9))
            if best not in ranks:
                break
            merged = []
            j = 0
            while j < len(out):
                if tuple(out[j:j+2]) == best:
                    merged.append("".join(best))
                    j += 2
                else:
                    merged.append(out[j])
                    j += 1
            out = merged
        seq.extend(vocab[w] for w in out)
    return seq[:76]+[49407]


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def decode_image(path):
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("素材解码失败")
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.dtype != np.uint8:
        img = cv2.convertScaleAbs(img, alpha=255/np.iinfo(img.dtype).max)
    return img


class Vision:
    def __init__(self, prompts=None):
        deps = HOME/("py%d%d" % sys.version_info[:2])
        if deps.is_dir() and str(deps) not in sys.path:
            sys.path.append(str(deps))
        import onnxruntime as ort
        config = ort.SessionOptions()
        config.intra_op_num_threads = 2
        config.inter_op_num_threads = 1
        def session(name):
            return ort.InferenceSession(str(HOME/name), config, providers=["CPUExecutionProvider"])
        self.new = session
        model = json.loads((HOME/"tokenizer.json").read_bytes())["model"]
        ranks = {tuple(pair.split()): i for i, pair in enumerate(model["merges"])}
        self.prompts = {**PROMPTS, **(prompts or {})}
        txt = session("text_model_quantized.onnx")
        vectors = []
        for prompt in self.prompts.values():
            ids = np.array([tokens(prompt, model["vocab"], ranks)], np.int64)
            vectors.append(txt.run(None, {"input_ids": ids})[0][0])
        self.text = unit(np.array(vectors))
        self.image = session("vision_model_quantized.onnx")
        self.net = None

    def classify(self, image):
        h, w = image.shape[:2]
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        z = 224/min(w, h)
        arr = cv2.resize(rgb, (round(w*z),round(h*z)), interpolation=cv2.INTER_CUBIC)
        x, y = (arr.shape[1]-224)//2, (arr.shape[0]-224)//2
        rgb = arr[y:y+224, x:x+224].astype(np.float32)/255
        rgb -= [.48145466, .4578275, .40821073]
        rgb /= [.26862954, .26130258, .27577711]
        vec = self.image.run(None, {"pixel_values":rgb.transpose(2,0,1)[None]})[0]
        scores = self.text @ unit(vec)[0]
        return {k:round(float(v),5) for k,v in zip(self.prompts,scores)}

    def scan(self, path, start, total, count=12):
        """A bounded set of decoded frames at project-clock source positions."""
        if total is None:
            frames = [0]
            cap = None
        else:
            n = min(count, max(1, (total-start)//40))
            frames = np.linspace(start,max(start,total-24),n,dtype=int).tolist()
            cap = cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
        samples = []
        try:
            previous = None
            for frame in frames:
                if cap is None:
                    raw = decode_image(path)
                    im = raw[:,:,:3]
                else:
                    cap.set(cv2.CAP_PROP_POS_MSEC,frame*1000/60)
                    ok, im = cap.read()
                    if not ok:
                        continue
                h,w = im.shape[:2]
                if min(h,w)<32 or max(w,h)>10*min(w,h):
                    continue
                thumb = cv2.resize(im,(112,112),interpolation=cv2.INTER_AREA)
                gray = cv2.cvtColor(thumb,cv2.COLOR_BGR2GRAY)
                delta = 0 if previous is None else round(float(cv2.absdiff(thumb,previous).mean()),1)
                previous = thumb
                sharp = round(float(cv2.Laplacian(gray,cv2.CV_32F).var()),1)
                blank = gray.std()<5 or gray.mean()<8
                scores = {} if blank else self.classify(im)
                samples.append(dict(frame=frame,quality=sharp,blank=bool(blank),change=delta,
                                    scores=scores,role=max(scores,key=scores.get) if scores else "blank"))
        finally:
            if cap is not None:
                cap.release()
        return samples

    def layers(self,path):
        """Return source-space RGBA layer candidates and bounds. Never infer occluded pixels."""
        image = decode_image(path)
        h,w = image.shape[:2]
        if w*h > 16000000:
            return []
        bgr = image[:,:,:3]
        if image.shape[-1] == 4 and (image[:,:,3]<15).mean()>.08:
            alpha = image[:,:,3].copy()
        else:
            if self.net is None:
                self.net = self.new("u2netp.onnx")
            rgb = cv2.resize(bgr[:,:,::-1],(320,320)).astype(np.float32)
            rgb /= max(float(rgb.max()),1.)
            rgb -= [.485,.456,.406]
            rgb /= [.229,.224,.225]
            mask = self.net.run(["1959"],{"input.1":rgb.transpose(2,0,1)[None]})[0][0,0]
            if np.ptp(mask)<.2:
                return []
            alpha = cv2.resize(np.uint8(np.clip((mask-.10)*310,0,255)),(w,h),interpolation=cv2.INTER_CUBIC)
        ratio = (alpha>120).mean()
        if ratio < .018 or ratio > .92:
            return []
        _,labels,stats,_ = cv2.connectedComponentsWithStats((alpha>40).astype(np.uint8),8)
        keep = sorted(range(1,len(stats)),key=lambda i:-int(stats[i,4]))
        out = []
        for i in keep[:6]:
            x,y,b,l,area = map(int, stats[i])
            if area<w*h*.007 or min(b,l)<12:
                continue
            cut = np.where(labels[y:y+l,x:x+b]==i,alpha[y:y+l,x:x+b],0).astype(np.uint8)
            rgba = np.dstack((bgr[y:y+l,x:x+b],cut))
            out.append((dict(box=[x,y,b,l],size=[w,h],area=round(area/(w*h),5)),
                        cv2.imencode(".png",rgba)[1].tobytes()))
        return out


def pick(samples, roles, start, duration, total, fixed=False):
    """Return a candidate IN and relevance, respecting fixed offsets and a full duration."""
    best = None
    for s in samples:
        if s["blank"]:
            continue
        pos = start if fixed or total is None else max(start,min(total-duration,s["frame"]-duration//3))
        if total is not None and (pos+duration>total or not pos<=s["frame"]<pos+duration):
            continue
        inside = [z for z in samples if pos<=z["frame"]<pos+duration]
        if any(z["blank"] for z in inside):
            continue
        def relevance(z):
            return max((z["scores"].get(k,-1) for k in roles),default=0.)
        value = .6*relevance(s)+.4*np.mean([relevance(z) for z in inside])
        value -= .012*sum(z["change"]>43 for z in inside[1:])
        value += min(.006,s["quality"]*.00002)
        if best is None or value>best["similarity"]:
            best = dict(start=pos, frame=s["frame"], similarity=round(float(value),5), role=s["role"])
    return best

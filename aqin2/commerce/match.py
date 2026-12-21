"""Conservative Chinese speech-to-slots matcher. No example values are used here."""
import re
from . import KEY,SPECS,contract,parse

EDGE=" \t，。！!.,、；：:“”「」"
NEGATIVE=re.compile(r"并非|不是|不会|不再|不能|不一定|不建议|不要|不想|别再|别忘|没有|没能|不等于|未必|假设|如果|假如|也许|未达|否认|传闻|据说|谣言|尚未|未曾|能否|吗[。！？]?|[?？]")
APPROX=re.compile(r"不到|至少|最多|超过|低于|高于|约|左右|接近|多达|仅有|以上|以下|几乎|将近|不足|大概|预计|预测|预估|估计|可能|有望|近\d|最高|最低|不少于|上限|下限")
NUM=r"(?:\d+(?:\.\d+)?|[一二两三四五六七八九十百零点]+)"
PRICES=re.compile(r"(?P<name>[^，。、,:：!?？；\d¥￥]{1,16}?)(?:的?价格是|售价为?|定价为?|卖到?|只要|每份|每杯|一份|一杯|是|为)?(?P<price>"+NUM+r"(?:到"+NUM+r")?(?:元|块钱|块))")
ROUND=re.compile(r"((?:\d{4}年)?(?:\d{1,2}|[一二三四五六七八九十]+)月|\d{4}年)(?:份)?(?:完成了?|获得了?|拿到|启动|进行)?(种子轮|天使轮|Pre[- ]?[A-F]轮|[A-F]\+?轮|战略融资|首轮融资|第二轮融资|第三轮融资)",re.I)
RATE=re.compile(r"(?:(?:百分之)?"+NUM+r"[%％]?(?:到|至|[-–—~])(?:百分之)?"+NUM+r"[%％]?|百分之"+NUM+r"|"+NUM+r"[%％])")
CTA=re.compile(r"关注(?:我|我们|这个账号|一下)?|订阅|点赞|收藏|转发|评论区(?:留言|聊聊|见|讨论)")
# Representative swatches, never inferred brand hex codes. The second band
# carries white text, so place light swatches first in unordered colour pairs.
SWATCHES={"红":"#F32432","蓝":"#1460D6","黑":"#414652","白":"#FAF8F1",
          "黄":"#FFD144","绿":"#12835F","橙":"#EA681D","紫":"#884AC9",
          "粉":"#FFA0BF","金":"#EBC66D","银":"#CDD4E2","灰":"#717884","棕":"#995E42"}
COLORS=re.compile("["+"".join(SWATCHES)+"]色?")
COLOR_CONTEXT=re.compile(r"品牌色|品牌配色|配色|标志色|主色调?|品牌视觉|标识|招牌颜色|色彩|颜色|logo",re.I)
INVITE=re.compile(r"^(?:最后|大家|喜欢.{0,7}的话|感兴趣.{0,5}|请大家|那就|欢迎大家|记得|请|欢迎|别忘了|麻烦|可以|帮忙|[，,。 ])*(?:关注(?:我(?:们)?|一下|这个账号)?(?=$|[，,。！!、哦呀吧和]|点赞|收藏|下期)|点个赞|点赞|收藏|订阅|评论区(?:留言|聊聊|见|讨论))")


def identity(t):
    marker=COLOR_CONTEXT.search(t)
    if marker and marker.end()==len(t) and marker.start()>0:
        phrase=t[:marker.start()]
    elif marker:
        phrase=re.sub(r"^(?:主要是|主要|是|选用|使用|用了?|采用|为|有|分别是|：|[，, ])+","",t[marker.end():])
    elif re.fullmatch("红蓝(?:两色|双色)?",t):
        phrase=t
    else:
        return None
    phrase=re.sub(r"(?:两种颜色|两色|双色|组合|搭配)$","",phrase)
    if re.sub(r"[、和与加配及，, ]|搭配","",COLORS.sub("",phrase)):
        return None
    words=list(dict.fromkeys(COLORS.findall(phrase)))
    if not 1<=len(words)<=2:
        return None
    bright="白黄粉金银橙"
    if len(words)==2 and words[1][0] in bright:
        if words[0][0] in bright or re.search("分别|主色|辅色",t):
            return None
        words.reverse()
    shot=make("identity","品牌配色",[[v] for v in words])
    shot["params"].update(accent=SWATCHES[words[0][0]],blue=SWATCHES[words[1][0]] if len(words)>1 else "#28313D")
    return shot


def make(sid,heading,rows):
    if not heading or len(heading)>15 or not rows:
        return None
    items="、".join("|".join(row) for row in rows)
    try:
        if len(parse(sid,items))!=len(rows):
            return None
    except ValueError:
        return None
    return dict(unitId=KEY+":"+sid,params=dict(heading=heading,items=items),
                number=len(rows),reason=SPECS[sid][0]+" · "+str(len(rows))+" 项")


def parts(t):
    return [x.strip(EDGE) for x in re.split(r"、|，|,|；|以及|还有|然后|最后|再到|和|再(?=[^次])",t) if x.strip(EDGE)]


def identify(text,*,end=False):
    t=text.strip(EDGE)
    if not t or NEGATIVE.search(t) or re.search(r"[|｜<>\x00-\x1f]",t):
        return None
    if end and INVITE.search(re.sub("关注我们?的账号","关注这个账号",t)) and not re.search("关注我们?的(?:成本|收入|价格|利润|毛利|项目)|点赞数|收藏量|订阅量|关注度|收藏品|订阅费",t):
        words=list(dict.fromkeys(CTA.findall(t.replace("点个赞","点赞"))))
        return make("follow","下期见" if "下期见" in t else "保持联系",[[x] for x in words])
    if m:=re.search(r"毛利率|净利率|利润率|毛利水平|毛利区间",t):
        amounts=list(RATE.finditer(t))
        if len(amounts)!=1 or not re.search(r"[%％]|百分之",amounts[0][0]) or re.search(r"增长|提升|下降|降低|百分点|同比|环比|减少|下跌|增至|相比|亏损|下滑|负|(?<![\d%％])[-−]\s*(?:百分之|\d)",t):
            return None
        if APPROX.search(t) and not re.search(r"预计|预测|估计|预估",t):
            return None
        qualifier=re.search("行业预测|预计|预测|估计|预估",t)
        if qualifier and APPROX.search(t.replace(qualifier[0],"")):
            return None
        return make("margin","经营数据" if not qualifier else qualifier[0],[[m[0],amounts[0][0]]])
    if APPROX.search(t):
        return None
    if re.search(r"融资|天使轮|种子轮|[A-F]轮",t):
        matched=ROUND.findall(t)
        if matched:
            return make("rounds","融资时间线",[list(x) for x in matched])
    if re.search("领投|跟投|投资方|投资机构|投资人包括",t):
        result=[]
        for part in re.split("[，,。；]",t):
            if x:=re.fullmatch(r"(?:本轮|此次|这次)?(?:由|获得)?(.{2,14}?)(领投|跟投)",part):
                result.extend([v,x[2]] for v in parts(x[1]))
            elif x:=re.match(r"(?:投资方|投资机构|投资人|领投方|跟投方)(?:是|有|为|包括|分别是|：)(.+)",part):
                result.extend([v] for v in parts(x[1]))
        return make("backers","参与投资",result)
    if re.search(r"(?:元|块)",t) and not re.search("万元|亿元|成本|租金|工资|营收|利润|营收额|收入|预算|涨价|降价|便宜|涨了|省了|美元|欧元|日元|运费|一共|百分之|[~至–-]",t):
        tiered=bool(re.search("客单价|套餐|价格带|分档|档[位价]|单杯.*双杯|小杯.*大杯|入门.*进阶",t))
        pairs=[]
        for part in re.split("[，,、。；]",t):
            clean=re.sub(r"^(?:我们的?|产品|其中|比如|例如|一款|分别是|有|套餐分别是|价格带分为|客单价分为|分为|还有|和)+","",part)
            x=PRICES.fullmatch(clean)
            if x:
                name=x["name"].strip(EDGE)
                if name and not name.endswith(("到","至","或")):
                    pairs.append([name,x["price"]])
        if pairs and (len(pairs)>1 or re.search("售价|定价|卖|每杯|价格|只要|一份|一杯|单价|每份|元一",t)):
            return make("basket" if tiered and len(pairs)>1 else "offer",
                        "价格分档" if tiered and len(pairs)>1 else "单品价格",pairs)
    if x:=re.search(r"(?:SKU|品类|商品|产品|菜单|货架上|在售|主打|清单|产品线)(?:分别是|主要有|包括|包含|有|分为|是|如下|：|为)(.+)",t,re.I):
        return make("sku","商品清单",[[v] for v in parts(x[1])])
    if hit:=identity(t):
        return hit
    if x:=re.search(r"(?:门店|门头|店铺|招牌|新店|首店|店面)(?:一般)?(选址在|开在|坐落在|位于|写着|写的是|设在|主打|选在)(.{2,16})$",t):
        words=parts(x[2])
        return make("facade","门店招牌" if "写" in x[1] else "门店观察",[[v] for v in words])
    if x:=re.search(r"(?:流程|步骤|循环|闭环|路径|阶段)(?:是|为|包括|分为|分别是|：)(.+)",t):
        return make("steps","流程拆解",[[v] for v in parts(x[1])])
    if re.search(r"^先.{1,10}[，,]?再.{1,10}[，,]?最后",t):
        return make("steps","步骤拆解",[[v] for v in parts(t[1:])])
    if x:=re.search(r"^(?:有句话(?:说得好|说|叫)|他说|她说|记住这句话|换句话说|一句话总结|正如.{1,6}所说)[，,：:“ ]*(.+)",t):
        lines=[s.strip(EDGE) for s in re.split("[，,。；]",x[1]) if s.strip(EDGE)]
        return make("quote","一句话",[[v] for v in lines])
    return None


def choose(lines,i,frames,ready):
    """Consider up to four ASR cues. Do not split a quantity or infer a missing list."""
    if not ready or i==0:
        return None
    prev=lines[i-1]["text"].rstrip("，, ")
    if (NEGATIVE.search(prev) or APPROX.search(prev)) and not prev.endswith(("。","！","？","!","?")):
        return None
    start=lines[i]["startFrame"]
    winner=None
    for j in range(i+1,min(len(lines),i+4)+1):
        last=lines[j-1]
        if j>i+1 and (lines[j-2]["text"].endswith(("。","？","！","!","?")) or
                      last["startFrame"]-lines[j-2]["endFrame"]>24):
            break
        end=lines[j]["startFrame"] if j<len(lines) else frames
        if end-start>480 or end-last["endFrame"]>45:
            break
        t="".join(c["text"] for c in lines[i:j])
        if j>i+1 and not re.search("价格|品类|商品|元|配色|颜色|标识|定价|融资|轮|毛利|净利|利润率|步骤|流程|先|引语|句话|关注|订阅|领投|跟投|价格带|菜单|SKU|门店|招牌",lines[i]["text"],re.I):
            break
        if j<len(lines) and not last["text"].endswith(("。","！","？")) and re.match(r"^(?:以上|以下|左右|只是|并非|是假设|是预测|才怪|其实不)",lines[j]["text"]):
            continue
        hit=identify(t,end=j==len(lines))
        if not hit:
            continue
        sid=hit["unitId"].split(":")[1]
        if sid not in ready or (j==len(lines) and sid!="follow"):
            continue
        if j<len(lines) and (frames-end<50 or last["text"].endswith(("、","和","到","至"))):
            continue
        if end-start<max(contract(sid)["minFrames"],len(t)*4):
            continue
        if winner and (winner[0]["unitId"]!=hit["unitId"] or hit["number"]<=winner[0]["number"]):
            continue
        winner=hit,j,end
    return winner

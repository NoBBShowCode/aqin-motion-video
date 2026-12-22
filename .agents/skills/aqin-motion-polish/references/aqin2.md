# Aqin 2.1 实作

先按[2.1 按需制作](production21.md)选择流程。下文保留原生制作与原创镜头方法。精修新口播先按 [导演精修与审片](director.md) 准备视觉模型并检查分镜。

## 准备本期工程

先按[统一接口](interface.md)确认实际仓库、解释器和用户选择的工作区。核对仓库约定、Python、FFmpeg/ffprobe、Chrome、Node、空间、源片尺寸、帧率、声道和颜色。对新片另建项目，源片和历史工程保持可用。使用已存在的工作台工程时优先从源码和原始素材创建副本，复核项目标识与当前版本。不要直接覆盖项目快照。

下面的 PowerShell 示例从仓库根目录执行。路径变量由助手从本期输入取得。工具可显式调用，无需用户手工填写配置。

```powershell
$skill = (Resolve-Path -LiteralPath '.agents/skills/aqin-motion-polish').Path
$python = '.venv/Scripts/python.exe'
$env:PYTHONPATH = "$pwd;$skill/scripts"
& $python "$skill/scripts/polish.py" create --video $inputVideo --workspace "$env:USERPROFILE/Aqin" --name $title
```

已有完整工程时跳过自动初剪。首次离线模型缺失可查看 aqin2/setup_asr.py 与本机说明。可追加 --srt 已校正的源轴字幕，配乐参数按需选择 --music 文件、--keep-mix 或 --no-music。保留原混音时不要再加第二层配乐。检查自动初剪的 timeline/speech.json、storyboard.json、faces.json 与画面。自动初剪只提供起点。

## 先固定台词和声画映射

- 按 60fps 整数帧记录左闭右开区间 [a,b)。源素材原始采样率与工程帧率可不同。切点从实听、波形低能量处和语义边界共同选取。不要仅凭字幕间隙裁切。只在本次授权内做内容删减或基础口误修复。保留所有保留段的源时间和编辑后时间。
- 本次明确授权基础修剪时通过 `--repair-basic` 传入已确认的空白窗口，让引擎保护字幕、动作与原声并生成映射。复核 timeline/repair.json，禁止手写映射绕过检测。cuts 是按源时间排序的**删除**区间。无需修剪时沿用未修剪映射。不要再次对已剪映射重复扣减。
- 源保留段从 S 开始，成片对应段从 E 开始，则源帧 f 对应 E+f−S。字幕跨删点要先在原声处拆句、校字再投影，结尾由区间长度算出。使用 timeline.data["editedFrames"] 作为画布总长。48kHz 音频的每帧为 800 个采样。不得单独加速口播、独立挪动字幕或把成片绝对时间当产品视频入点。
- 按编辑后保留的原文与帧区间重建 contentEvidence 和 speech.srt。可参照 aqin2/autocut.py 的 new_episode，用 evidence.from_text(total, spans, source_kind="corrected-srt")。每段 ownershipRefs 连续、准确、恰好一次。字幕和标题的 supportingRefs 按实际依据绑定。立体章节与品牌屋经本地组件目录核对画幅、项目数量、动作窗和适用帧数后用 aqin2.reuse.pin 绑定。全片只用一套时钟，角标按本机配置与本次要求处理。

## 在新工程里加入原创镜头

[stage.py](../scripts/stage.py) 把 [舞台源码](../assets/stage.mjs) 按内容摘要固定到本期 scenes 目录，输出 Aqin 组件节点。仅针对 1080×1920、60fps、无时间拉伸的原创场景。在单独的本期脚本导入 make_stage 和 underline。适用于 local frame 与成片片段帧同速的镜头，遇到其他画幅重新排版。四种镜头是起点，不需要每条片全用。

| mode | inputs | 适用与可调项 |
|---|---|---|
| host | 空，读取本期原声视频 | 口播与关键词同屏。x、y 是裁切锚点百分比，push 是推进百分比。需检查脸部实际位置。跨删点拆镜 |
| proof | 一项 | 完整保留媒体外形，背景暗化。适合实拍、截图或包装，留意画面自带字幕 |
| focus | 两项 | first、second 为对象短名，beat 是焦点抵达中点，双图交接并横移取景框 |
| album | 二至六项 | 按顺序分层进入，适合社群、活动、多个实例。检查边缘人物和照片阅读时间 |

inputs 中每项为 (项目资产 ID, 源入点帧)。图片取 0。视频需覆盖镜头全长，缺时长应缩短或换镜，不能循环填充。beat 与 underline 的 trigger 均取本镜头起点后的局部帧号。调整入点、镜头顺序、删点、长度或换媒体后要重新生成该节点。标题、配色等可从工作台的组件参数调整。脚本不将镜头注册成公共模板。

以下片段在新工程的制作脚本中使用。p 是新 Project，state 是待提交的本期状态，s 是设置好首尾帧、锚点、台词归属和空 nodes 的原创场景。first_file 与 second_file 是本期选好的实际图片。不得清空已有场景来强行套用。

```python
from stage import make_stage, underline
for key, file in [('before', first_file), ('after', second_file)]:
    state['assets'][key] = p.ingest(file)
node = make_stage(p, state, s, mode='focus', title=question,
                  first=old_label, second=new_label,
                  inputs=[('before', 0), ('after', 0)], beat=stress_frame)
s['nodes'].append(node)
s['supportingRefs']['polish.props'] = list(s['ownershipRefs'])
# subtitle 为已根据本期原声排时的居中、单行 subtitle-layer 节点
s['nodes'].extend([underline(subtitle, keyword, trigger=word_frame), subtitle])
s['supportingRefs'][subtitle['nodeId']+'.text'] = [line_id]
```

每项素材 ID 在同一工程内必须唯一且持久。镜头内已有标记时不要重复加。underline 按汉字和西文估宽，支持一次出现的短语，字号和字形有差异时实测修正。省略 trigger 时会根据字宽估算出现时间，只能作为初值，必须实听。时长过短、已有重音或无合适词可跳过标记。标题位于画面下中部，默认建议正文字幕以 y=1605、高 108 像素开始试排，最终按平台与画面内容复核。避开头、手、关键证据、角标与平台操作区。检查四周和末帧是否露边。

**做出题材区别。** 对需要专属信息图的场景，另建本期组件模块。照舞台接口声明 meta、mount、renderAt 和 getSemanticBounds，将媒体依赖放进 motionBindings。对运动物体独立设轨迹、深度、阴影和停留。真实三维转动使用网格和相机，二维蒙版拆件要说明是分层动画。字体和图片解码完成后再捕获。画面仅由指定帧和入参决定，禁止按上一次预览的状态累加。不要在组件里请求外网。

## 声音与导出

- 本期真人、图片、视频、配乐按 p.ingest 登记。绑定 music 的 track、assetId、assetOffsetSeconds，音量先以人声可懂为准。用户明确无配乐或保留原混音按相应模式记录。音效用本地可用 soundId，声音事件记录独立 eventId、boundSceneId、boundTrackAnchor、gain、generatorSeed、preserveTailAcrossCut。将锚点放在可见动作帧，检查时间轴换算后的 outputFrame。
- 原始镜头使用 productionMode="original" 并标注实际素材与原文的关系。保存 storyboard.json、speech.json、speech.srt、repair.json 和素材表到新工程 timeline 目录。按本机 API 验证状态。以下适用于刚创建且可提交的项目，不覆盖别人的待审草稿。先生成代表帧验证内容，修正后再全片导出。确认实际版本支持再调用内部接口。

```python
from aqin2.studio import validate_timing
from aqin2.delivery import submit_export
from aqin2.jobs import JobCenter
checked = p._validate(state)
events = validate_timing(checked)
p.draft(checked, base=p.info["headRevision"])
p.accept()
with JobCenter(p) as center:
    job = center.wait(submit_export(center, p.info["headRevision"]))
    if job["status"] != "completed":
        raise RuntimeError(job.get("error"))
    print(job["completed"]["deliver"])
```

使用 app 的原生审查、音频混合、无损捕获和交付校验。不要伪造报告或手改通过状态。输出播放副本时检查时长、帧数、色彩标记和独立音轨。核实原片、项目打包素材和导出目录保留完好，缓存单独放置。

## 核查与同句对比

[cutcheck.py](../scripts/cutcheck.py) 读取 exports 下相应版本的 snapshot.json。只适用于这个工作流的逐句、单层、未变速、60fps 直排字幕。双语、多行、跨镜等其他形式另行核查。它检查区间、归属、字幕、素材登记和部分音效锚点。它不能验证语义、人脸、文件实际可读取性、声音峰值或权限。

```powershell
& $python "$skill/scripts/cutcheck.py" $snapshot --srt $srt --before $oldSnapshot --out $report
ffmpeg -v error -xerror -i $video -map 0:v:0 -map 0:a:0 -f null -
```

无旧版时省略 --before。逐项处理 review 里的提醒。实际检查 delivery-receipt.json、review-report.json，检查真实字体、首帧和边缘、重新定位的一致性。选择开场、删剪点、台词重音和结尾，与源音频和画面比较。抽检真人时应用同一取景变换后再对照源帧；听混音留意前导空白、尾音和音乐。重新打开工作台，确认可预览、有可编辑参数且无缺件。

对照表 pairs 中 old、new、source 为三条轴的起点，frames 为可连续取用的共同长度。核对文件确为对应版本，在共同区间内选有观点的完整短句，跨删点先拆分，禁止简单对齐两个成片的秒数。左右等比例呈现，标签写清版本，声音只取一路。合并前检查两边帧数和首尾口型。不同原片无法按摘要对齐时，另做按主题对照并说明差异。

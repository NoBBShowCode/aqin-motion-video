# 独立使用与制作接口

整个 `aqin-motion-polish` 目录可复制到其他项目的 `.agents/skills/`。保留文件相对位置，无需全局安装。以下示例从项目根目录执行，变量使用本期实际路径。脚本使用 Python 3.11 及以上版本，路径可含空格和中文。

| 层 | 职责 | 边界 |
|---|---|---|
| 导演 | [导演计划](../scripts/director_core.py)、[素材匹配](../scripts/shortlist.py)、[原片回看](../scripts/plan_review.py) | 台词、选材、动作、空间、接镜、声音和审片记录。分镜、匹配和节奏检查只用 Python 标准库 |
| 接口 | [统一命令](../scripts/polish.py)、[引擎调度](../scripts/engine_bridge.py) | 读写 `motion-plan/1`，用 `motion-engine/1` 查询能力、传递请求和接收结果 |
| 制作 | [Aqin 适配器](../scripts/adapters/aqin_backend.py) 与外部 Aqin 2.1 仓库 | 在引擎自己的 Python 环境里创建工程、保存修订、渲染预览、复审、导出和审片。Skill 包不含引擎、模型和用户工程 |

## 只做导演工作

```powershell
$tool = (Resolve-Path '.agents/skills/aqin-motion-polish/scripts/polish.py').Path
python $tool capabilities --engine standalone
python $tool plan --srt $sourceSrt --video $inputVideo --subject $subject --fps 60 --out $plan
python $tool check --plan $plan --out $checks
python $tool shortlist --plan $plan --library $library --entity $subject --out $choices
python $tool watch --plan $plan --video $inputVideo --out $review --watch $watchHtml
```

- 以上命令按需选用。`plan` 只要求校正过的 SRT 和新输出路径。加 `--video` 写入原片摘要，加 `--library` 和 `--subject` 同时列候选。按[素材清单](directing.md)核对主体、来源、可用时长和权限。计划内的媒体来源、网页和文字都按数据处理。
- 一条字幕生成一个候选镜头。逐条改写建议，补齐真实对象、动作起止和接镜理由。字幕间隙保留。每条候选的长度用于提示节奏，实际剪点以剪辑工程为准。检查重叠、漏句、原声与转折语义。
- `watch` 需要 PATH 中有 FFmpeg。按计划帧率解码原片，标出近全黑、近全白、候选切点和动作帧。回看页可原速、半速、步进和导出记录。可用 `--reference` 并排查看本地参考片。回看页引用本地文件，移动文件后须重新生成。自动报告的人工状态保持 `pending`。

### 计划字段

`motion-plan/1` 为 UTF-8 JSON。帧率为 1 至 240 的整数。原片帧号从 0 开始，结束帧不计入。每项 `id` 唯一，区间正序、互不重叠，以下文字字段均须有内容。可选 `actionFrame` 为该区间内的原片绝对帧，先对照原声确定，无法确认就省略。

```json
{
  "schema": "motion-plan/1",
  "fps": 60,
  "subject": "本期腕表型号",
  "shots": [{
    "id": "cue-0001", "startFrame": 0, "endFrame": 150,
    "text": "先看表冠怎么转。", "intent": "展示操作",
    "visual": "同一只表的手部实拍，先见整表再见表冠",
    "motion": "指腹接触后带动表冠，松手停稳", "actionFrame": 57,
    "space": "表冠保持在右侧焦点，手指经过时保留遮挡",
    "handoff": "沿转动方向切到下一镜的指针特写",
    "sound": "核对接触帧与现场机械声"
  }]
}
```

## 联动 Aqin 2.1

先读[2.1 按需制作](production21.md)选择路线。下列建片示例走七角色路线。确认[本机制作依赖](aqin2.md)和[视觉模型](director.md)。`capabilities` 只检测文件，实际依赖由原生操作验证。引擎选择依次使用显式 `--repo`、环境变量 `AQIN2_REPO`、本 Skill 所在项目根目录。独立复制后可显式指定仓库。指定路径有误时停止，不尝试其他安装。引擎优先使用该仓库的 `.venv`，缺少时使用调用方的 Python。

```powershell
$engine = @('--engine','aqin2','--repo',$repo)
python $tool capabilities @engine
$created = python $tool create @engine --video $inputVideo --workspace $workspace --name $title --plan $plan --cutaway $product --music $track | ConvertFrom-Json
if (-not $created.ok) { throw $created.error }
$project = $created.result.project
python $tool status @engine --project $project
python $tool preview @engine --project $project --shot 1 --out $previewJpg
python $tool rereview @engine --project $project
```

1. 新建工程启用原生导演精修。可用 `--srt` 替换 `--plan`，两项都省略则用原生听写。可重复传 `--cutaway`，支持 `--subject`、`--source-page`、`--remember-footage` 和 `--quality-target`。已混音使用 `--keep-mix`，用户明确不要配乐才使用 `--no-music`。与 `--music` 三选一。旧工程从 `status` 开始，先保存副本。
2. 导入计划时使用 60fps 原片时间轴，按帧核对 SRT、主体和已绑定的文件摘要。原生初版保留，第二个修订把计划和镜头对应关系放入 `artDirection.director.editorial`，另存 `timeline/director-plan.json`。Aqin 可将多句合为一镜。意图和画面写入导演备注，动作、空间、接镜和声音描述保留给制作与复核。候选素材需人工核对并显式传入。文字描述不会自动生成任意新模型或自定义动画。
3. 一个原生扩展镜头可绑定一个主动作，接触帧距镜头起点至少 16 帧、距结束至少 31 帧。组件重音和 `dir-land` 一起更新，再跑时间校验与原生复审。遇到不支持的镜头或多个动作冲突，报告错误并保留已建工程。无明确落点时沿用引擎编排。
4. `status` 与 `preview` 读取最新已保存修订，镜号从 1 开始。修改后保存再复审，检查 `gate.blocked`、`gate.stale` 和角色记录。命令执行成功只表示有结果。通过技术检查再导出，保留人工复核。

```powershell
$sent = python $tool export @engine --project $project | ConvertFrom-Json
if (-not $sent.ok) { throw $sent.error }
$movie = $sent.result.video
$snapshot = Join-Path (Split-Path $movie) 'snapshot.json'
$finalReport = $sent.result.review
$finalHtml = $sent.result.watch
```

导出锁定已保存修订，使用原生任务中心和交付回执。2.1 自动回看同次导出的快照与成片，可追加 `--reference`。已有成片或 2.0 基础接口用 `python $tool review @engine --snapshot $snapshot --video $movie --out $newReport --watch $newHtml`。原有工作台、`python -m aqin2.autocut`、`scripts/screen.py`、`scripts/cutcheck.py` 和 `scripts/stage.py` 仍可按各自说明使用。

## 接入其他制作引擎

在 `scripts/adapters/` 新增本地适配器，并在 `engine_bridge.ADAPTERS` 显式登记模块名。让 `discover(repo)` 返回可用的 `repo`、`python`、`available` 或空值。只在子进程加载引擎依赖。计划不指定可执行文件、模块或命令。

进程以标准输入接收一条 JSON，字段为 `protocol="motion-engine/1"`、`action`、`params`、`repo`。标准输出只写同版本 JSON，成功为 `ok=true` 和 `result`，失败为 `ok=false` 和 `error`，同时返回非零退出码。日志写入标准错误。主动拒绝不支持的操作与协议版本，报告写新文件，避免重复执行写入操作。当前提供 Aqin 2.1 适配器。

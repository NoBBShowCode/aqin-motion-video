# Aqin 2.0 桌面工作台使用说明

从[口播自动成片](#口播自动成片)开始，或在 [Motion 工作室](motion-catalog.md)按模板创作。已有工程可从项目中心继续编辑。开发者可使用 Python、ESM、aqin CLI 及 aqin-engine 本地 stdio 服务。

本页按 2026-12-21 的代码 `be94405` 整理。12 月 19 日的 [M1 验收报告](M1-acceptance.md)记录当时的范围。后续新增功能与专项测试见[项目进度](../docs/roadmap.md)。

## 离线导出的 GPU 自动检测

### 本机偏好和换机

Windows 的 Aqin 2 从当前用户的 `%LOCALAPPDATA%\Aqin\render-defaults.json` 读取本机设置。没有 `LOCALAPPDATA` 时使用 `~/.config/Aqin/render-defaults.json`。文件保存在工程外，只有 `hostname` 与实际计算机名完全一致时才应用。以下示例把绘制固定为 CPU，开启播放版 QSV 试编码和增量渲染，默认关闭右上角时间与 Circle Logo。

```json
{
  "schema": "aqin-render-defaults/1",
  "hostname": "替换为本机名",
  "gpu": "off",
  "encoder": "auto",
  "incremental": "auto",
  "signature": false
}
```

`AQIN_GPU`、`AQIN_ENCODER`、`AQIN_INCREMENTAL` 各自优先于对应的本机偏好。工程显式设置的 `outputSignature.enabled` 优先于本机角标默认值。已有带配置的旧版模板继续按工程的 `output-signature.json` 输出。

换机时若没有匹配的偏好，恢复下方的硬件能力检测。播放版需要转码时实际试编 QSV，失败则用 x264。自动检测不包括 CPU 与 GPU 的计时对比、画质择优或持久化最优参数。正式画面一致性检查失败时停止交付，不会自动重跑整片。更新渲染代码或切换设备可能导致旧镜头的缓存失效。

### 未配置本机偏好时

本段精确预览、独立抽帧、正式审片和导出默认使用 `AQIN_GPU=auto`。每个渲染进程启动时检查 Chrome 的实际渲染器、Canvas 2D 和 GPU 合成状态。确认硬件可用后沿用该浏览器。遇到软件渲染器、检测异常、硬件启动失败或功能被禁用时，重新以 CPU 模式启动。模板认证仍使用原有的 CPU 基线。

在交付目录的 `delivery-receipt.json` 中查看 `graphics.mode`，值为 `gpu` 或 `cpu`。回退时 `graphics.reason` 记录原因。旧工程命令行渲染的 JSON 输出也有 `graphics`。不同设备的抗锯齿和色彩舍入可能略有差异。如需复现 CPU 画面，在启动工作台前执行 PowerShell 命令 `$env:AQIN_GPU='off'`。恢复自动检测用 `$env:AQIN_GPU='auto'`。

### Aqin 2 正式导出和播放版

- 新建口播工程可给 `python -m aqin2.autocut` 加 `--no-signature`，关闭整片时间和 Circle Logo。已有工程通过新版本的 `outputSignature.enabled` 控制，设成 `true` 可重新开启。开启时，无遮挡、等尺寸、不透明的 2D 画布优先直接取色，其余画面用合成后的角标区域采样。整帧保留 CDP 无损 PNG，最多排队写入三帧。
- `video.mp4` 仍是 x264 QP 0 与 ALAC 母版。另存的 `playback.mp4` 使用 H.264 与 AAC。播放版默认在真实输入上试编码 QSV，硬编不可用或输出检查失败时回退 libx264，始终保留软件解码。设置 `$env:AQIN_ENCODER='cpu'` 可只用软件编码，`'auto'` 恢复自动选择。回执里的 `playback.encoder`、`playback.fallback` 记录所用编码器及回退原因。播放版生成失败时仍交付已验证母版，错误见 `playback.error`。
- 正式导出按镜头写入独立关键帧。在同一工程中寻找匹配镜头最多的已验证母版，核对版本、画幅、时间映射、全局视觉素材、字体、运行时、设备、角标设置与各镜头内容。共享素材或时间映射变化可能触发全部重画。旧版母版缺少镜头记录时先完整导出一次。设置 `$env:AQIN_INCREMENTAL='off'` 强制重画，`'auto'` 恢复复用。
- 只改混音且全部画面一致时，保留上次画面检查结果，重新解析声音事件、混音和封装。播放版仍可用时也直接复制其视频流。回执中的 `renderedFrames` 表示重画帧数。清单 `aqin-scene-export/v1` 及 `scene-evidence.json` 记录每段输入、视频包摘要与复用来源，交付时复核帧时钟、视频包、全片解码及母版 PCM。旧清单仍要求全新片段。

## 视频工作室实时试听（试验版）

打开工程后可先看首帧。代理准备完成后，点击“播放当前编辑版（实时）”或按空格，从当前帧带声播放。按逗号或句号逐帧前后移动，拖动时间轴静音定位，松手加载清晰画面。试听采用轻量压限，核对最终混音请用“本段精确预览”和正式成片。成片入口显示所属版本。

在画布上选中未锁定的原生对象，拖动内部移动对象，拖动四角等比缩放，拖动顶部圆点旋转。方向键每次移动 1 个输出像素，加 Shift 移动 10 个，连续按键在 400 毫秒后合为一次提交。Esc 取消拖动，Ctrl+Z 撤销，Ctrl+Shift+Z 重做。变换不改动画轨迹。旧字幕可在属性面板选择“启用字幕颜色”并另存新版本，升级时将原本显示的白色固化。

在“画布”树选择冻结组件，点“预览升级”查看前后画面和对象范围。确认后新版本可单独锁定、隐藏或变换子对象。未提供适配器的冻结组件保留整体与参数编辑。属性输入失焦或回车即保存，取色时先实时试看。中键拖动画布，Ctrl 加滚轮缩放，按住 Alt 临时取消吸附。右上角虚线框表示角标区域，可勾选“显示输出角标”。

选中字幕后打开“统一字幕样式”，勾选要调整的属性，确认范围、锁定项和保留的例外。选中独立素材或升级后的素材槽可替换画面、调整取材起点和裁切。带原图轮廓的图片需明确同意改用整图。需要人工核对映射的 HDR 或杜比视界视频会拒绝替换。

在下方时间轴拖动字幕、叠加素材的两端或中部，拖动主画面接缝调整边界，点击“主画面”拆分或合并。点击“换样式”可交换视觉样式，完成后需在“分镜”复核图文依据。时间轴百分比控制缩放，轨道左侧的锁防止本次操作误拖，持久锁定请使用对象锁。口播时序锁定，静音和独听只影响试听。点击音效块可设置固定帧或跟随动作，在音效面板单独选择导出静音或片尾淡出。

本版仍需创作者连续看听。技术验证记录见[精修验收](../docs/aqin-2.0-studio-acceptance.md)及[Gate 0 基准](../docs/aqin-2.0-studio-gate0.md)。

## 环境准备

以下命令在仓库根目录执行。已装好依赖的机器可直接[启动工作台](#启动桌面工作台)。新环境先准备 Python 3.11–3.14、Node.js 与 npm、Chrome 或 Chromium、FFmpeg 9+ 和 ffprobe。FFmpeg 需支持 libx264，浏览器需可启用进程沙箱。

Windows PowerShell 首次配置可运行以下两条命令。第一条安装仓库依赖并检查环境。第二条为自动转写单独安装运行环境、语音模型和人脸检测模型，需要联网。

```powershell
python scripts/pipeline.py setup
.\.venv\Scripts\python.exe -X utf8 -m aqin2.setup_asr
```

有校正 SRT 时可跳过语音模型安装，导入字幕代替识别。缺少 OpenCV 或 YuNet 时保留完整画面，请手动检查人物构图。已有模型文件夹可作为 `aqin2.setup_asr` 的参数，需包含 `model.int8.onnx`、`tokens.txt`、`LICENSE` 和 `yunet.onnx`。可用环境变量 `AQIN_ASR_HOME` 指定安装位置。

## 启动桌面工作台

Windows 双击 [start.cmd](start.cmd)，或执行 `.\aqin2\start.cmd`。直接打开模板库可执行 `.\aqin2\start.cmd --motion`。macOS 和 Linux 执行 `sh aqin2/start.sh`。可追加 `--workspace "D:\Aqin"` 指定工作区，默认使用用户主目录下的 Aqin。Windows 启动器优先使用本仓库虚拟环境，检测到本机 ADu Director 工具链时将 FFmpeg 加入当前进程 PATH。其他机器需在 PATH 提供 FFmpeg 9+ 与 ffprobe。可用 CHROME 环境变量指定 Chromium 可执行文件。

1. 在项目中心选择“口播自动成片”或打开已有工程。若要手动新建分类镜头，选择“新建项目”，提供音频或含音轨的视频、每行一句的原文、2 至 4 个本期类别。选择配乐或明确勾选无配乐。每句至少预留 0.8 秒。按行初分时长后需要核对原文与实际口播时机。
2. 在视频工作室切换逐字稿、分镜、画布和时间轴。片头停顿只在确认后修剪。动作关键帧按场景局部时间计，结束帧不含在内。时间轴右端为剪后口播。授权助手前先锁定满意对象，选中允许的场景和媒体。分镜页可复制工程路径。
3. Motion 工作室可导入包、搜索编号、查阅图层参数与预览。外部演示在独立断网沙箱中渲染，按滑块选帧，修改参数后刷新。内置系列直接播放完整镜头并实时更新参数。借用视觉规则后，可对时长足够的独立原生卡片截取五秒动作。以提炼设计导出的 .motion 位于工程 exports，可下载或重新导入。
4. 任务与交付面板显示当前项目的预算、异步任务、助手草稿、问题定位与交付结果。点击成片试听播放兼容副本，下载无损原片时直接读取验证过的 MP4。人工结论单独记录在对应输出目录，原回执保持不变。工作区迁移时复制完整目录，指定新位置重启。缺失媒体需选中与记录摘要完全相同的文件。

宿主随机选择 127.0.0.1 端口，每次启动生成独立会话令牌。桌面窗口通过私有管道取得启动信息，请求使用 Authorization 头，不将令牌放入地址、浏览器存储或日志。仅本机持有人可启动桌面会话。不要把 `--serve` 的私有标准输出提供给助手。对外部助手只授予下文五项工具权限。关闭窗口会结束宿主，已开始的作业会等待结束。

## 口播自动成片

默认开启[实景精修 · 自动匹配](polish/usage.md)。只上传口播就会听写、分镜，按内容匹配同主体素材和动效。首次讲新产品时，可在“实拍素材与来源”附图、视频或公开产品页。在 Motion 工作室搜索 `07-P` 查看 12 组动效。选择“标准剪辑”或传 `--standard` 可关闭精修。

在项目中心选择“口播自动成片”，导入带人声的视频，选好配乐后点击“开始制作”。有效口播时长最多一小时，音画起点相差超过 80 毫秒时需先对齐。提供 SRT 时请使用 UTF-8 编码，字幕区间需按时间排序、互不重叠且在视频范围内。

| 界面选项 | 命令行参数 | 效果 |
| --- | --- | --- |
| 原创轻配乐 · Night Notes | 默认 | 本机生成一条配乐，从片头开始 |
| 保留已有混音，不叠加配乐 | `--keep-mix` | 适合已混入音乐的口播，动效仍可触发音效 |
| 选用本地音乐 | `--music 路径` | 使用指定曲目，曲长需覆盖口播 |
| 无需配乐 | `--no-music` | 不添加背景音乐，保留原声与动作音效 |
| 使用 SRT 代替自动转写 | `--srt 路径` | 用校正台词和时间码重新分镜 |
| 先生成工程，暂不导出 | `--draft-only` | 保存可编辑工程，校对后再导出 |

`--keep-mix`、`--music` 和 `--no-music` 最多选一项。表中最后两项在“校正过的字幕与导出选项”中。命令行需要显式提供 `--workspace`，可用 `--name` 指定项目名。

```powershell
& .venv/Scripts/python.exe -m aqin2.autocut 'D:/本期/口播.mp4' --workspace "$env:USERPROFILE/Aqin"
```

系统保留连续原声，按原片方向创建 60 fps 工程，横屏 1920×1080，竖屏 1080×1920。自动选镜依据中文台词、数字单位和时长，结合人脸采样调整真人构图与字幕位置。横竖屏均可用真人、数据和结论镜头。竖屏还会匹配 07-A 总览及独立章节、07-B 商品经营镜头。短句、含义不确定或时长不足时保留原镜头。要指定其他镜头组，请到 Motion 工作室手动选用。

打开工程的 `timeline/` 可查看 `speech.json`、`speech.srt`、`faces.json` 和 `storyboard.json`。在“逐字稿”修改显示字幕，在“时间轴”调整字幕出入帧，在“画布”修改文案、位置和组件参数。改字幕不会自动重排镜头。需要重新选镜时用校正 SRT 再运行一次，系统会另建工程，原工程保留。

导出后从“任务与交付”查看成片，或到工程的 `exports/` 查找 `video.mp4` 与 `delivery-receipt.json`。请连续看听，核对专名、否定、数量、字幕时机、真人口型和声音。技术检查通过后仍待人工确认。对未标明色彩的 8 位 SDR 候选，系统比较源解码与色彩管理采样，保存数值依据。其他未确认的色彩风险沿用原有交付检查。

## 07-B 商业解说 · 商品与经营

在 Motion 工作室检索 `#07-B`，可查看 11 个原生竖屏镜头，支持修改主标题、数量、每项文字、主色与辅助色。条目之间用顿号，名称和附注之间用 | 。[内容与绑定示例](commerce/motion.md)说明了不同素材槽。修改后可用单段创建工程，也可导出整套样式板。工作室按真实数量和时长过滤，超出范围时仅用作设计参考。

单品标价 1–3 项、SKU 清单 2–12 项、客单价阶梯 2–4 项、融资时间轴 2–5 项、投资人剪影 1–4 项、毛利率区间 1–3 项、立体阶梯 2–5 项、招牌透视 1–3 项、红蓝字效 1–4 项、引语画框 1–3 项、关注收尾 1–3 项。自动选镜在有明确表达且时长满足时才使用，默认不补造数值、投资方或真实照片。手动创作可选择本期图片，引语画框可用视频。无图时为程序绘制的示意图。

执行 `python -m aqin2.commerce.proof` 可重新验证每组的最小和最大项数、文字替换、画面几何与确定性。导出的样式板预览按 L2 校验，场景按单元验证 L3。07-B 使用透视投影绘制阶梯和招牌，不依赖 07-A 的 Three.js 模型。

## 07-A 商业解说 · 暗色立体品牌屋

在 **Motion 工作室** 选择竖屏，检索 `#07-A`。本系列由 Aqin 2.0 直接加载。无需先导入 ZIP。可选两柱、三柱、四柱的总览或完整解说，以及 01 到 04 的独立立体章节。详细字段和使用限制见[品牌屋说明](brandhouse/motion.md)。

1. 点击模板，从左栏选中动效，改品牌、标题、问句或材质颜色。播放或拖动时间轴检查效果。选择“用本段创作”，勾选“创建静音样片”可在没有素材时检查整段编排。
2. 绑定实际口播时选择对应时长的音视频，逐字稿每行一句，提供配乐或明确无配乐。模板为全屏动效，视频输入提供口播原声，字幕按行初分。需要保留真人画面时应另外安排真人分镜。单独章节可用 105–480 帧，品牌屋总览可用 131–480 帧，完整解说可用 459–1920 帧、564–2400 帧或 669–2880 帧，分别对应两柱、三柱、四柱，均按 60 fps。
3. 新项目保存可编辑组件、参数、时间窗与来源摘要。可以导出整体或单段样式板。重新导入时仅识别与本地版本一致且经过参数校验的实现，运行工作室自带的代码。

当前为 0.2.0-candidate，样式板预览为 L2，10 个单元按本机验证记录独立判定 L3。运行 `python -m aqin2.brandhouse.proof` 对 14 个去除客户素材的样例逐帧复查，覆盖实际立柱和章节数量、单行与双行标题、文字残留、几何、跳帧重渲染。导入包仅在内置代码与经验证的两份 Scene IR 和参数合同匹配时认可单元级验证。引擎或样例变动后重新验证。支持 WebGL 的 Chrome 可以离线打开解压后的 preview.html。此系列与 1.0 冻结包分开维护。

## 1.0 目录的交互样式板

查看[完整组数量、可编辑范围与验收说明](motion-catalog.md)。

原目录 01-A 到 06-A 共 11 套风格、54 个完整组。竖屏支持全部 54 组，横屏支持 47 组。06-A 只有原生竖屏。07-A、07-B 属于 2.0 独立系列，单独维护。

1. Motion 工作室首页按风格显示 13 套内置模板。切换到横屏显示支持该画幅的 10 套。可以搜索编号或动效，点击模板进入详情页。中间可整套连播或拖动进度条，左侧点击动效单独预览，右侧可试改本段开放参数。标注“整套共用”的强调色统一生效。切换动效、画幅或返回模板库会保留本次窗口中的试改，关闭前请创建项目或导出以保存。系列按目录顺序演示，包含可替换的不同结尾。
2. 在当前段落点“用本段创作”，可选择静音样片，或上传本期口播，填入逐字稿、配乐选择和可选录屏。工程会带入完整动作和必需的前后组，在场景目录中固定组件及其哈希。在视频工作室的属性面板可继续改开放参数。画幅在创建时固定，换画幅请从对应原生版本创建。
3. 数量和时长应遵循每组合同。保护窗按原速播放，只有停留段可伸缩。搜索条件超出容量时走视觉规则改编。真实口播落在可用范围外时需要重新选择段落或调整素材。
4. 平时直接使用本地文件。只有点击“导出整套模板”或“导出本段”才会在工作区 `exports/` 新建 `*.motion.md.zip`。工作室会带上本次试改的参数。进入项目继续修改后，也可在原版镜头的属性面板点击“导出本段设计”。该操作保留本段文案和强调色，排除项目字幕、口播和录屏。单段导出只包含选中的原子组，前后依赖仍写在合同中。完整解压后打开 `preview.html`，可切换预设、点击参考帧和查看 `motion.md`。离线页面的修改仅供试播。

从仓库根目录可预生成全部画幅，直接打开工作区的 `library/motions/builtin-1.0-bridge/boards/index.html` 浏览。仅在需要导出时指定目标文件名。以下命令也接受 `--workspace`。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m aqin2.specimen --all
node aqin2/tests/check_guides.mjs
.\.venv\Scripts\python.exe -X utf8 -m aqin2.specimen 02-B.motion.md.zip --selection 02-B --layout landscape
.\.venv\Scripts\python.exe -X utf8 -m aqin2.specimen clip.motion.md.zip --layout portrait --selection 01-B:claim-into-container
```

每个系列按画幅保存一份 `motion-package-v1` 目录。用途为 `style-guidance`，样式板为 `specimen-board-v1`。目录包含清单、说明、样式、原始动作时间窗、音效时间点、DOM 采样轨迹、每组三张参考图和离线演示。可编辑项由原始槽位与审定映射决定。轨迹数据只供参考，演出由原镜头代码驱动。导入时先隔离审计，只有演示代码与本机版本一致时才允许把参数送入本机组件。外部代码始终不直接进入桌面宿主。

**适用边界**：预览和样片静音。人物、证据、墙面缩略图及部分数值采用示意内容。制作时可向已接通的主讲窗口和证据窗口提供本期素材，多来源、不同取材点以及原片混音需另行处理。与原片逐帧、逐声道的一致性仍需在使用相同素材和字体的条件下人工核对。

## 本机复验

运行前先将本机 FFmpeg 9+ 和 ffprobe 所在目录加入 PATH，确保 FFmpeg 支持 libx264。

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PATH = "$PWD\.venv\Scripts;$env:PATH"
.\.venv\Scripts\python.exe -X utf8 scripts/pipeline.py doctor
.\.venv\Scripts\python.exe -X utf8 aqin2/verify_legacy.py
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s aqin2/tests -p 'test_*.py' -v
node --test aqin2/tests/runtime.test.mjs
node --test aqin2/tests/desktop.test.mjs
.\.venv\Scripts\python.exe -X utf8 -m aqin2.desktop --check
```

原目录的基线命令为 `python -X utf8 -m unittest discover -s tests -p 'test_*.py' -v`。本机 Git 签出 CRLF 会使 1.0 按字节核对的冻结文件失败。兼容复验入口复制当前 Git 跟踪文件到临时目录，只将索引标识 LF 且签出为 CRLF 的副本恢复为 LF。Windows 上用 WSL Ubuntu-24.04 执行含 POSIX 路径断言的 test_adaptation_intake，依赖 bash 的三个模块从 Git Bash 所在目录运行，其余使用本机虚拟环境。仅在 NTFS 对合成 JPEG 硬链接返回 1142 时复制相同字节。原断言、平台跳过条件与 1.0 文件保持不变。

macOS / Linux 可用 `python3 -X utf8` 替代 Windows 虚拟环境解释器，Node 命令相同。Windows 上的上述 WSL 和 Git Bash 要求仅用于旧版兼容复验。

## 工程存储

`Workspace(root)` 创建目录与索引。`create(name)` 返回可写 Project，`register_legacy(path)` 保存只读原位引用。工作区由单写入进程管理。新稿用 `project.draft(state, base=None)`，修改时传实际基线版本，`project.accept()` 生成版本号。通过 `project.snapshot(rid)` 重新校验快照、时间映射、原文与已绑定素材。过期草稿需另行比较。快照内嵌 Scene IR 和原文，时间轴文件首版使用固定名称，内容有变化时按哈希另存。

`Timeline.create(source, frames)` 默认不剪。经确认后可传 `cuts=[(0,120)], mode="basic"`。锚点的 frame 为整数、区间左闭右开。asset-source 使用 trimStartFrame，出现时刻由独立的 appearance 锚点描述。工程状态和口播归属样例见 [test_core.py](tests/test_core.py)。

## 场景和审计

`dispatch.mjs` 的 `dispatch()` 生成 360×640 的可编辑竖屏示例。可传 labels、title、subtitle、accent、presenter 和 evidence。未绑定真人时显示待补，缺证据时标示意。人物窗按编辑映射逆查源帧，证据按自身起点播放，字幕按输出时间。示例使用整个真人窗作为保守安全区。原生节点与组件共用舞台坐标，Layer B 实现见 [signal.mjs](signal.mjs)。

`project.audit(rid)` 从确认快照重验并加载绑定媒体。Node 端用 `launch()` 后可重复调用 `audit(browser, project, options)`，最后关闭浏览器。options.files 仅接受内存字节表，options.onFrame 接收抽样帧号与 PNG。几何逐帧扫描，像素对比抽样覆盖时间映射节点前后帧、区间中点、场景首尾和关键帧。预览只读本次提供的虚拟资源。沙箱禁止外部请求、任意本机文件、Service Worker、自跑时间和随机全局量。技术审计不覆盖人工连续声画验收。

## Motion 库与桥接

```python
from aqin2.storage import Workspace
from aqin2.packages import MotionLibrary
from aqin2.bridge import Bridge

workspace = Workspace("aqin2/work/library-demo")
library = MotionLibrary(workspace)
bridge = Bridge(library)
bridge.scan()
unit = next(bridge.search("#01-B"))
direct = bridge.select(unit["unitId"], 3, unit["sourceFrames"], style="#02-A")
adapt = bridge.select(unit["unitId"], 5, unit["sourceFrames"])
```

多种实体数量应用字典分别绑定，如 `{"parts":3,"receivers":3}`。select 返回复用合同或 L1 改编依据。bind 用新 inputs、绝对帧 cues 和素材目录调用 1.0 的输入、槽位及动作窗校验，产生完整场景时间计划。跨镜仍需满足前后状态、同实体及音尾条件。17 个历史稳定组在 stableLandscape 中保留原选择，横屏可显式传 stable=True。候选沿用原验证范围，桥接没有把历史组提升为新 L3。

`bridge.export(unitId, path)` 导出单组交互样式板与受控演示代码。原片私有素材由示意内容替代。没有独立合同的动作片段不能作为单元导出。

`library.ingest(path)` 识别 ZIP 容器，校验路径、文件类型、大小、清单和摘要。返回 imported、duplicate 或 quarantined。失败包不解压，入库的脚本为只读字节。受保护的 MotionGit personal-download-v1 只核对发布内容摘要并登记公开模板元数据，不解封内容。设计参考的演示通过独立断网跳帧后可到 L2。L3 按单元判定。通用卡片场景比较 sceneIR 与 validationSample，要求数量和文案发生变化，两份均通过跳帧、几何与残留文字复验。07-A 和 07-B 分别验证实体模型、章节及商业组件。未经验证的能力声明不参与定级。

`library.export(path, manifest, files)` 按工作区项目 source、assets 和版本指纹脱敏。音视频与字体默认需显式授权 SHA-256。私有摘要优先阻断并生成替换清单。摘要匹配只能识别相同字节，文字规则只能过滤已知模式，发布前仍需检查转码副本、客户标识和授权。

## 本地受控网关

可信宿主先打开已确认的项目并授予选区，示例使用测试工程的场景与素材 ID。只安装命令行客户端时也要由工程所有者确认授权。重发授权会使旧授权下的助手草稿失效。

```python
from aqin2.storage import Project
from aqin2.gateway import Engine, grant

project = Project("D:/Aqin/projects/示例")
grant(project, ["s1"], ["bgm"], padding=1.5)
engine = Engine(project.path)
```

Windows 在仓库根目录使用下列命令。可把 aqin2 放到 PATH。在 macOS 或 Linux 可用虚拟环境的 `python -X utf8 aqin2/aqin` 和 `python -X utf8 aqin2/aqin-engine`。CLI 的 `--json -` 从标准输入读取一个 UTF-8 JSON 对象。MCP 服务按行接收 JSON-RPC，stdout 仅写协议消息。

```powershell
$p = "D:/Aqin/projects/示例"
.\aqin2\aqin.cmd --project $p context get
'{"intentQuery":"#01-B","layout":"portrait","itemCount":3,"durationFrames":928}' | .\aqin2\aqin.cmd --project $p motion search --json -
.\aqin2\aqin-engine.cmd --project $p
```

客户端的 MCP 启动配置示例，工程路径替换为真实路径。客户端启动环境需要能找到 node、ffmpeg、ffprobe。

```json
{
  "mcpServers": {
    "aqin": {
      "command": "D:/aqin-motion-video/.venv/Scripts/python.exe",
      "args": ["-X", "utf8", "D:/aqin-motion-video/aqin2/aqin-engine", "--project", "D:/Aqin/projects/示例"]
    }
  }
}
```

五个工具与 CLI 的参数定义见 [__main__.py](__main__.py)。`draft patch` 使用 `context get` 的 headRevisionId 作为 baseRevisionId，并可带回 fingerprint。operations 使用 `{"op":"set","sceneId":"s1","nodeId":"card-0","prop":"text","value":"任务甲"}` 形式。可设置已开放的基础属性、tracks.x 等关键帧序列、props 下已声明的组件参数。ownershipRefs 在场景级更新。工具不提供授权、直接写文件、改原声、确认版本或发起正式导出入口。

`draft check` 输入 draftId。`draft preview` 另传 sceneId 和可选 paddingSeconds，返回前后两个 MP4 与同帧 PNG。缺配乐绑定时预览标记 audio=false。正式交付必须显式绑定音乐，确实无需配乐可设 mode 为 none。手动确认调用 `engine.accept(draftId)`，对最新版本重新应用操作并复检。跨场景可重新合并，同场景返回 scene-conflict 及 human / draft 并排差异。撤销、重做和恢复通过 `project.undo()`、`project.redo()`、`project.restore(rid)` 各自创建新版本。

外部助手应只获得工具权限。工程文件指纹用于发现意外改写。具有同一系统账号任意文件读写权限的程序仍可重写校验数据，部署时应使用操作系统权限分隔。导入包内的 motion.md 只作资料，搜索解释使用标签、意图词典、容量区间和动作依赖。借用独立原生动作见 [test_composition.py](tests/test_composition.py)，整组合同继续由 Bridge 执行。

## 队列和固定快照导出

```python
from aqin2.delivery import submit_export
from aqin2.jobs import JobCenter

with JobCenter(project) as jobs:
    jid = submit_export(jobs)  # 提交时绑定当前已确认版本，也可显式指定 revision_id
    print(jobs.status(jid))
    result = jobs.wait(jid)
    if result["status"] == "completed":
        print(result["completed"]["deliver"])
    else:
        print(result["error"])
```

编辑时用 `project.edit(change)`，change 接收可变状态。首次编辑自动从当前 head 新开 working 草稿。正式导出只读已确认版本，未确认改动要先由用户接受。每次输出在独立的 exports/rev-NNNN-随机标识目录，包含 snapshot.json、review-report.json、audio 分轨、video.mp4、校验清单及 delivery-receipt.json。CDP 采集 PNG，按 1.0 色彩合同转为 SDR BT.709 YUV420P 后用 x264 QP 0 编码，音频用 ALAC。编码无损的范围从色彩转换后的采样开始，播放器需支持这两种编码。最终交付仍需人工连续看听。

JobCenter 首次初始化的 project_limit、single_limit 是整数最小货币单位，未设置工作区预算时默认只允许免费任务。每个付费 Step 必须提供费用上界和按稳定请求键查询状态的 lookup。确认未提交返回 False，未知返回 None，已完成返回结果与实际费用。取消保留已完成步骤，重试先查状态。状态和费用写入 .aqin/engine.sqlite，执行函数保存在本次宿主进程，进程退出后可查询记录，不能自动恢复任意 Python 回调。引擎不内置外部计费模型。try_repair 由宿主提供问题编号、预算和候选补丁，按试改估算预留，每个问题最多两轮，任何候选都需人工接受。

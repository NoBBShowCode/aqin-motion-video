# 视频工作室 P0 / P1 验收记录

2026-12-22 · [需求 v0.2](aqin-2.0-video-studio-p0-p1-prd.md) · **experimental，待创作者连续看听**

本机使用 Intel Core i7-10700，Intel UHD Graphics 630，32 GB 内存。测试使用隔离的工作区、合成素材和既有工程副本。浏览器运行本机桌面宿主提供的界面。未向仓库加入作者素材和成片。下面的工作目录均相对仓库根目录。

## 验收边界

- Tier 1 包括原生节点、显式升级的 07-P 核心系列和本次 24 个定制镜头。转换器按编译器结构校验源码，生成独立哈希文件。版本不匹配时拒绝升级。07-A、07-B 和其他未适配组件保留原参数与整体编辑。
- 新版字幕颜色只在新工程或明确升级的版本生效。旧版回放固定白色。HDR 和杜比视界走需求允许的入库前拦截分支。BT.2020 缺传递函数也要求提供已核对的 SDR。替换视频只取画面。
- 口播和证据顺序保持不变。视觉交换和覆盖合并需要用户复核图文。跟随动作的音效在动作被替换时列出并移除，需保留时可先改为固定。已有混音隐藏独立配乐。试听静音、独听和轨道拖动锁仅在本次界面生效，对象锁、音量、音效静音随版本保存。
- 跨镜实时预览使用代理与 Web Audio。正式交付以离线审片、全量哈希、完整解码和混音 PCM 核验为准。软件时钟测量不覆盖扬声器与显示器物理延迟。脚本检查不能判定真人口型观感、音乐平衡、叙事效果或最终事实一致性。

## 对照记录

| 要求 | 测试与证据 |
| --- | --- |
| A01、A01-1 | 第 45 帧旧快照分别保存原色和 `#102246`，回放逐像素相同。显式升级后 2073600 像素中 15 个差 1 级，集中在画布绘制边缘。单改渐变变化 130691 像素，范围 x204–883、y346–678。第 105 帧单改底牌变化 61814 像素，y1306–1509。第 45 帧单改字幕变化 8701 像素，y1636–1688。见 `pixels.json` 和同名 PNG。 |
| A02、A02-1 至 3 | 记录两张小票、产品及上方文案和主标题的独立命中。隐藏后对应命中消失，跨镜返回恢复选择。锁左票后 gateway 拒绝对应操作，放行右票和产品。历史 v3 成片、回执、v3/v4 快照和 77 份原组件与副本哈希相同，见 `history.json`。 |
| A03、A03-1 至 3 | 主产品下移 40 px、缩放 90%、旋转 5°，保留分体裁切。比较 5、45、130 帧。07-P receipt、host、proof、album、parts 横竖屏 10 个变体在第 54 帧分别验证标题框下移 40 px。原生标题保留 tracks，方向键合并、Esc 取消、重置、撤销由桌面用例覆盖。 |
| A04、A04-1 至 3 | 剪去片头 120 帧的测试工程连续播放，20 次快速拖动后检查第 109 帧、字幕、清晰层与未导出提示。6065 帧样本跨镜播放实测见下。清晰层按同帧与 MP4 比较，保存 `live-*.png`、`decoded-*.png`、`boxes.json`。 |
| A05、A05-1 至 3 | 单句拆分提示 B-roll，受保护的第 76 帧拒绝拆分。同源拆分后 Join 还原结构与 editMap。两种 Absorb 将前两镜合为 320 帧并保留四条字幕。s05 与 s17 交换后标记 needs-review。记录见 `operations.json` 与 `test_precision.py`。 |
| A06、A06-1 至 2 | 共用素材单实例替换、带透明通道的 PNG、旧分体遮罩切换、短片拦截、8-bit 无标签视频 reviewEvidence、真实 PQ 标签及不完整 BT.2020 标签拒绝。合成有声视频入叠加轨，重开核对素材身份与导出。 |
| A07、A07-1 至 3 | 三种配乐模式，绑定音效与固定音效在拆合和交换时的归属、跨镜尾音、音量范围与静音分轨。0.8 秒音效移至距片尾 0.2 秒，未选择淡出时报错，淡出后最后一个样本为零。 |
| A08、A08-1 | 56 条字幕，跳过 2 个锁和 1 个局部例外，更新 53 条。未修改台词、帧号和音频。横竖屏验证两行左对齐、随包字体、半透明底板和强调条的字形位置。 |

## 逐镜字段与命中

字段为快照中的键，面板使用对应中文标签。a、b、c、k 为该款式实际绘制的文案，accent 为主色，blue 为辅助色，gradient 为标题渐变。order 中 a、b、c 和 accent 分别对应上方文案、主标题、底牌文案和填充。host 的变体编号沿用原配置，决定可编辑字段。slot 为媒体实例。仅列验证帧实际命中项，同一对象绘制多次合并展示。未入场或已退场的项可在对象树中跳转。其余 5 镜没有该定制组件。

| 镜头 | 样式及条件 | 开放字段 | 全片帧 | 命中 |
| --- | --- | --- | ---: | --- |
| s01 | order | a, accent, b, c, gradient | 98 | left, right, a, b, slot-0, c |
| s02 | host 01 | a, accent, b | 265 | slot-0, a, b |
| s03 | memory | a, accent, b | 512 | slot-0, a, b |
| s05 | case | a, accent, b, k | 912 | slot-0, k, a, b |
| s07 | host 02 | a, accent | 1173 | slot-0, a |
| s08 | eyes | a, accent, b, c, k | 1405 | slot-0, k, c, a, b |
| s09 | eyes2 | a, accent, b, c, k | 1610 | slot-1, k, c, a, b |
| s10 | host 03 | a, accent | 1863 | slot-0, a |
| s11 | detail | a, accent, k | 2038 | slot-0, k, a |
| s12 | privacy | a, accent, b, k | 2192 | slot-0, k, a, b |
| s13 | clock | a, accent, b, k | 2347 | slot-0, k, a, b |
| s14 | product | a, accent, b, c, k | 2562 | k, a, b, slot-0, c |
| s16 | host 04 | a, accent, b, blue, c | 3123 | slot-0, a, b, c |
| s17 | case2 | a, accent, b, k | 3350 | slot-0, k, a, b |
| s18 | community | a, accent, b, k | 3676 | slot-0, slot-1, slot-2, slot-3, slot-4, slot-5, k, a, b |
| s19 | host 05 | a, b | 3947 | slot-0, a, b |
| s20 | sketch | a, accent, k | 4083 | slot-0, k, a |
| s21 | path | a, accent, b, c, k | 4396 | k, c, slot-1, slot-2 |
| s23 | host 06 | a, accent, b | 4795 | slot-0, a, b |
| s24 | community2 | a, accent, b, k | 5033 | slot-0, slot-1, slot-2, k, a, b |
| s25 | meet | a, accent, b, k | 5230 | slot-0, slot-1, k, a, b |
| s26 | create | a, accent, b, k | 5387 | slot-0, k, a, b |
| s27 | camera | a, accent, k | 5519 | slot-0, k, a |
| s28 | host 07 | a, accent, b | 5761 | slot-0, a, b |

## 交付与画面对照

两个样本均核对 `review-report.json`、`video.mp4.manifest.json`、`delivery-receipt.json` 和成片 SHA-256。交付验证状态均为 verified，包含完整音视频解码、逐帧时钟、混音与封装音频 PCM 比较。审片警告均为零。下表为这两份交付文件的数值。

| 样本 | 版本 | 尺寸与帧数 | 重渲染对照 | LUFS | dBTP |
| --- | --- | --- | ---: | ---: | ---: |
| Momcozy 实景精剪副本 | rev-0005 | 1080 × 1920，6065 帧 | 87 | −15.66 | −1.20 |
| 07-P 字幕与音效合成工程 | rev-0007 | 1920 × 1080，120 帧 | 17 | −15.50 | −12.67 |

- 竖屏工作区为 `work/studio-verify`。导出目录名为 `rev-0005-a50a219d5fff4c6982567fcdbe0d2936`。成片 SHA-256 为 `040a58834e2caf7af3bb0c0ad838e37b267c174e216e6e0d0084367ba96fb5cc`。时间戳最大误差 0.334 微秒以内。测试沿用 basic 的 9 段保留区间。两种覆盖合并另做 320 帧逐帧审片，各 3 处重渲染对照，均无警告。
- 横屏工作区为 `work/gate0-local/aqin-precision-jom7BA/workspace`。导出目录名为 `rev-0007-778009c4b2734f73840adaa0d6486c07`。成片 SHA-256 为 `ab8c31ea48b238dedcca90060c77dc000238828e52f967c9535718cb15053436`。该片用合成灰色视频、纯音与音效验证编辑和导出路径。界面记录为 `work/gate0-local/screens2/precision-landscape.png`。
- 竖屏长任务在分轨增益调整前启动。按实际导出的 WAV 复测，口播、配乐、音效、混合 RMS 分别为 0.065437、0.053639、0.007907、0.119139。该版本在混音图内施加 0.32 配乐增益。用最终代码独立重混同一快照，输出 4852000 个采样点，口播、配乐、音效 RMS 为 0.065437、0.017164、0.007907。配乐增益已体现在分轨上，响度 −15.66 LUFS，真峰值 −1.50 dBTP。未用重混文件改写长片。分别见 `evidence/stems.json` 和 `evidence/recheck-mix.json`。横屏回执直接记录口播、配乐、音效 RMS 为 0.090619、0.045310、0.006360。

下表来自两份工作区的 `evidence/comparison.json`，差值按 0–255 色阶统计。

| 画幅 | 帧 | 平均绝对差 | 角标平均绝对差 | 边缘召回 |
| --- | ---: | ---: | ---: | ---: |
| 竖屏 | 5 | 1.479 | 1.407 | 99.97% |
| 竖屏 | 45 | 1.545 | 1.435 | 99.99% |
| 竖屏 | 105 | 1.602 | 1.443 | 99.93% |
| 竖屏 | 130 | 1.598 | 1.548 | 99.92% |
| 竖屏 | 3049 | 1.610 | 0.989 | 98.42% |
| 竖屏 | 4325 | 1.858 | 1.864 | 96.54% |
| 横屏 | 0 | 1.091 | 1.088 | 100.00% |
| 横屏 | 19 | 1.096 | 1.093 | 99.89% |
| 横屏 | 65 | 1.281 | 1.107 | 100.00% |
| 横屏 | 110 | 1.280 | 1.086 | 100.00% |

## 预览性能

[Gate 0 的 v4 记录](aqin-2.0-studio-gate0.md)保留为基线。最终在独立的 `work/studio-bench-v5` 复测当前 rev-0005，首次启动无缓存，第二轮复用磁盘缓存。Chrome 159.0.8154.112，1450 × 960 桌面窗口，原尺寸画布，代理长边 540 px。两轮均无当前版本 MP4，实际测量首镜产品组的内存变换。窗口、代理就绪时间各测一次，四项交互均在预热后各测 30 次，P95 取第 29 个顺序统计值。运行前系统报告 CPU 占用分别为 64% 和 100%，机器另有任务，启动耗时不宜作单变量比较。

| 指标 | 空缓存启动 | 复用缓存启动 | 需求建议值 |
| --- | ---: | ---: | ---: |
| 打开至首帧 | 4.147 s | 5.466 s | 单列 |
| 打开至就绪 | 29.162 s | 9.234 s | 单列 |
| 变换反馈 P95 | 34.1 ms | 35.2 ms | ≤ 50 ms |
| 拖动定位 P95 | 83.4 ms | 99.7 ms | ≤ 150 ms |
| 松手清晰 P95 | 161.8 ms | 268.3 ms | ≤ 500 ms |
| 带声起播 P95 | 50.5 ms | 63.7 ms | ≤ 1000 ms |
| 连播 30 秒，49 个标记点最大偏差 | 1 帧 | 1 帧 | ≤ 2 帧 |
| 全程 1798 次刷新采样，P95 / 最大偏差 | 1 / 3 帧 | 1 / 2 帧 | 附加观察 |

两轮均达到 PRD 的标记点目标。冷启动轮仅有一次全程采样超过 2 帧，时钟到 163 帧时画面为 160 帧，未将这个结果作为稳定无跳帧的依据。[原始交互计时、每个标记点与全程偏差分布](aqin-2.0-studio-benchmark.json)保留两轮。完整时钟序列在本机测试工作区的 `live-cold.json`、`live-hot.json`。

## 测试结果与复测记录

| 检查 | 结果 |
| --- | --- |
| Python 工作室测试 | 全量 108 项，107 项通过，1 项测试报错，零跳过。播放代理测试模拟旧版 host.subprocess，更新到当前 host.make_playback 后重新运行该模块 3 项全部通过。修改仅在测试，未再跑整套。 |
| 运行时 | 13 项通过，零失败、零跳过。包括旧字幕回放、出血、旋转 SAT、警告、横竖屏字形与外部组件隔离。 |
| 桌面端 | 9 个场景分批复测通过。五项模板与素材库流程、五条工作流综合用例、带声播放与拖动、精修横屏全流程、接缝与任务队列。早期综合用例修正了边界提交与原生信号组件的兼容问题。接缝在多路编码并行时超过 210 秒，改为快速无损角标取样，待本轮全片编码和模板验证结束后，按原时限通过前后各 450 帧的播放检查。 |
| 组件认证 | 重新运行 07-A、07-B、07-P 的 proof 后，certified() 分别返回 10、11、12 个单元。该结果只说明各自验证样本通过。 |

本机日志在 `work/gate0-local`。Python 对应 `suite3.log`、`playback-final.log`，运行时对应 `runtime3.log`，桌面对应 `motion-final.log`、`rerun.log` 中的综合工作流、`seam4.log`、`p1ui3.log`。早期超时记录保留用于排查负载影响。

## 复验入口

在仓库根目录运行。使用可用的 Chrome、Node、Playwright、项目 Python 环境及路径中的 ffmpeg、ffprobe。下方 `$sample` 指本轮专用测试工作区。命令会写入其中的缓存或测试证据文件。不要传入作者的原工作区。桌面测试自行创建独立工程。

```powershell
$env:AQIN_PYTHON=(Resolve-Path .venv/Scripts/python.exe).Path
& $env:AQIN_PYTHON -m unittest discover -s aqin2/tests -p 'test_*.py' -v
node --test aqin2/tests/runtime.test.mjs
node --test aqin2/tests/desktop.test.mjs
$sample='work/studio-verify'
node aqin2/tests/studio-evidence.mjs $sample
& $env:AQIN_PYTHON -m aqin2.tests.verify_operations $sample --pixels
& $env:AQIN_PYTHON -m aqin2.tests.verify_operations $sample --audit
& $env:AQIN_PYTHON -m aqin2.tests.compare_studio $sample
node aqin2/tests/live-benchmark.mjs $sample
```

`studio-evidence.mjs` 只读打开工作区第一个工程，通过桌面宿主抓取命中与清晰帧。`verify_operations` 针对 Momcozy 6065 帧、29 镜、56 条字幕的 v5 固定样本及其 v4 父快照，使用隔离事务与内存副本。需要样本已显式升级 24 个组件，第一镜保存蓝色标题、改色底牌与产品变换。`compare_studio` 要求同版本已有通过交付校验的 MP4 和实时截图。按整数帧、Rec.709 显示转换比较，整帧平均绝对通道差小于 10，角标区域小于 15，边缘在 2 px 邻域内召回率超过 80%。这些是本轮采用的技术检查容差。

人工验收需对同一输入连续看听，重点关注第 1 镜产品轮廓、真人口型与剪点、字幕可读性、音乐和音效平衡、角标与画面关系。创作者确认前保留 `humanReview=pending`。

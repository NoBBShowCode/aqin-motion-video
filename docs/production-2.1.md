# Aqin 2.1 生产能力验证记录

## P0-1

Windows WIN-MFEURP1IOCK。原生工程绑定使用已确认修订、视频资产和剪辑映射摘要。运行 `python -m unittest aqin2.tests.test_presenter aqin2.tests.test_core aqin2.tests.test_domain_semantic_input_consumption`，9 项通过。75 个真人槽逐项核对，含素材篡改、音频误用、时长不足反例。独立 P36 的第 8 次修订以 01-B 横竖屏试绑均读到 6065 帧，未生成旧帧目录。

## P0-2

桌面按完整链上传每路图片、视频或图墙。视频入点单位为帧，素材应覆盖分配的单元，不循环。跨镜同一主体默认按素材摘要识别，不同文件需显式绑定相同主体名。沿用内置颗粒纹理不阻止交付。缺必需媒体的有声项目只可试稿，静音样片保留。`test_evidence` 与 `test_catalog` 共 7 项通过，覆盖 32 个多路项的槽标识、九色图实绘、重开与主体拒绝。首轮测试计数误排除纹理且取到了高亮压暗帧，已修正并重跑。没有逐项人工审核 32 个实片。

## P0-3

工作台可给手选镜头导入 SRT、选择转写或指定关键词落点帧。纯文本按字数估时，标记 estimated-review，不能直接作为按句对齐的依据。更改保护窗速度的落点拒绝。`node --test aqin2/tests/runtime.test.mjs` 13 项和 `test_captions`、`test_catalog`、`test_evidence` 9 项通过。两句字幕保留 0–30 和 45–120 帧，动作落点从 40 移到 45 时声画同移五帧。

## P1-1

桌面 Motion 工作室可按段比较整片选镜。aqin CLI 的 `motion plan` 与助手 `aqin_plan_motions` 接收 brief，每段包含 frames、counts 和 intent、text 或 unitId 之一。信息不充分时保留拒绝理由，缺料为 needs-binding，结果需复核。原 07 系列自动精修入口保留。`test_routing`、`test_gateway_edges` 共 6 项通过，覆盖跨入口一致性、27 个依赖项的自动接组、画幅、时长、数量、阶段、条件句和权限。

## P1-2

本机 Windows。使用 `python -m aqin2.arrange` 构建或按镜头重新选型。以下路径只作示例，保存文件需使用新文件名。

```powershell
python -m aqin2.arrange plan brief.json --workspace ws --out route.json
python -m aqin2.arrange build brief.json --workspace ws --saved route.json --voice source.mp4 --srt aligned.srt
python -m aqin2.arrange propose segment.json --workspace ws --project ws/projects/episode --scene s1 --preview comparison --out proposed.json
python -m aqin2.arrange apply segment.json --workspace ws --project ws/projects/episode --saved proposed.json
```

整片使用同一口播与全局字幕。每段提供 frames、counts、选择意图或 unitId、params 与 evidence。每路素材通过槽名引用 files 列表及可选 offset、entityId。仅支持在本入口生成且未做删帧的路线中局部改选，保持段长，复核前后镜和重复提示。确认前校验原修订、素材与候选摘要。可在版本历史撤销。

共享的复用和时钟模块发生变更，重新跑完 07-A、07-B、07-P 的原生 proof，分别核验 10、11、12 组。第一次在低内存下超时，延长逐帧作业的时限后重跑，未跳帧。新增 test_proof_health 防止共享引擎变更后继续误报原凭据有效。

首轮跨入口测试还按 5 个工具断言，现逐个验证 6 个工具并实际调用 aqin_plan_motions。复跑 test_proof_health、test_arrange、test_routing、test_engine 和 test_independent 共 14 项通过，包括复验完成后的 07-P 有声工程。

## P1-3

[逐项记录](production-2.1-coverage.csv) 列出 47 个横屏项和 54 个竖屏项。每项用两套合成文案、配色与声音做独立修订并重开，保存 202 张全分辨率 PNG 的摘要。两版画面逐项有差异，67 项时长也不同。该测试仅采样 46% 位置，不能用于人工验收或证明整段渲染无误。测试命令为 `python -m aqin2.tests.check_variants all cases` 和 `node aqin2/tests/check_variants.mjs cases 101 stills`。首轮 7 项受内存压力影响，按原测试函数补跑通过后，全量重做出图。繁忙机器可设置 `AQIN_RENDER_THREADS=2` 限制 PNG 解码、滤镜和无损编码的线程数，未配置时沿用原参数。

用 `python -m aqin2.certification --workspace ws` 查询本工作区的 01–06 验收。只在所有者已逐一看听认可后，追加 `--unit 06-A:basic-keyword --layout portrait` 和两组 `--reviewed 导出目录 "approved:验收意见"`。命令复验交付清单、工程、音频、几何报告和两版差异，记录仅留在工作区。仅作用于同一镜头、画幅与渲染版本。请勿对样例或未审核影片签发。

本机 test_certification、test_catalog、test_routing 共 10 项通过。实片验证覆盖竖屏 06-A 关键词，两个独立口播区间分别 180、275 帧。第二段在第 41 帧触发遮挡检查，调整字幕位置后通过完整导出。实片文件、用户反馈与本地凭据不进仓库。未在其他工作区或其他 100 项沿用本次结果。

## P2-1

工作台选择旧目录组件，点“预览升级”，对照后确认。101 个画幅项各重建一份原生组件并检查字段、对象标识和原文件摘要。只对能唯一定位的可见文字提供独立画布变换，回声字视作一组。嵌入图片按槽替换，换素材后重新核对跨镜主体。没有把所有画布、插图或逐字变形拆成图层。02-B 和 03-A 的 10 个画幅项增加 20 个带范围的数字参数。没有改写冻结模板。

```powershell
python -m aqin2.scene_template extract scene.json --workspace ws --project project_id --scene s1
python -m aqin2.scene_template build scene.json --workspace ws --project 新工程 --inputs episode.json
python -m aqin2.scene_template resize 07-A:story-4 --count 3 --workspace ws --project 三柱 --inputs episode.json
```

提炼针对匹配当前内置 01–06 源码的完整原生镜头链。请选择升级前的原生修订。保留色板、字段、容量、动作、声音与素材要求，去除本期人物、路径、台词和客户数字。输入 JSON 分为 settings 与 uploads，前者包含 motionParams、cueFrames、evidence 及配乐选择，后者提供 voice、srt、music 和 slot_ 开头的本地文件，路径相对输入 JSON。文本参数按提炼出的字段全部重填。导入会比对本机内置版本，不执行外部脚本。变更数量时 07-A 选用实际存在的 2–4 柱构图，07-B 核对条目数，01–06 的固定容量由选镜阶段换组。

验证包含 test_scene_template、test_precision、test_evidence 和 check_catalog_objects。本机 06-A 升级默认画面与原帧一致，移动关键词后出图改变。未逐对象做全程真人实拍验收。 三个 unittest 模块共 15 项通过，另跑 101 项结构检查。修正重复描边命中、数字上界和媒体替换后旧主体标识残留的问题。

## P2-2

在 `python -m aqin2.autocut` 后按需增加 `--repair-basic windows.json`。不提供时保持原时长。文件中的 windows 以秒为单位，每项传 start、end、confirmedNoMeaningfulContent 和 reason，可同时提供 anchors。限定经明确确认且通过全帧黑场、数字静音、字幕和锚点保护的区间。直接绑定原片的帧及采样映射，不生成中间工程。timeline 下保留修剪报告，发生剪切时保留原转写。没有自动删口误、呼吸或普通停顿。

`--ofl-font file.ttf` 表示使用可随工程分发的 OFL 字体。先核对字幕字形覆盖，首选不可用时回退 Noto Sans SC，并在 artDirection.fontPolicy 记录。要求一致时再加 `--exact-font-sha256 摘要`，不匹配则停止。仅作用于口播字幕，不覆盖组件内部排版。

本机 Windows，test_intake、test_domain_repair_talk 和 test_autocut 共 13 项。覆盖原始 240 帧保留与授权删除片头 60 帧、重开后源锚点、完整保留采样、20 秒原声修剪、长短素材越界。20 分钟证据素材是低分辨率 1 fps 合成片，验证最后 3 帧及不足拒绝，不代表 20 分钟全分辨率渲染性能。 初次原生修剪测试发现没有传递 repairMode，修复并重跑 13 项全部通过。

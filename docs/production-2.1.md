# Aqin 2.1 生产能力验证记录

## P0-1

Windows WIN-MFEURP1IOCK。原生工程绑定使用已确认修订、视频资产和剪辑映射摘要。运行 `python -m unittest aqin2.tests.test_presenter aqin2.tests.test_core aqin2.tests.test_domain_semantic_input_consumption`，9 项通过。75 个真人槽逐项核对，含素材篡改、音频误用、时长不足反例。独立 P36 的第 8 次修订以 01-B 横竖屏试绑均读到 6065 帧，未生成旧帧目录。

## P0-2

桌面按完整链上传每路图片、视频或图墙。视频入点单位为帧，素材应覆盖分配的单元，不循环。跨镜同一主体默认按素材摘要识别，不同文件需显式绑定相同主体名。沿用内置颗粒纹理不阻止交付。缺必需媒体的有声项目只可试稿，静音样片保留。`test_evidence` 与 `test_catalog` 共 7 项通过，覆盖 32 个多路项的槽标识、九色图实绘、重开与主体拒绝。首轮测试计数误排除纹理且取到了高亮压暗帧，已修正并重跑。没有逐项人工审核 32 个实片。

## P0-3

工作台可给手选镜头导入 SRT、选择转写或指定关键词落点帧。纯文本按字数估时，标记 estimated-review，不能直接作为按句对齐的依据。更改保护窗速度的落点拒绝。`node --test aqin2/tests/runtime.test.mjs` 13 项和 `test_captions`、`test_catalog`、`test_evidence` 9 项通过。两句字幕保留 0–30 和 45–120 帧，动作落点从 40 移到 45 时声画同移五帧。

## P1-1

桌面 Motion 工作室可按段比较整片选镜。aqin CLI 的 `motion plan` 与助手 `aqin_plan_motions` 接收 brief，每段包含 frames、counts 和 intent、text 或 unitId 之一。信息不充分时保留拒绝理由，缺料为 needs-binding，结果需复核。原 07 系列自动精修入口保留。`test_routing`、`test_gateway_edges` 共 6 项通过，覆盖跨入口一致性、27 个依赖项的自动接组、画幅、时长、数量、阶段、条件句和权限。

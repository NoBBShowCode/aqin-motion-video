# Aqin 1.0 → 2.0 代码复用与演进地图

工程盘点与迁移方案　2026 年 12 月 18 日　配套 [产品架构](aqin-2.0-product-architecture.md) 与 [技术架构规范（RFC）](aqin-2.0-technical-rfc.md)

Aqin 1.0（`3.14.2-rc.1`）已经在**双时钟口播修剪、原文台词归属校验、CDP 快速无损逐帧渲染、HDR/DV 色彩溯源、随机跳帧确定性审计、DOM 文本排版几何测量、侧链混音与响度门禁**上沉淀了高度成熟的跨平台（Windows / macOS / Linux）实现。

2.0 **不需要推倒重写底层制作引擎**。按模块职责盘点 `scripts/`、`packs/`、`adaptation-profiles/` 与 `template/` 后，约 **45% 的核心模块可直接封装复用**，**30% 保留核心算法并扩展协议**，仅 **25% 绑定“1.0 静态模板槽位替换”的模块需要范式重构**。

---

## 01　全景复用分层概览

~~~mermaid
flowchart TB
    subgraph T1["A 类：直接下沉为 2.0 引擎核心服务（~45% · 薄封装 RPC/API）"]
        A1["口播双时钟与修剪<br/>narration_edit_map · repair_talk · align_talk"]
        A2["台词证据与事实核验<br/>content_evidence · semantic_inputs"]
        A3["CDP 确定性渲染与色彩交付<br/>render_project.mjs · color_management · verify_delivery"]
        A4["侧链混音、配乐与跨平台底座<br/>audiolib · mix_recipe · font_policy · face_tracking"]
    end

    subgraph T2["B 类：保留内核并扩展契约（~30% · 适配双层 Scene IR 与设计包）"]
        B1["确定性跳帧与语义几何审计<br/>audit_macro_project.mjs · typography_audit.mjs"]
        B2["场景运行时与动作保护窗时钟<br/>macro_runtime.js · presenter_motion.js"]
        B3["设计包隔离准入与脱敏晋升<br/>source_registry.py · audit_pack_closure.py"]
        B4["审片预览与版本绑定播放器<br/>preview_delivery.py · preview_player.js"]
    end

    subgraph T3["C 类：范式重构（~25% · 转向统一工程编辑引擎与多维检索）"]
        C1["从字符串槽位替换 → 版本化工程编辑引擎<br/>adapt_project · build_macro_project → Mutation Engine"]
        C2["从三级模板匹配 → 多维表达检索与动态编排<br/>adaptation · auto_templates · rematch → Motion Search & Composer"]
        C3["从单次 CLI 脚本 → 本地守护网关 + MCP/CLI<br/>pipeline.py → aqin-engine Daemon + 1.0 兼容入口"]
    end

    subgraph T4["D 类：原字节冻结兼容 + 2.0 种子资产桥接"]
        D1["13 套 packs/* + adaptation-profiles/*<br/>原目录冻结保兼容 · 桥接器批量转为内置 L2/L3 设计库"]
        D2["9 个基础 TPL（template/*）<br/>提炼为 2.0 Layer A 原生声明式组件库原型"]
    end
~~~

---

## 02　A 类：直接下沉复用的核心模块（零算法重写）

这批模块与“是否使用三级模板”完全正交，本身就是 2.0 制作引擎层（[产品架构第 2、7、8、14 节](aqin-2.0-product-architecture.md)）最难啃的确定性基建，建议保持原实现稳定，仅在外层补充 `aqin-engine` 的 JSON 任务调用接口。

| 2.0 所属子系统 | 1.0 现有文件 | 已具备的核心能力 | 接入 2.0 的封装动作 |
| --- | --- | --- | --- |
| **口播双时钟与修剪** | `scripts/narration_edit_map.py`<br/>`scripts/narration_slice.py`<br/>`scripts/repair_intake.py`<br/>`scripts/repair_talk.py` | `adu-narration-edit-map/1`：60fps / 48kHz（800 PCM 采样/帧）精确分区；天然区分 `narration-source`、`edited-narration` 与 `asset-source` 三套时钟；默认关闭修剪、只收缩不越权删词 | 直接作为 2.0 `timeline/narration-edit-map.json` 的唯一生成与校验内核，供桌面时间轴与外部助手共用 |
| **素材导入与对齐** | `scripts/import_talk.py`<br/>`scripts/align_talk.py`<br/>`scripts/build_subs.py`<br/>`scripts/prep_wall.py` | 口播音视频流探测、色彩元数据采集、词/句时间对齐、无词时码时自动退回整句并禁逐字高亮 | 包装为后台异步任务（接入任务中心进度上报），输出写入项目 `source/` 与 `timeline/` |
| **台词证据与事实防伪** | `scripts/content_evidence.py`<br/>`scripts/semantic_inputs.py` | `adu-content-evidence/1`：原文 SHA-256 字符区间引用、`ownershipRefs` 严格顺序单次覆盖校验、`supportingRefs` 多对多校验、素材文件哈希绑定 | 直接挂入 2.0 `aqin_propose_draft_patch` 写入门禁，拦截漏句、乱序或篡改台词归属的草稿 |
| **CDP 快速渲染与沙箱** | `scripts/render_project.mjs`<br/>`scripts/chrome.mjs`<br/>`scripts/output-signature.mjs` | 基于 DevTools 协议 `Page.captureScreenshot` 快速无损 PNG 逐帧导出；断网拦截 `http/https/ws`；强制 `srgb`；统一右上角整片时钟与动态角标 | 保持渲染主循环不变；增加长驻浏览器实例池以加速桌面端“局部 3 秒接缝预览”响应 |
| **色彩溯源与交付校验** | `scripts/color_management.py`<br/>`scripts/export_project.py`<br/>`scripts/verify_delivery.py` | HDR（HLG/PQ）与 Dolby Vision 基础层识别、SDR 映射证据链、分段并行编码、成片帧数/时长/哈希闭环核验 | 直接生成 2.0 `exports/<id>/delivery-receipt.json`，绑定工程 `revisionId` 快照 |
| **侧链混音与响度门禁** | `scripts/audiolib.py`<br/>`scripts/mix_recipe.py`<br/>`scripts/music_policy.py`<br/>`scripts/sound_catalog.py`<br/>`scripts/dump_sfx.mjs` | 人声对展示原声（8:1）与配乐（3:1）双路侧链闪避、`-15.5 LUFS` / `-1.2 dBTP` 响度标准化、BGM 显式绑定策略、独立种子 SFX 合成 | 保持混音滤镜图与响度测量逻辑不变；将 `audioPlan` 输入源从 1.0 `macro_plan.json` 切换到 2.0 `rev-NNNN.json` |
| **跨平台字体与人脸跟踪** | `scripts/font_policy.py`<br/>`scripts/face_tracking.py`<br/>`scripts/face_track.swift`<br/>`scripts/doctor.py` | `preferred` 优先推荐 + 随包 OFL Noto 自动回退并记录摘要；macOS Vision / Windows & Linux OpenCV 人脸跟踪 + 宽幅固定框安全回退；跨平台环境自检 | 接入 2.0 资源中心与项目启动预检，在桌面端可视化展示“字体回退记录”与“人物窗安全框复核提示” |

---

## 03　B 类：保留算法内核并扩展契约的模块

这批模块的核心算法非常扎实，但当前输入/输出绑定在 1.0 的 `MACRO_PLAN` 或单一 DOM 结构上，需按 [技术架构规范（RFC）](aqin-2.0-technical-rfc.md) 扩展到双层 Scene IR 与 `motion-package-v1`。

| 1.0 现有模块 | 保留的算法资产 | 面向 2.0 的升级扩展点 |
| --- | --- | --- |
| `scripts/audit_macro_project.mjs`<br/>`scripts/typography_audit.mjs`<br/>`scripts/audit_raster_repeat.mjs` | 时间映射节点 `±1` 帧与中点抽样；打乱顺序随机 `renderAt(t)` 与全新加载像素级一致性对比；DOM 文本 `Range.getClientRects()` 溢出、父容器裁切、字幕安全区与 `.cam/.tkc` 人脸重叠检查 | **升级为 2.0 阶段一几何审计引擎**：<br/>1. 除测量可见 DOM 文本外，合并调用 Layer B 受控组件的 `getSemanticBounds(frame, props)`，弥补 Canvas 内部元素无 DOM 包围盒的空白；<br/>2. 输出携带 `revisionId + sceneId + nodeId + frame` 的结构化冲突定位，支持桌面审片面板点击直跳问题现场。 |
| `scripts/macro_runtime.js`<br/>`scripts/auto_runtime.js`<br/>`scripts/presenter_motion.js`<br/>`scripts/retime_subtitles.py`<br/>`scripts/subtitle_position.py` | 动作保护窗分段线性时钟映射（`sourceAt / outputAt`）；动作起点映射 SFX `t` 同时保留生成器原始时长 `d` 与跨场尾音；全片共享人物窗与字幕输出时钟 | **升级为 2.0 统一场景运行时（Unified Scene Runtime）**：<br/>1. 同一时间轴支持混排 Layer A 原生声明节点与 Layer B `component.mjs`；<br/>2. 注入受控 `runtimeEnv.seededRandom` 并拦截非确定性全局定时器，为 AI 原创代码提供安全沙箱底座。 |
| `scripts/source_registry.py`<br/>`scripts/audit_pack_closure.py`<br/>`scripts/extract_authored_pack.py`<br/>`scripts/authored_units.mjs`<br/>`scripts/replay_authored_pack.py`<br/>`scripts/publish_reviewed_pack.py` | 五态证据门禁状态机（`received → replayable → candidate → new-content-verified → releasable`）；并发读写防篡改哈希校验；包闭包依赖审计 | **升级为 Motion 工作室资产管线**：<br/>1. 状态机直接对齐 2.0 的 **L1（说明已核）→ L2（断网演示可预览）→ L3（异构内容改编复验通过）**；<br/>2. 增加“客户私有录屏 / 原声 SHA-256 黑名单阻断”与 `motion.md` 纯资料清洗，支撑从本期工程安全提炼设计包。 |
| `scripts/preview_delivery.py`<br/>`scripts/preview_player.js`<br/>`scripts/inspect_project.py` | 绑定真实成片 SHA-256 的本地预览页生成、旧标签页过期提示、工程元数据只读探针 | **升级为桌面端审片对比器**：支持“修改前版本 vs AI 试改草稿”同时间轴双画面同步播放与接缝循环试听。 |

---

## 04　C 类：需要范式重构的模块（1.0 → 2.0 核心跃迁区）

1.0 的规划与构建器建立在“从固定 `packs/` 挑镜头组 → 按字符偏移 `sourceSpans` 静态替换源码生成一次性目录”的批处理假设上；2.0 需要在这一层完成架构替换，同时把 1.0 规划器中积累的**节奏与边界诊断智慧**抽离出来。

| 1.0 现有模块 | 为什么不能直接沿用 | 2.0 重构目标与可抽离保留的逻辑 |
| --- | --- | --- |
| `scripts/adapt_project.py`<br/>`scripts/build_macro_project.py`<br/>`scripts/build_auto_project.py` | 基于源码文本区间（`sourceSpans`）做静态字符串替换并复制出整套不可逆 HTML/JS 目录；无法支持单场局部增量修改、组件级开放属性编辑或跨版本合并 | **重构为 `aqin-engine` 工程编辑引擎（Project & Mutation Engine）**：<br/>- 以 `revisions/rev-NNNN.json` + `scene-ir.json` 为真源；<br/>- **抽离保留**：构建前的音视频真实时长预检、字体策略注入、必改槽位防源数据残留校验（`mustChange` 检查防止示例品牌/数字漏入成片）。 |
| `scripts/adaptation.py`<br/>`scripts/plan_macro_project.py`<br/>`scripts/auto_templates.py`<br/>`scripts/rematch.py`<br/>`scripts/rematch_macro_project.py` | 强绑定“一级模板 → 二级风格 → 固定槽位组”目录；当实体数量或语义不匹配时只能报 `blocked`，无法衔接 AI 局部改编或原创 | **重构为 Motion 多维检索器 + 混合编排校验器**：<br/>- 取消三级强制绑定，支持按“意图、动势、画幅、对象数、L1/L2/L3 能力”检索，允许单场标记 `direct-reuse | ai-adapted | ai-original`；<br/>- **抽离保留**：`report.rhythm` 全片节奏诊断（连续同组、固定循环、超 4 秒长停留预警）、前后场入/出场依赖校验（`rematch.py` 的双侧接缝检查算法）。 |
| `scripts/pipeline.py`<br/>`scripts/pipeline.sh` | 无状态单次 CLI 子进程调度器，每次运行需要人工传入长串目录路径，无任务队列、选区锁与预算统计 | **保留 1.0 CLI 兼容壳 + 新建 `aqin-engine` 本地服务**：<br/>- `scripts/pipeline.py` 原入口保留，确保所有 1.0 自动化测试与旧工程继续跑通；<br/>- 新增 `aqin` 守护进程 / CLI / MCP Server，统一接管任务队列、预算熔断、选区锁与草稿对比。 |

---

## 05　D 类：1.0 模板资产冻结与 2.0 内置种子库桥接

遵守 `AGENTS.md` 与 [产品架构第 1、16 节](aqin-2.0-product-architecture.md) 约定：**1.0 已发布包原字节冻结保留**，绝不直接改写 `packs/*` 破坏历史重放；通过只读桥接器扫描 `references/template-catalog.json`、`packs/*` 与 `adaptation-profiles/*`，按**“一级模板 → 合集标签（`collections/tags`）、二级风格 → 系列 Motion 包（含可跨包借用的 `style.json`）、54 个 `atomic` 完整镜头组 → 包内可独立检索/单段导出的原子 Motion 段落（容量内 L2/L3 直接复用，超容量自动转 L1 供 AI 改编）”**生成 2.0 首版内置设计资产。

| 1.0 资产范围 | 当前成熟度（1.0） | 迁入 2.0 的具体处置方式 |
| --- | --- | --- |
| **7 套横屏 stable 包（17 个稳定组）**<br/>`classic` / `continuous` / `stage` / `editorial` / `kinetic` / `paper-balance` / `paper-ball` `@1.0.0` | 已通过独立执行者或新内容真人口播连续声画验收 | 由桥接器自动封装为 2.0 内置 **`motion-package-v1`（定级 L2/L3 种子包）**：开放已验证的命名输入槽位、动作保护窗与音效绑定；若用户仅改文案/素材/数量在原契约内可**直接复用**，超出槽位容量时自动降级为 AI 导演的改编参考基底 |
| **竖屏候选与新风格包（11 风格 / 54 组）**<br/>含 `anim4-showcase-macro@1.3.1-candidate`、`doubao-console`、`vivid-sticker`、`vibrant-color` 及 `scripts/layouts/*` | 具备版本绑定的 `adaptationProfile` 与 1080×1920 竖屏布局契约（候选状态） | 桥接为 2.0 内置 **L2 可预览与受控适配包**，在设计卡上如实继承 `candidate / experimental` 验证范围标签（不虚标为全场景已人工验收），供竖屏创作检索与改编 |
| **早期实验整片包**<br/>`packs/anim3`（12 场）、`packs/anim4`（9 场） | `experimental` | 仅提取叙事与镜头调度说明作为 **L1 设计参考**，不作为 L3 直接可编辑组件承诺 |
| **轻量基础模板**<br/>`template/*`（9 个 `TPL`） | Quick-start 基础版式 | 拆解重构为 2.0 **Layer A 原生声明式组件库**的首批标准节点（人物主讲窗、要点卡片组、双列对比、步骤流、高亮字幕层），保障空库“从零做片”无需写自定义代码即可完成首条视频 |

---

## 06　建议的 M1 工程实施拆解（6 个工作包）

依托上述复用底座，M1（首版核心闭环）可拆分为 6 个低耦合工作包推进：

| 工作包 | 核心交付物 | 直接复用的 1.0 模块 |
| --- | --- | --- |
| **WP1 · 工程存储与三时钟底座** | 工作区 `workspace.json`、项目目录生命周期、`rev-NNNN.json` 快照读写、1.0 旧工程原位登记 | `narration_edit_map.py`, `content_evidence.py`, `import_talk.py`, `align_talk.py` |
| **WP2 · 双层场景运行时与确定性审计** | Layer A 原生基础组件 + Layer B `component.mjs` 加载器、长驻 CDP 接缝预览、语义包围盒碰撞审计 | `render_project.mjs`, `macro_runtime.js`, `audit_macro_project.mjs`, `typography_audit.mjs`, `font_policy.py` |
| **WP3 · Motion 导入沙箱与 1.0 资产桥接** | `.motion` / `motion.md.zip` 校验与断网沙箱预览、L1/L2/L3 索引卡、1.0 三级目录（标签合集 / 11 套系列包 / 54 个原子段落 + 超容量 L1 自动回退）批量桥接器 | `source_registry.py`, `audit_pack_closure.py`, `pack_catalog.py`, `pack_layout.py` |
| **WP4 · 受控网关（MCP / CLI）与草稿锁** | `aqin-engine` 本地服务、5 个核心 MCP Tools / CLI 命令、选区越界拦截、M1 过期草稿并排对比数据接口 | `semantic_inputs.py`, `rematch.py`（双侧接缝检查）, `adaptation.py`（节奏重复诊断） |
| **WP5 · 音频、色彩与快照导出管线** | 绑定快照的异步导出队列、任务进度/取消与预算统计、成片 `delivery-receipt.json` | `audiolib.py`, `mix_recipe.py`, `music_policy.py`, `color_management.py`, `export_project.py`, `verify_delivery.py`, `output-signature.mjs` |
| **WP6 · 桌面端工作台（M1 范围）** | 项目中心、Motion 导入与预览面板、视频工作室四视图联动定位/属性微调/锁定开关、审片问题跳转与草稿对比面板 | `preview_player.js`, `inspect_project.py`, `doctor.py` |

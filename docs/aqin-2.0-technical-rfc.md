# Aqin 2.0 技术架构规范（RFC）

技术设计规范　v0.1（配套评审修订版）　2026 年 12 月 18 日　供架构、前端、引擎与 AI 研发对齐

本文档是 [Aqin 2.0 产品架构与模块关系](aqin-2.0-product-architecture.md) 的工程落地规范，重点定义**本地引擎拓扑、项目目录与快照存储、`project.json` 与三时钟契约、双层统一场景中间表示（Scene IR）、`motion-package-v1` 与 `.motion` / 1.0 资产桥接规范、外部助手受控网关协议（MCP / CLI）**及**两阶段确定性审片流水线**。1.0 现有模块的具体拆分路径见 [Aqin 1.0 → 2.0 代码复用与演进地图](aqin-2.0-code-reuse-map.md)。

---

## 01　运行拓扑与本地引擎边界

Aqin 2.0 采用 **Local-First 单一真源架构**。桌面界面、外部编程助手（Codex / Claude Code 等）与内置模型均不直接裸改底层工程状态文件，统一通过本地核心服务 `aqin-engine` 读取受控上下文并提交变更草稿。

~~~mermaid
flowchart TB
    subgraph UI["桌面客户端（Electron / Tauri WebView）"]
        UI_PM["项目中心 / 任务与预算中心"]
        UI_MS["Motion 工作室（导入、沙箱预览、提炼）"]
        UI_VS["视频工作室（逐字稿 · 分镜 · 画布 · 时间轴）"]
    end

    subgraph GW["受控接入网关（Localhost / Stdio）"]
        API_IPC["Desktop IPC / REST + SSE"]
        API_MCP["MCP Server / aqin CLI 网关"]
    end

    subgraph ENG["aqin-engine 本地核心引擎"]
        STORE["工程版本与草稿存储<br/>Revision & Draft Store"]
        MUT["变更校验与合并器<br/>Scope · Lock · Evidence · 3-Way Merge"]
        LIB["Motion 资产与桥接库<br/>motion-package-v1 · .motion · 1.0 Packs"]
        SCHED["任务队列与预算熔断器<br/>Task DAG & Cost Guard"]
    end

    subgraph WK["确定性执行工作进程"]
        PY_WK["媒体与音频 Worker（Python + FFmpeg）<br/>口播对齐 · 双时钟映射 · 色彩管理 · 侧链混音"]
        CDP_WK["渲染与几何审计 Worker（Node + Chromium CDP）<br/>沙箱隔离 · renderAt 跳帧确定性 · 语义包围盒审计 · 快速 PNG 导出"]
    end

    EXT["外部助手（Codex / Claude Code）"] <-->|拉取选区 / 提交草稿| API_MCP
    LLM["内置 / 自选模型服务"] <-->|受权片段与预算上限| SCHED
    UI <--> API_IPC
    API_IPC --> ENG
    API_MCP --> MUT
    MUT --> STORE
    ENG --> PY_WK
    ENG --> CDP_WK
~~~

### 核心架构不变量

1. **工程状态单一写入点**：所有工程修改必须经 `MUT`（变更校验器）验证选区范围、锁定项、台词归属与 Schema 后，生成新的 `revision` 或 `draft`。引擎对每次正式落盘计算结构化指纹（SHA-256）；外部进程绕过网关直接篡改工程文件时，引擎标记 `untrusted-external-mutation` 并提示恢复或导入为新草稿。
2. **渲染与模型解耦**：打开、预览、手动微调和导出已生成版本的工程时，**零大模型调用**。所有动画均由本地 `CDP_WK` 按工程快照确定性重绘。
3. **沙箱默认零信任**：预览外部 `.motion` / `motion.md.zip` 或试运行 AI 新编写的组件代码时，`CDP_WK` 强制拦截全部 `http/https/ws/wss` 请求、禁用 Service Worker、限制 `file://` 仅可读取当前包或项目白名单静态资源。

---

## 02　项目存储目录与版本快照模型

延续 [roadmap.md](roadmap.md) 的统一工作区规划，工作区根目录（如 `D:\AqinVideo\`）集中管理项目、共享设计与可清理缓存；同时支持通过 `workspace.json` 原位登记 1.0 历史工程目录（不强制搬迁旧文件）。

### 标准工作区与项目目录结构

```text
<WorkspaceRoot>/
├── workspace.json                       # 工作区配置、已登记项目索引（含原位登记的 1.0 旧工程）、默认预算
├── projects/
│   └── 20261218-amazon-multi-site/      # 独立项目目录（日期 + 规范化标识，重名自动递增后缀）
│       ├── project.json                 # 当前指针（指向 headRevision、活动草稿列表与项目元数据）
│       ├── source/                      # 原始口播、原始字幕（只读保留原件，记录 SHA-256）
│       ├── assets/                      # 本期补充素材（录屏、截图、品牌 Logo、配乐曲目及摘要清单）
│       ├── timeline/
│       │   ├── content-evidence.json    # 原文台词证据与字符区间身份（兼容 adu-content-evidence/1）
│       │   └── narration-edit-map.json  # 原始口播 ↔ 剪后时钟不可变映射（兼容 adu-narration-edit-map/1）
│       ├── scenes/                      # 场景实现资产（受控代码组件模块、局部静态资源）
│       │   └── sc-02-dispatch/
│       │       ├── component.mjs        # 受控组件代码（Layer B，按内容哈希或版本引用）
│       │       └── props.schema.json    # 开放参数与语义角色声明
│       ├── revisions/                   # 已确认的不可变工程快照（只增不改）
│       │   ├── rev-0001.json
│       │   ├── rev-0002.json
│       │   └── rev-0003.json
│       ├── drafts/                      # 后台 AI 试改或未提交草稿（绑定 baseRevision）
│       │   └── draft-0004-ai-scene02.json
│       ├── audio/                       # 按快照指纹缓存的人声切片、BGM、独立种子 SFX 与 mix.wav
│       └── exports/                     # 历次交付成片（禁止覆盖）
│           └── exp-20261218-1905-rev0003/
│               ├── video.mp4
│               ├── subtitles.srt
│               ├── delivery-receipt.json # 绑定 rev-0003 指纹、色彩证据、响度与审片覆盖范围
│               └── review-report.json
├── library/
│   ├── motions/                         # 导入与自提炼的设计包（按包内容哈希 + 语义版本存放）
│   │   ├── builtin-1.0-bridge/          # 1.0 已验证镜头组转换的内置 L2/L3 包
│   │   └── pkg-custom-agents@0.8.5/
│   └── brand-kits/                      # 跨项目复用的品牌色板、字体、角标、常用音效库
└── cache/                               # 代理视频、波形、缩略图、临时帧（随时可安全清理重建）
```

### 快照隔离生命周期

- **自动保存工作草稿**：桌面端日常未确认微调写入 `drafts/working.json`，崩溃重启后可与 `headRevision` 并排对比恢复。
- **确认即生成 `rev-NNNN.json`**：每次用户点击“接受 AI 草稿”、完成一次关键节点编辑或发起正式导出时，冻结一份新的不可变 `rev-NNNN.json`。
- **导出与编辑并发无锁**：发起导出时，渲染任务锁定提交时刻的 `rev-0003.json` 及素材 SHA-256 清单；用户在导出期间继续编辑会自动基于 `rev-0003` 开启新草稿，完成后生成的 `rev-0004` 不会污染正在渲染的 `rev-0003` 成片。

---

## 03　`project.json` 核心契约与三时钟体系

### 三时钟严格隔离规则

直接继承 1.0 `narration_edit_map.py` 的帧/采样点精确分区设计（统一基准 `60fps` 视频帧、`48000Hz` 音频采样，每帧严格对应 `800` 个 PCM 采样点），工程内任何时间锚点必须显式声明所属时钟：

| 时钟标识 (`clock`) | 物理含义 | 口播前段删去 2.0s（120 帧）时的变化 |
| --- | --- | --- |
| `narration-source` | 原始未剪辑口播文件自身时间（帧 / 秒） | **不变**（原片第 18.0s 永远是原片第 1080 帧） |
| `edited-narration` | 剪后成片全局时间轴（即四视图共享的本期输出时钟） | **整体前移 120 帧**（原 18.0s 台词落在成片 16.0s / 第 960 帧；关联人物口型、字幕、场景动作起点与 SFX 同步前移） |
| `asset-source` | 补充录屏、B-roll 或配乐文件自身的取材起点（`trimStartFrame`） | **不变**（后台录屏仍从自身第 42.0s 开始截取，仅改变它在 `edited-narration` 中的入场时刻，杜绝重复扣减） |

### 工程快照 Schema 示例（`revisions/rev-0003.json`）

```json
{
  "schema": "aqin-project-revision/2.0",
  "projectId": "proj_20261218_amazon_multi_site",
  "revisionId": "rev-0003",
  "parentRevisionId": "rev-0002",
  "createdAt": "2026-12-18T18:30:00+08:00",
  "author": { "actor": "user", "source": "desktop-studio" },
  "canvas": {
    "layout": "portrait",
    "width": 1080,
    "height": 1920,
    "fps": 60,
    "durationFrames": 3240
  },
  "clocks": {
    "narrationEditMapRef": "timeline/narration-edit-map.json",
    "narrationEditMapFingerprint": "8f3c9a...64hex",
    "repairMode": "basic"
  },
  "contentEvidenceRef": {
    "path": "timeline/content-evidence.json",
    "textSha256": "4b1d7e...64hex",
    "coverageStatus": "declared-source-verified"
  },
  "artDirection": {
    "brandPalette": { "primary": "#1D4ED8", "surface": "#F8FAFC", "ink": "#0F172A" },
    "fontPolicy": { "mode": "preferred", "heading": " HarmonyOS Sans SC", "fallbackUsed": false },
    "safeZones": {
      "subtitle": { "leftRatio": 0.06, "rightRatio": 0.15, "bottomRatio": 0.25 },
      "signature": { "enabled": true, "corner": "top-right" }
    },
    "audioPolicy": {
      "targetLufs": -15.5,
      "truePeakDb": -1.2,
      "voiceDuckBgmRatio": 3.0,
      "voiceDuckShowAudioRatio": 8.0
    }
  },
  "designRefs": [
    {
      "refId": "dref-01",
      "packageId": "custom-agents",
      "version": "0.8.5",
      "contentSha256": "c91a02...64hex",
      "capabilityLevel": "L1",
      "adoptedRules": ["backlog-to-dispatch-causality", "calm-landing-pause"],
      "scope": ["sc-01", "sc-02"]
    }
  ],
  "locks": [
    {
      "lockId": "lock-title-02",
      "scope": "node-props",
      "sceneId": "sc-02",
      "nodeId": "node-heading-main",
      "props": ["text", "x", "y"],
      "lockedBy": "user"
    }
  ],
  "scenes": [
    {
      "sceneId": "sc-02",
      "title": "明确归属：两类工作线上下分流",
      "productionMode": "ai-adapted",
      "startFrame": 720,
      "endFrame": 1440,
      "ownershipRefs": ["4b1d7e1290ab34cd:42:79"],
      "supportingRefs": {
        "node-heading-main.text": ["4b1d7e1290ab34cd:42:79"]
      },
      "anchors": [
        { "cueId": "cue-dispatch", "clock": "edited-narration", "frame": 960, "word": "分给" }
      ],
      "entryContract": { "requiresPriorState": ["task-pile-visible"], "transitionIn": { "kind": "cut" } },
      "exitContract": { "providesState": ["two-lanes-settled"], "minHoldFrames": 45 },
      "sceneGraphRef": "scenes/sc-02-dispatch/scene-ir.json"
    }
  ],
  "audioPlan": {
    "voice": { "mode": "edited-narration-map", "sourceAssetId": "asset-talk-raw" },
    "music": { "mode": "track", "assetId": "asset-bgm-01", "assetOffsetSeconds": 4.2 },
    "soundEvents": [
      {
        "eventId": "sfx-sc02-lane-cs-land",
        "boundSceneId": "sc-02",
        "boundTrackAnchor": "lane-cs.landed",
        "outputFrame": 1038,
        "soundId": "soft-confirm-tick",
        "generatorSeed": 40921,
        "preserveTailAcrossCut": true
      }
    ]
  }
}
```

---

## 04　双层统一场景中间表示（Scene IR）与确定性渲染契约

为了同时满足**“画布与时间轴可视化点选微调”**和**“代码级复杂编舞 / AI 原创表现力”**，2.0 拒绝将所有动画强行降级为简陋的纯 JSON 贴纸，采用 **Layer A（原生声明节点）+ Layer B（受控代码组件）** 双层混合场景树。

### 两层对象的职责与编辑边界

| 层级 | 包含对象类型 | 画布与时间轴能力 | 适用制作方式 |
| --- | --- | --- | --- |
| **Layer A：原生声明节点** | `presenter-window`（真人口播窗）、`subtitle-layer`、`text`、`card`、`media-frame`（证据录屏/图片框）、`connector`、`group`、`camera` | 可逐项点选、改字、换素材、移动坐标、调关键帧时机；支持 M2 属性级自动合并 | 基础组件原创、常规图文分镜、跨镜持续身份元素 |
| **Layer B：受控代码组件** | AI 编写或设计包转入的 ESM 模块（3D 透视舞台、粒子仪器台、复杂路径形变、Canvas 图表） | 画布可按上报包围盒选中组件及子槽位；属性面板仅开放 `editablePropsSchema` 声明的参数；改内部逻辑需走 AI 草稿另存 | 1.0 完整包桥接、AI 复杂改编、高表现力原创 |

### Layer A 原生节点与语义角色示例（`scene-ir.json`）

每个可见节点必须携带 `semanticRole`，供第 07 节确定性几何审计引擎零成本检查遮挡：
- `presenter-face`：真人面部安全区（小圆窗或半身人像主体）
- `subtitle-safe-zone`：底部/空间字幕实际文字包围盒
- `foreground-card` / `foreground-text`：前景信息载体
- `evidence-media`：真实业务录屏或截图（若 `isSchematic: true`，渲染器自动校验画面已包含“示意”标识）
- `background-decor`：允许被前景与字幕覆盖的背景装饰层

### Layer B 受控代码组件的硬性接口契约

任何进入工程的自定义动画代码（包括 1.0 桥接组件、外部 L2/L3 包组件及 AI 新生成的原创组件）必须导出以下确定性接口：

```js
// scenes/sc-02-dispatch/component.mjs
export const meta = {
  componentId: 'two-lane-task-dispatch',
  version: '1.0.0',
  editablePropsSchema: {
    heading: { type: 'string', maxChars: 14, label: '主标题' },
    accentColor: { type: 'color', default: '#1D4ED8', label: '品牌主色' },
    lanes: {
      type: 'array',
      minItems: 2,
      maxItems: 4,
      items: { id: 'string', title: 'string', icon: 'enum:headset|box|chart', countText: 'string' }
    },
    dispatchDurationFrames: { type: 'integer', min: 24, max: 90, default: 42 }
  }
};

export async function mount(container, assets, runtimeEnv) {
  // 初始化 DOM / SVG / Canvas 节点；所有随机数必须通过 runtimeEnv.seededRandom(tag) 获取
}

export function renderAt(localFrame, props, clockContext) {
  // 纯函数式状态定位：给定 localFrame 与 props，画面像素必须 100% 唯一确定
  // 严禁依赖“上一帧增量状态”（如 x += vx），保证任意拖动时间轴与分段并行导出完全一致
}

export function getSemanticBounds(localFrame, props) {
  // 返回当前帧所有关键视觉元素的舞台坐标包围盒（弥补 Canvas 内部对象无 DOM 节点的问题）
  return [
    { id: 'lane-cs-card', semanticRole: 'foreground-card', box: { left: 84, top: 420, width: 912, height: 310 } },
    { id: 'lane-inv-card', semanticRole: 'foreground-card', box: { left: 84, top: 780, width: 912, height: 310 } }
  ];
}
```

### 动作保护窗与非线性时钟映射（`timeMap`）

继承 1.0 `macro_runtime.js` 的核心经验：当一段台词比参考设计更长时，**严禁将整段动画线性慢放**。场景草稿保留分段线性 `timeMap`：
- **动作保护窗（`protectedMotionWindows`）**：如卡片分流飞行的 `0.7s`（42 帧），斜率锁定 `1.0` 原速运行；
- **弹性阅读区（`elasticHoldWindows`）**：卡片落定后的展示与口播讲解区间，吸收多出的台词时长；若可用总时长小于所有必选动作保护窗之和，引擎直接报 `insufficient-action-duration`，要求拆场或精简动作，禁止硬塞。

---

## 05　Motion 设计包规范（`motion-package-v1`）与资产桥接

### 包目录与 `manifest.json` 统一结构

Motion 工作室统一按 `motion-package-v1` 入库管理。包文件后缀既可以是 `.motion.md.zip` / `motion.md.zip`，也可以是 `.motion`（ZIP 容器）。

```text
<package-name>.motion (或 motion.md.zip)
├── manifest.json          # 包元数据、能力等级、来源区分（实测/推断/原创）、改编契约与文件 SHA-256 清单
├── motion.md              # 人类与 AI 导演可读的叙事意图、因果关系与改编边界说明（纯资料，无指令权限）
├── style.json             # 色板、字体推荐与回退策略、安全区与构图网格
├── timeline.json          # 叙事阶段、动作先后、保护窗与声音触发规则（逐项标注 provenance）
├── tracks.json            # 可选：参考对象运动轨迹采样
├── assets/                # 允许分发的公共图标、矢量贴纸、Lottie、OFL 字体与参考静帧（严禁含客户私有录屏）
├── preview.html           # 可选（L2 必需）：可在断网沙箱中通过开放参数驱动预览的演示入口
├── demos/                 # 可选（L2）：局部动作演示脚本
└── scenes/                # 可选（L3 必需）：符合第 04 节契约的可编辑 Scene IR 模板与受控组件代码
```

### 三类资产接入与桥接矩阵

| 输入来源 | 识别标志 | 自动桥接与定级策略 |
| --- | --- | --- |
| **外部参考分析包**（如 V085《Custom Agents》`motion.md.zip`） | `manifest.json` 声明 `motion-package-v1` | 校验摘要后即刻获得 **L1（设计参考）**；`preview.html` / `demos/` 在断网沙箱通过加载与参数测试后点亮 **L2**；包内硬编码 `demos/scene.js` 不伪装成 L3，引用时由 AI 导演按 L1 规则重建本期场景 |
| **MotionGit `.motion` 开放模板包** | `.motion` 容器清单 / 代码级模板结构 | 解析包内动画模块、时间轴、音效与槽位定义，归一化生成工作室索引卡片；通过确定性跳帧检查后按实际开放范围标记为 **L2 或 L3** |
| **Aqin 1.0 内置包**（`references/template-catalog.json` + `packs/*` + `adaptation-profiles/*`） | `sourceFormat: "authored-unit/1"` | 按下方“三级目录映射契约”非破坏性桥接为 2.0 M1 **内置种子库（6 个合集标签 / 11 套系列包 / 54 个原子 Motion 段落）**，其中已获独立真人口播验收的 17 个 stable 组直接提供高确定性复用底座 |

### 1.0 三级目录（模板 / 风格 / 镜头组）向 Motion 资产的精确映射契约

桥接器在只读扫描 `references/template-catalog.json`、`packs/*` 与 `adaptation-profiles/*` 时，按以下粒度拆解入库，解除旧版强制树形绑定的同时保留老用户检索习惯：

| 1.0 原层级 | 数据来源 | 2.0 映射目标 | 检索与运行时行为契约 |
| --- | --- | --- | --- |
| **一级模板**<br/>（`01` 现代图文 ~ `06` 活力色彩） | `template-catalog.json` 的 `templates[].id/title` | `manifest.json` 的 `collections`、`tags` 与 `legacyAliases`（如 `#现代图文`、`#01`） | 降维为非排他的检索标签与合集入口，不再限制跨分类混搭镜头 |
| **二级风格**<br/>（`01-A` ~ `06-A`，11 套包） | 各包 `style.css`、字体策略、`pack_layout.py` 横竖屏契约、`README.md` | **系列级 `motion-package-v1` 包**（保留 `#01-B` 等编号别名） | 配色、字体、材质与人物/字幕安全区独立提取为 `style.json`，可被单独借用为全片 `artDirection` 去统领其他包的动作 |
| **完整镜头组**<br/>（54 个 `splitPolicy: "atomic"` 组） | 各包 `manifest.json.scenes[]` + `adaptation-profiles/*.json` | 包内**可独立检索与借用的原子 Motion 段落**（`units[]`，亦支持单段导出为独立 `.motion`） | 完整继承 `intents`、`requiredPhases`、`cardinality`、`entry/exit`、`motionWindows` 与 `audio.tailPolicy`；**双态回退**：本期数量与时长在原 `cardinality` 内时走 **L2/L3** 直接复用，超出容量（如 3 槽位遇到 2 类或 5 类业务）时不报 `blocked`，自动退回该段落的 **L1** 叙事与视觉规则交 AI 导演改编重建 |

> **原子粒度边界**：只有具备明确独立入场、出场与完整因果关系的段落（1.0 的 `atomic` 完整组，或 2.0 新片中通过双侧接缝与异构内容验证的场景）才可注册为原子 Motion 段落；严禁在动作保护窗间隙将无独立初始化合同的碎句硬切成伪模板。

### L1 → L2 → L3 晋升与脱敏门禁（演进自 `source_registry.py`）

从本期工程“提炼设计”入库或导出分享前，引擎强制执行四道门禁：
1. **私有资产阻断（Sanitization Gate）**：比对工程 `source/` 与本期私有 `assets/` 的 SHA-256 指纹库，任何原声口播、客户后台录屏、未授权商业字体一律禁止打包，自动替换为占位声明与替换指引。
2. **提示词注入清洗（Data-Only Gate）**：扫描 `motion.md` 与字段描述，剥离试图越权调用系统工具或访问外部路径的指令文本；AI 导演读取 `motion.md` 时始终包裹在只读数据标签内。
3. **确定性沙箱验证（L2 Gate）**：断网运行演示，验证首尾帧、关键时刻定位无报错且无外部请求。
4. **异构内容改编复验（L3 Gate）**：必须使用与原项目不同实体数量/文案的第二份测试样例（如 2 类任务 → 3 类任务）构建新场景，通过跳帧确定性与几何无残留检查（不残留第一期文字或多余角色）后，方可授予对应段落 `L3` 标记。

---

## 06　外部助手受控网关（MCP / CLI）与并发草稿协议

### 为什么用引擎网关替代直接改文件

在 1.0 中，外部助手直接读写工作目录文件；进入 2.0 桌面协同后，直接改文件会导致画布状态撕裂、锁定项失效、越界修改无法拦截。2.0 由 `aqin-engine` 同时暴露 **MCP Server（供 Claude Code / Codex / Antigravity 原生挂载）** 与 **`aqin` CLI（供任意支持命令行的助手调用）**，底层走同一套本地 RPC。

### 核心受控工具集（MCP Tools / CLI 子命令）

| 工具名（MCP） / CLI 映射 | 输入参数 | 返回内容与引擎保护机制 |
| --- | --- | --- |
| `aqin_get_selection_context`<br/>`aqin context get` | `projectId`（可选，默认桌面当前激活选区） | 返回 `headRevisionId`、用户选中的 `sceneIds`、锁定项 `locks`、关联台词原文与 `ownershipRefs`、允许使用的本期素材清单及全片 `artDirection`。**未授权场景的内部细节默认只读摘要化** |
| `aqin_search_motions`<br/>`aqin motion search` | `intentQuery`, `layout`, `itemCount`, `durationFrames`, `capabilityMin` | 检索本地设计库，先过滤与画幅/事实冲突的项，返回推荐设计包的叙事摘要、改编边界、能力等级（L1/L2/L3）及预计改编工作量 |
| `aqin_propose_draft_patch`<br/>`aqin draft patch` | `projectId`, `baseRevisionId`, `targetSceneIds`, `operations[]`, `rationale` | **核心写入门禁**：校验操作是否跨出授权选区、是否触碰 `locks`、是否破坏 `contentEvidence` 台词唯一顺序归属。任一越界立即拒绝并返回结构化错误码；合法则写入 `drafts/draft-XXXX.json` |
| `aqin_check_draft`<br/>`aqin draft check` | `draftId` | 触发第 07 节阶段一确定性检查（跳帧一致性、语义包围盒遮挡、文字溢出、时长保护窗、响度），返回精确到帧号与 `nodeId` 的问题清单 |
| `aqin_render_seam_preview`<br/>`aqin draft preview` | `draftId`, `sceneId`, `paddingSeconds=1.5` | 渲染目标场景及前后各 1.5s 转场接缝的低延迟预览片段与前后对比静帧，推送到桌面端审片面板并回传本地预览路径 |

### 并发编辑与过期草稿处理（M1 vs M2）

当外部助手基于 `baseRevision: rev-0003` 生成 `draft-0004` 期间，用户在桌面端手动保存了 `rev-0004`：

1. **M1（首版：场景草稿分支对比 + 人工值绝对优先）**
   - 桌面端在 AI 任务启动时，在分镜卡片上高亮显示“AI 正在试改草稿（基于 v3）”。
   - 若 `headRevision` 已前进到 `rev-0004`：
     - **跨场景无交集**（用户改了 `sc-01`，AI 改了 `sc-02`）：引擎验证前后接缝与总时长未变后，允许一键将 `sc-02` 草稿应用到 `rev-0004` 生成 `rev-0005`；
     - **同场景有并发修改**（用户也在 `rev-0004` 改了 `sc-02`）：禁止自动覆盖，桌面端弹出**并排对比卡**（左：当前人工 v4，右：AI 草稿，高亮差异属性），默认保留人工修改，支持“仅采纳 AI 动作时序 / 重新让 AI 基于 v4 试改 / 放弃草稿”。
2. **M2（深化：Layer A 对象属性级三方合并）**
   - 对同一场景内的 Layer A 原生节点，按 `(nodeId, propPath)` 比较 `rev-0003 -> rev-0004`（人工变更集 $\Delta_{\text{user}}$）与 `rev-0003 -> draft`（AI 变更集 $\Delta_{\text{ai}}$）：
   - 当 $\Delta_{\text{user}} \cap \Delta_{\text{ai}} = \varnothing$ 时自动合并生成新候选草稿，并**强制重跑一次阶段一几何遮挡审计**（防止用户移了标题、AI 移了卡片，合并后两者撞在一起）；
   - 当同一属性发生写冲突时，固定以 $\Delta_{\text{user}}$ 为准，将 $\Delta_{\text{ai}}$ 冲突项列为可选备选。

---

## 07　两阶段技术与 AI 审片流水线

为兼顾**成片质量确定性**与**模型 Token 预算可控**（产品架构第 13、14 节），审片系统严格按“先零成本确定性引擎审计，后定向多模态审查”两阶段执行。

~~~mermaid
flowchart LR
    D["场景草稿 / 待交付版本"] --> G1["阶段一：引擎确定性与几何审计<br/>0 Token · 毫秒至秒级 · 100% 可复现"]
    G1 -->|阻断项 / 几何冲突| FIX["定位到帧号 + 对象 ID<br/>桌面高亮或交 AI 定向试改（最多 2 轮）"]
    G1 -->|几何与时钟通过| G2["阶段二：AI 视觉与声画定向审查<br/>仅抽检转场、关键落点与标记区间"]
    G2 -->|审美或节奏建议| HUMAN["创作者连续看听验收"]
    FIX --> G1
    HUMAN -->|确认交付| EXP["锁定快照导出 MP4 + 校验回执"]
~~~

### 阶段一：引擎确定性与几何审计（继承并扩展自 1.0 审计脚本）

1. **媒体、台词与色彩完备性**：校验所有引用素材 SHA-256、`contentEvidence` 台词无遗漏无重排、HDR/Dolby Vision 转 SDR 色彩证据完备、字体已就绪（`document.fonts.check`）且记录了任何 OFL 字体回退。
2. **随机跳帧确定性测试（Random-Seek Determinism）**：在每个时间映射节点（knot）的 `-1 / 0 / +1` 帧及区间中点抽样，对比“打乱顺序随机 `renderAt(t)`”与“全新页面加载 `renderAt(t)`”的像素差异，要求 `pixelsOverOne === 0`，彻底拦截自跑状态与未就绪图片解码。
3. **语义包围盒碰撞与排版审计（Semantic Geometry Audit）**：汇总 DOM 文本 `Range.getClientRects()`（来自 1.0 `typography_audit.mjs`）与自定义组件上报的 `getSemanticBounds()`，逐关键帧检测：
   - `foreground-card` / `foreground-text` 是否侵入 `subtitle-safe-zone` 或 `presenter-face`；
   - 文本是否超出舞台边界或被父级 `overflow: hidden/clip` 截断；
   - 最小字号与信息停留时长（字符数 / 停留秒数 CPS）是否低于当前画幅可读阈值。
4. **音频工程指标**：验证 BGM 显式绑定、独立 SFX 尾音跨越场景切点未被硬截断、人声侧链压限生效，以及整片混音符合 EBU R128 响度与真峰值门限。

### 阶段二：预算受控的 AI 审片与自动试改熔断

- **按需触发**：只有阶段一通过（或阶段一抓出具体遮挡帧需要自动布局修复）时，才截取问题时刻前后短片段/关键帧送入多模态模型，避免整片盲目抽帧计费。
- **两轮熔断（Circuit Breaker）**：针对同一审片问题，AI 自动生成修复草稿并重跑阶段一复验的循环**上限为 2 轮**。一旦复验通过即刻停止；若两轮仍未消除冲突、修复方案需要触碰 `locks`、需要增删原声或预计超出项目剩余预算，立即停止自动试改，保留原稿与候选草稿交由用户在桌面端裁决。

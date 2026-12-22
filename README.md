# Aqin 2.0

用本地口播生成可编辑工程，支持时间线、动效、修改历史、样式板和 MP4 导出。

[2.1 生产能力与验证范围](docs/production-2.1.md)包含整片编排、局部重配、逐组验收、对象编辑、修剪、字体、试听与换机测速。2.0 工程和交付格式继续可读。

## 准备

在工程根目录创建 Python 虚拟环境并激活，安装 Node.js、Chrome、FFmpeg 和 ffprobe。下面命令使用已经激活的 Python。Windows 可用 `py -3 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`。macOS 和 Linux 可用 `python3 -m venv .venv` 和 `source .venv/bin/activate`。

```sh
python -m pip install -r requirements-runtime.txt
npm ci
python -m aqin2.desktop --check --workspace ./work/demo
```

## 创作

```sh
python -m aqin2.desktop --workspace ./work/demo
python -m aqin2.autocut --help
python -m aqin2.specimen --help
python -m aqin2.editions
```

从桌面导入口播。也可以运行 `python -m aqin2.autocut input.mp4 --workspace ./work/demo`。原片已有成品混音时使用 `--keep-mix`。如需关闭时间和角标，使用 `--no-signature`。未安装本地转写模型时准备同一音轨的 SRT，或按转写安装说明配置模型。

在动效工作室搜索编号，按原生画幅、数量和时长选镜。03-A 的主体承接和 06-A 的音尾都需要预留空间。草图和实验变体可用 `python -m aqin2.editions quick/2/landscape/hero --workspace ./work/demo` 生成可编辑静音样片。软件会把源文件、字幕依据、动效组件、修订和交付凭据保存在本地工程里。导出后复核字幕、口型、动作衔接、声音和完整解码。

详见[工作台使用说明](aqin2/README.md)、[技能入口](.agents/skills/aqin-motion-polish/SKILL.md)和[第三方许可](THIRD_PARTY.md)。

导演精修使用 [$aqin-motion-polish 的 2.1 制作流程](.agents/skills/aqin-motion-polish/references/production21.md)。普通口播沿用七角色精修，按本期需求调用选镜、素材绑定、局部换镜、混音试听与动态复核。

## 导演参考

[制作约定](references/rules.md) · [视觉风格](references/style.md) · [手绘续接](references/handdrawn-animation.md) · [动作质量](references/motion-quality.md) · [素材来源](references/lottie-assets.md)

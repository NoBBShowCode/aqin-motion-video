# 导演精修 · Aqin 2.1

## 进入方式

先按[七角色工作流](crew.md)确认角色交付、返工方式和当前修订的导出条件。独立计划转入 Aqin 或从外部项目调用时，按[统一接口](interface.md)运行 `create --plan`。需要 2.1 选镜、动作落点、修剪、模板或换镜时优先按[按需制作](production21.md)使用 Skill 入口。以下保留工作台与原生 CLI 的操作说明。

在“口播自动成片”选择“导演精修 · 视觉选片与分镜”。新建后在“分镜”打开“导演分镜与抽帧审片”，每一张预览使用当前项目资源重新渲染，点击时间跳回镜头。已有早期工程先另存新项目制作，旧版没有自动升级。仅安装 Skill 不会给独立打包的旧版桌面程序新增菜单。

在含 aqin2/polish/direction.py 的仓库执行下列 PowerShell。替换本期实际路径，无证据图时去掉 --cutaway，无逐字稿时去掉 --srt。--music 可换成用户明确要求的 --no-music，已混音输入用 --keep-mix。自动听写与人脸检测需先按仓库指引部署。

```powershell
$py = '.venv/Scripts/python.exe'
$skill = (Resolve-Path '.agents/skills/aqin-motion-polish').Path
& $py -m aqin2.polish.setup_vision
& $py -m aqin2.autocut $inputVideo --workspace "$env:USERPROFILE/Aqin" --name $title --cinema --draft-only --srt $sourceSrt --subject $subject --cutaway $product --cutaway $scene --music $track
```

## 五项能力如何使用

1. **视觉选片。** 优先用户素材和已授权的同主体本地库。可用 --source-page 传入明确的公开 HTTPS 页面，保存来源。CLIP 以少量固定英文图像描述检索商品、部件、操作、活动、设计、标志和摄影等视觉类别。中文台词的角色判断由规划规则处理。模型在本机运行，首装下载权重并验摘要。遇到模型不可用、缺素材、黑画面、时长不足时看 sources.json 和工作台提示。标签回退、真人和图解都要据实说明。高相似度不能证明型号、身份、地点或授权。长视频的稀疏抽帧可能漏掉短动作，查看入点前后并在需要时指定源入点。
2. **分镜预览。** 读 timeline/storyboard.json 的 shots 与 polish.cinema.cards 对照内容依据。先看关键镜头和转场的真实渲染，整片用工作台分镜卡浏览。分镜卡中的意图是建片时的计划，文字、时间与抽帧以当前修订为准。发现文案或素材错误时先改工程再导出。
3. **图层拆解。** 竖屏订单与产品镜头可以保留透明度，或用 U²-NetP 从静态图片估计前景。按连通区域记录位置并分成可独立使用的 PNG。原始图片保留。观察细线、透明件和相接处。遮挡与重叠需要人工轮廓或独立源图，不能把二维零件拆分描述为真实三维重建。
4. **动效编排。** 按[动态镜头手册](motion.md)先安排动作、空间与接镜。竖屏扩展镜头按素材与语义选择对焦、拆件、相册、路径、真人推拉等动作。按真实关键词调整重音帧，驱动声音和前后遮罩。横屏与不适配的组沿用已有组件。新扩展单独记录，不能沿用 07-P 的认证结论。
5. **审片和返工。** 规划时检查相邻重复、长停留、过晚落点和靠边人脸。新片先自动调整安全范围内的落点或推近幅度。全片逐镜检查规则，另选最多四镜试渲染，真人运镜优先。返工镜头单独抽帧复查，仅在告警严格减少且检测到的人脸数量未减少时保留自动调整。到「七角色审片」看问题与责任角色，按 review.json 的 assignments 定位，处理后复审。现成电影的审片脚本只出报告，不写工程。

## 导出后对照

```powershell
& $py "$skill/scripts/screen.py" --repo $pwd --snapshot $revisionJson --video $movie --reference $referenceVideo --out $newReport --watch $newWatchHtml
```

使用对应的 revisions/rev-XXXX.json 和同帧数、同帧率、同尺寸的成片。参考片可省略。脚本逐帧扫描明暗与突变，按成片时钟定位音效，每镜另取两个时点检查层次、字幕区反差和人脸，另查低变化区间和近距离复用。参考片按分布比较亮度、对比、饱和度、边缘、暗部和变化量。参考片不同内容时不要硬套数值。同源 A/B 用 cutcheck.py 和剪辑映射对齐原声。全片音视频解码、音量、口型和连续观看按 [工程实作](aqin2.md) 另验。列出抽检范围与未完成项，保留旧工程和修订。

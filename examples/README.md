# 本地样片

在根目录安装依赖后，下面的例子会在单独的工作区建立可回退、可修改的无声草图。

```sh
python -m aqin2.editions quick/2/landscape/hero --workspace ./work/sample --params examples/title.json --title 春茶上新
python -m aqin2.desktop --workspace ./work/sample
```

在工作台确认首帧、文案、强调色和字数，再调整分镜。生成样式板用 `python -m aqin2.specimen --help`，查看可选画幅与参数用 `python -m aqin2.editions`。新口播进入自动成片流程，实拍证据与本期素材仍须复核。

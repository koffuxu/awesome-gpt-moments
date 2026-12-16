# 已揭晓的历史样例

此例仅用于复现。安装版和代码仓库均不含个人实拍视频和手写答案照片。复现时在本地提供原件并替换路径。请勿在新一轮猜测里读取此例。

从技能根目录运行。先按 references/run.md 配置环境。示例用历史首答，绝不能再把这次复现称为盲测。默认命令只预览，不改已有视频。

```bash
JOB="$(mktemp -d)"
DEMO="$PWD/examples/demo"
python scripts/main.py full "$JOB" --video "$DEMO/IMG_3831.mp4" --anchor 120,496,171 --radius 40
python scripts/main.py produce "$JOB" --record "$DEMO/record.json"
python scripts/main.py verify "$JOB" --answer "天下大同" --photo "$DEMO/IMG_3836.jpeg" --crop 350,686,840,935
python scripts/main.py preview "$JOB" --strokes "$STROKES"
```

本例分析副本为 910 × 512，共 412 帧。先看 3.7 到 5.4 秒一组，再检查约 6.2、8.0 和 9.5 秒后的三组。4.65 秒和 9.9 秒是两个回放窗口的起点。两处音频都来自原始素材。首选「天下大同」和照片一致。新视频要重新选点、听原声并独立分组。

新预览包含新增的「6.3 Astra」和「high」选择镜头。演示镜头未用于原始首答的模型鉴定。

# 运行指南

在包含 SKILL.md 的目录运行。首次使用时，先确认系统提供 FFmpeg 和 ffprobe、简体中文字体（如思源黑体或 Noto Sans CJK SC）、Python 3.10 以上。推荐 Python 3.11 或 3.12。网页镜头用本地 Chromium，无需登录 ChatGPT。用外部独立环境避免把依赖和输出写进技能包。已有依赖可复用。

```bash
ENV_DIR="$HOME/.cache/awesome-gpt-moments"
mkdir -p "$ENV_DIR"
python3 -m venv "$ENV_DIR/venv"
. "$ENV_DIR/venv/bin/activate"
python -m pip install -r requirements.txt
python -m playwright install chromium
npm install --prefix "$ENV_DIR" hanzi-writer-data@2.0.1
STROKES="$ENV_DIR/node_modules/hanzi-writer-data"
```

可用 `--chromium /绝对路径/浏览器可执行文件` 替代浏览器下载。字形数据用于标准笔顺示意，缺少数据时退回逐字淡入。使用相应字库时遵守其随附许可。Mac 上将整个目录放入个人代理的技能目录，例如 Hermes 的 `~/.hermes/skills/awesome-gpt-moments/`，保留目录层级。当前代理须能执行脚本、查看图片、分析声音和编辑图片。脚本不会替代理调用模型。

## 1　初始化与追踪

把示例路径换成本次输入，选择一个空任务目录。`full` 与 `guess` 共用测量步骤。做历史还原也先运行一次初始化，复用同一任务目录。省略 `--prompt` 时用默认原句。

```bash
JOB="/绝对路径/本期任务"
VIDEO="/绝对路径/本期视频.mp4"
PROMPT="用户原问题"
python scripts/main.py full "$JOB" --video "$VIDEO" --prompt "$PROMPT"
```

看 `meta.json` 和 `contact.jpg`。接触表每格宽 420 像素，左上角为从零计的帧号。用分析副本 `source.mp4` 的实际尺寸定坐标，不能用整张拼图坐标。举例，选中第 45 帧时先导出单帧，再把下面的坐标与半径改为实测值。半径应覆盖笔尾边缘，尽量少带背景。

```bash
ffmpeg -v error -y -i "$JOB/source.mp4" -vf 'select=eq(n\,45)' -frames:v 1 "$JOB/anchor.png"
python scripts/main.py track "$JOB" --anchor 45,420,156 --radius 35
```

分析副本固定 30 fps，每帧对应 1600 个 48 kHz 单声道采样。读 `check.jpg`、03、04、09 和 `clean.wav`。09 中 `track_xy_score` 依次存帧中心 x、y 和匹配分，低于 0.55 时不画圈。`dbfs` 为每帧音量，`events` 是声音活动段，`candidates` 是自动分组建议，时间单位为秒。03 含提笔，04 的底色是自动建议，报告中另记人工复核分组。匹配分与猜对概率无关。先复核，必要时重跑 track，再保存回答。

## 2　保存首答

助手在任务目录新建 `first.json`。下列为字段结构，内容全部替换。涉及字形的字段以原文顺序排列。

```json
{
  "guess": "",
  "reply": "只凭这一段，我还无法判断。",
  "quote": "只凭这一段，我还无法判断。",
  "reason": "说明哪些时段能观察到什么，哪些证据缺失。",
  "groups": [],
  "model": "未记录"
}
```

- `guess` 为首选原文，必须出现在 `reply` 中。`quote` 为首答中原样摘取的短句，含不确定语气，不超过 50 字。无法判断时只有 guess 留空。实际模型不详就写“未记录”。若有多轮对话，在 `followups` 里按顺序保存后续各轮的 `user` 和 `assistant` 原文。
- `groups` 如 `[[0.6,1.7],[2.1,3.7]]`，升序且不重叠。`replays` 可填两处实际回放起点，如 `[0.3,2.4]`。各留满 2 秒，含一小段落笔前原声。
- 可选 `candidates` 记录公开备选。`notes` 为每个字的简短线索，每条最多 23 字。`order` 为首选各字从零开始的完整展示顺序。`cover_frame` 为清晰帧编号。问题超过 90 字时另给 `prompt_excerpt`，逐字摘取短句，完整提问保留在记录里。

新挑战执行第一行。历史问答仅执行第二行，不可混用。

```bash
python scripts/main.py lock "$JOB" --record "$JOB/first.json"
# 或
python scripts/main.py produce "$JOB" --record "$JOB/first.json"
```

`seal.json` 对原回答、问题、视频分析副本、声音和分析数据做一致性校验。它防止误改，不是独立时间认证。只有完成这一步才读取真值。

## 3　核对与剪辑

```bash
python scripts/main.py verify "$JOB" --answer "$ANSWER" --photo "$PHOTO" --crop "$CROP"
python scripts/main.py preview "$JOB" --strokes "$STROKES"
python scripts/main.py render "$JOB" --strokes "$STROKES"
python scripts/main.py covers "$JOB"
```

`ANSWER` 为用户确认的文字。`PHOTO` 为原始手写答案路径，`CROP` 为校正 EXIF 方向后照片的左、上、右、下像素坐标，用半角逗号连接。保留纸张边距。无需裁切可省略 `--crop`。仅有文字时连同 `--photo` 一起省略。对比按位置计，忽略空格和常规标点，首选额外多字时即使各位置都对也不算全中。

预览后先检查分镜再渲染。封面命令只输出实拍底图和 `covers.json`。由代理按 prompts 生成两张图片与一份文案，放入任务目录，再执行以下命令。

```bash
python scripts/main.py pack "$JOB"
```

打包前会检查九个编号是否齐全、封面比例、视频分辨率、帧率、时长、音轨、解码及首答摘要。输出 `AI猜字挑战.zip`。交付前还需人工检查字幕、问号、音画同步和答案先后。

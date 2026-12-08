---
name: life-story-video
description: 把一个人一生的故事做成"人物一生故事线"纪念短片，自动完成故事线梳理、剧本、分镜、画面生成、旁白配音、背景音乐和成片合成。适用于退休纪念、生日献礼、金婚纪念、追思纪念、家族口述史、员工荣休、父亲节母亲节礼物等场景。当用户提供人物照片、故事梗概、时间节点、经历片段，或说"把人一生做成视频""做个纪念视频""复刻这种人生回顾短片""给爸妈/爷爷/领导做个一生的片子"时使用；也适用于用户只给一段口述/录音/采访稿，要求整理成故事线并拍成视频。
license: MIT
---

# 人物一生故事线短片

把一个真实人物的经历，做成类似"儿媳给铁路工人公公做退休礼物"的竖版人生纪念片：先做故事线，再做分镜，再生成画面与配音，最后自动合成带字幕和背景音乐的成片。

核心不是"做个视频"，而是**先把人的一辈子讲清楚，再让画面服从故事**。

## 何时用哪种制作路线

| 路线 | 画面来源 | 适用 | 成本/风险 |
|---|---|---|---|
| A 照片纪实 | 真实照片 + 推拉摇移 | 有老照片、要绝对真实、要批量 | 最低，最稳 |
| B AI 重演 | 按分镜生成实拍感镜头 | 缺照片、要电影感、有预算 | 高，人脸一致性有风险 |
| C 混合（默认） | A 为主体，B 只做 2-4 个情绪高点 | 大多数真实案例 | 中 |

默认走 C：**真实照片承载事实，AI 重演承载情绪**。涉及已故亲人出镜，一律用照片 + 画外音，不做 AI 复活正脸。

## 环境准备（换机器先跑这一步）

```bash
python scripts/doctor.py          # 自检：python / ffmpeg / 字体 / 滤镜
pip install -r requirements.txt   # 缺什么补什么
```

只需要 Python 3.8+、ffmpeg（`imageio-ffmpeg` 自带一份，无需单独装）、Pillow、numpy 和一个中文字体。macOS 用苹方、Linux 用 Noto CJK，`doctor.py` 会自动找。

想确认这台机器真能出片，跑一次自测（用占位素材，不需要任何外部文件）：

```bash
python scripts/init_project.py ./_demo --title "环境自测" --demo
python scripts/render.py ./_demo/project.json --draft
```

13 秒占位片，中文字幕不是方框、没被底部切掉，就说明可用。占位素材是轻音垫底，`qc.py` 会提示音量偏小，属正常。

## 三条硬规矩（决定成片像不像"活的"）

1. **不能全是静帧**。全片 2-5 个动态镜头，只给情绪高点；其余靠运镜。全静帧看三秒就是幻灯片。
2. **关键场面必须有人说话**。旁白交代事实，对白给情绪。一部片 2-4 处对白就够。
3. **对白必须落在动态镜头上**。人在说话，画面却纹丝不动，观众立刻出戏。

## 工作流

按顺序执行，每一步产出可审改的文件后再往下走。**第 2 步和第 3 步必须让用户确认再继续**，这两步返工最贵。

### 1. 收料：把口述变成档案

读 `references/input-schema.md`，按"人物档案卡 + 事件节点表"向用户收集，或从用户提供的文字/录音/采访稿里自动抽取。

必须拿到的：主角姓名或称呼、出生年、关键年份与事件、家庭关系、3-5 个最想被看见的细节、可用照片（尽量标注年份/人物/地点）、是否有人在世/已故、禁忌（不愿提及的事）。

缺失项列成清单一次性问用户，不要逐条追问。照片全部放到 `photos/`，按 `年份_事件.jpg` 命名。

### 2. 编剧：节点卡 + 时长预算

读 `references/story-craft.md`。把档案压缩成 6-9 张**节点卡**，每张卡四件事：年龄锚点 + 一个具体场景 + 一个动作细节 + 一句原话或旁白。

时长预算按中文旁白 4.5 字/秒估算：60 秒≈7 镜（每镜 30-38 字），3 分钟≈24 镜，5 分钟≈40 镜。

叙事必须包含：一个起点创伤或匮乏、一个转折（被谁托了一把）、一个高光（最骄傲的事）、一个今昔对照、一个献给句。避免形容词堆砌，凡是能用动作写的就不用形容词。

产出 `script.md`（节点卡表 + 逐镜旁白 + 结尾献词），请用户确认。

### 3. 分镜：可拍摄的表

读 `references/storyboard-and-prompts.md` 与 `references/motion-and-dialogue.md`。输出分镜表：镜号 / 时长 / 景别 / 运镜 / 画面描述 / 来源（photo|gen|video）/ 旁白 / 对白 / 字幕 / 音乐情绪。

分镜阶段就要标出哪几镜是动态、哪几镜有对白。**带对白的镜头默认动态**，这条不许省。

同时生成 `project.json`（结构见 `references/input-schema.md`），这是合成脚本唯一认的输入。请用户确认分镜表，确认后不再改结构。

### 4. 出画面

先把提示词批量生成出来，不要一镜一镜手写：

```bash
python scripts/prompt_build.py <项目目录>/project.json
```

它按 `characters` 里的锚点 + `era_props` + `scenes` 的 year/action/place/light/shot 拼好 `prompts/sXX-image.txt` 与 `sXX-video.txt`。**人物锚点全片逐字一致靠这一步保证**，不要手改生成的提示词，改 `project.json` 再重跑。

- **photo**：先做统一处理——去污修复、比例裁成 9:16 安全区、必要时上色。用图像编辑能力，不要重绘人脸。
- **gen**：按 `prompts/sXX-image.txt` 生成静态帧。
- **video**：用图生视频把情绪高点变成 5 秒真实微动（呼吸、点头、抬眼、雨丝、蒸汽、窗帘）。一次只给一个动作，必须写"保持外貌服装光线不变"。生成后放 `clips/s03.mp4`，`loop_mode` 用 `boomerang` 把 5 秒铺到台词长度。

所有画面统一到画布尺寸（默认 1080×1920），命名 `images/s01.png`、`clips/s03.mp4`。

**生成前必须先用 `estimate.py` 算钱并跟用户确认**（见下一条）。动态镜头按秒计费，先做 1 条验证风格，再批量。

### 5. 算成本（动手烧钱之前）

```bash
python scripts/estimate.py <项目目录>/project.json
python scripts/estimate.py <项目目录>/project.json --retry 2.0 --json
```

输出动态镜头条数与秒数、静帧张数、配音字数、估算成本与"成本×2/×3"的报价参考。把结果读给用户听，确认后再生成。`pricing.json` 的默认单价是占位示例，提醒用户换成自己账号的真实价格。

### 6. 出声音

- **旁白**：逐镜单独生成，每镜一个 wav，命名 `audio/s01.wav`，脚本按镜对齐。提示词要求"温暖克制、接近纪录片旁白、不要播音腔、句尾下沉"，并在末尾加 0.3 秒留白。
- **对白**：每个角色一套音色，全片不许换。一句不超过 12 字，说人话，允许"嗯""知道了"这种半句。对白文件命名 `audio/s03_shifu.wav`，在 `project.json` 的 `dialogue` 里写清 `speaker` 与 `text`，字幕会自动带"师傅："前缀。
- **BGM**：优先用项目 `bgm/` 里已授权的曲子；没有就用音频生成，只要器乐，不要人声。全片一个情绪基调，最多两个段落变化。**同时填 `audio.bgm_license`**（type/source/license/expires），交付模式会校验。
- 旁白文字与字幕必须逐字一致，改一个字就重新生成。

### 7. 对口型（可选，只在有对白的动态镜头上）

```bash
python scripts/lipsync.py <项目目录>/project.json --dry-run
python scripts/lipsync.py <项目目录>/project.json --scene s03 --cmd "<你的对口型命令，用 {video} {audio} {out}>" --write
```

没有本地模型也能用：`--dry-run` 会准备好 `build/lip_s03.wav` 并打印手动路线（剪映/可灵等），导出到 `clips/s03_lip.mp4` 后 `--write` 写回即可。`render.py` 会自动优先用对口型视频。

### 8. 合成

```bash
python scripts/init_project.py <项目目录> --title "小辉的一生"     # 新项目才需要
python scripts/render.py <项目目录>/project.json
python scripts/render.py <项目目录>/project.json --segment-seconds 150   # 3 分钟以上
```

`render.py` 自动做：逐镜时长按旁白长度对齐、Ken Burns 运镜、字幕烧制、旁白拼接、BGM 压低混音、淡入淡出、输出 `output/成片.mp4` 和 `output/字幕.srt`。

**3 分钟以上必须分段**（`--segment-seconds 120~150`），段内各自混音、BGM 用 `atrim` 偏移保持连续、段边界只留 0.001 秒假淡化，最后整体拼接。一次 40 镜不分段容易超时白跑。

依赖：ffmpeg（脚本会自动查找 `imageio-ffmpeg` 自带的二进制）、中文字体（默认微软雅黑）。缺 ffmpeg 时先 `pip install imageio-ffmpeg`。

### 9. 质检

```bash
python scripts/qc.py <项目目录>/project.json            # 过程自查
python scripts/qc.py <项目目录>/project.json --deliver  # 交付前，必须全绿
```

按 `references/qc-checklist.md` 逐条过：总时长、旁白溢出、黑帧、静音段、字幕错字、音量峰值、人脸失真。`--deliver` 额外硬校验 BGM 授权、对口型缺失、全静帧、目标时长偏差。**必须自己完整看一遍成片再交付**，脚本只能查机器能查的部分。

### 10. 交付

交付：成片 mp4、字幕 srt、分镜表、节点卡脚本、素材包目录。成片用 `present_files` 交付，不要用图片卡片。

如果客户需要自己改（换照片、改字幕、调音量），额外导出一份剪映草稿：

```bash
python scripts/export_jianying.py <项目目录>/project.json
# 若剪映版本打不开，用一份能打开的草稿做版本模板
python scripts/export_jianying.py <项目目录>/project.json --from-draft "<某草稿>/draft_content.json"
python scripts/export_jianying.py <项目目录>/project.json --check   # 结构自检
```

草稿含画面、旁白与BGM、字幕三条轨；标题卡会生成静态卡图补位。**该格式无官方文档、随版本变化**，交付说明里要写清"如打不开请用 --from-draft"。

## 硬性要求

- 旁白中出现的事实必须来自用户提供的资料，不许编造年份、职务、亲历事件。
- 已故亲人只能以照片、旧影像、画外音出现，不做拟真复活影像。
- 使用他人照片、音乐前确认授权；商用交付必须换成已授权 BGM，并在 `audio.bgm_license` 登记。
- 默认 9:16 竖版；仪式现场播放的大屏版本再出 16:9。
- 单镜 6-12 秒为宜，超过 14 秒必须有运镜或画面变化，否则观众会划走。
- **交付前必须跑 `qc.py --deliver` 并全绿**：授权、对口型、全静帧、目标时长四类硬校验。
- **3 分钟以上必须分段渲染**（`--segment-seconds 120~150`），不要指望一次跑完 40 镜。

## 参考文件

- `references/input-schema.md`：档案卡、节点表、project.json 字段规范（含 characters / lipsync / bgm_license）
- `references/story-craft.md`：节点卡公式、叙事模板、句式库、时长换算
- `references/storyboard-and-prompts.md`：分镜表格式、图像/视频/配音提示词模板
- `references/motion-and-dialogue.md`：动态镜头提示词公式、boomerang 循环、对白写法、音色表
- `references/music-and-mix.md`：BGM 情绪选曲表、混音参数、授权登记
- `references/qc-checklist.md`：交付前检查清单（含交付模式硬校验）

## 脚本

| 脚本 | 作用 |
|---|---|
| `scripts/init_project.py` | 建项目骨架；`--demo` 生成占位素材，可零依赖自测 |
| `scripts/prompt_build.py` | 按 characters/era_props/scenes 批量生成提示词，保证锚点逐字一致 |
| `scripts/estimate.py` | 生成前的成本估算与报价参考 |
| `scripts/lipsync.py` | 对白音轨抽取 + 外部对口型工具适配层 |
| `scripts/render.py` | 合成出片；`--segment-seconds` 支持长片分段 |
| `scripts/qc.py` | 质检；`--deliver` 为交付级硬校验 |
| `scripts/export_jianying.py` | 导出剪映草稿（视频/音频/字幕三轨），给客户继续改 |
| `scripts/doctor.py` | 环境自检（Python / ffmpeg / 字体 / 滤镜） |

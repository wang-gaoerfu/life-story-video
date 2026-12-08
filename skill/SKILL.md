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
python scripts/render.py ./_demo/project.json --draft --force    # 自测跳过闸门
```

13 秒占位片，中文字幕不是方框、没被底部切掉，就说明可用。占位素材是轻音垫底，`qc.py` 会提示音量偏小，属正常。

## 三条硬规矩（决定成片像不像"活的"）

1. **不能全是静帧**。全片 2-5 个动态镜头，只给情绪高点；其余靠运镜。全静帧看三秒就是幻灯片。
2. **关键场面必须有人说话**。旁白交代事实，对白给情绪。一部片 2-4 处对白就够。
3. **对白必须落在动态镜头上**。人在说话，画面却纹丝不动，观众立刻出戏。

## 工作流

**五个阶段，四道闸门（brief / story / images / clips）。** 闸门不是可选项：越往后越贵，必须在便宜的时候卡住。

| 闸门 | 卡住什么 | 通过后 |
|---|---|---|
| `brief` | 创作简报：素材盘点 + 七件事（基调/结构/视角/色彩/音乐/节奏/母题） | 才允许出提示词 |
| `story` | 故事线 + 分镜脚本（文字） | 才允许批量出图 |
| `images` | 全部分镜图（一次看全的拼图） | 才允许出动态片段、渲染 |
| `clips` | 分镜片段（逐条看） | 才允许拼成片 |

状态存在 `project.json` 的 `gates` 字段，随项目走：

```bash
python scripts/checkpoint.py <项目目录>/project.json                    # 卡在哪
python scripts/checkpoint.py <项目目录>/project.json --pass story --note "第3镜年份改成1987"
python scripts/checkpoint.py <项目目录>/project.json --reset images
```

**到闸门必须停下来问用户，并给出你的推荐（"我建议 X，因为 Y"），不要自己判过了。**
确实要先看个粗效果可以 `--force`，但交付版三道必须全过。

### 1. 收料：把口述变成档案

读 `references/input-schema.md`，按"人物档案卡 + 事件节点表"向用户收集，或从用户提供的文字/录音/采访稿里自动抽取。

必须拿到的：主角姓名或称呼、出生年、关键年份与事件、家庭关系、3-5 个最想被看见的细节、可用照片（尽量标注年份/人物/地点）、是否有人在世/已故、禁忌（不愿提及的事）。

缺失项列成清单一次性问用户，不要逐条追问。照片全部放到 `photos/`，按 `年份_事件.jpg` 命名。

### 2. 创作简报：先谈清楚"这条片是什么味道"（闸门 brief）

**这一步不能跳。** 素材不同，色彩、运镜、配乐、旁白口吻都必须不同；否则所有人的一生都长一个样。

```bash
python scripts/brief.py <项目目录>/project.json --init     # 读素材，生成 brief.md（3 个候选配方 + 推荐）
```

`brief.md` 里有素材盘点、七件必须谈清楚的事（基调/结构/视角/色彩/音乐/节奏/母题，各给候选）、以及一个 yaml 结论块。**把七件事逐条和客户谈**，改 yaml，再：

```bash
python scripts/brief.py <项目目录>/project.json --lock     # 写进 project.json 的 style / narrative
python scripts/checkpoint.py <项目目录>/project.json --pass brief --note "客户选了农家母亲那套"
```

七项缺一项 `--lock` 会拒绝——留空等于把选择权交回默认模板。配方库有 26 套（`brief.py --list` 查看），**但配方是起手式不是模具**：

- 一个人横跨两种身份：`preset: migrant-father+farm-mother`（前者给情绪与色彩，后者给镜头与音乐，母题合并，最多两级）
- 某几项不合适：直接覆盖 `palette` / `film_look` / `lens` / `mood` / `music` / `motion_amp` / `motion_prefer`
- 一套都不像：`preset: custom` + 必填 `film_look`

方法论与出处见 `references/style-recipes.md`。

`style` 落定后会自动影响：每条图像提示词的风格句、卡片底色与字幕颜色、默认运镜幅度、BGM 分段（`audio.bgm_cues`）。

### 3. 编剧：节点卡 + 时长预算

读 `references/story-craft.md`。把档案压缩成 6-9 张**节点卡**，每张卡四件事：年龄锚点 + 一个具体场景 + 一个动作细节 + 一句原话或旁白。

时长预算按中文旁白 4.5 字/秒估算：60 秒≈7 镜（每镜 30-38 字），3 分钟≈24 镜，5 分钟≈40 镜。

叙事必须包含：一个起点创伤或匮乏、一个转折（被谁托了一把）、一个高光（最骄傲的事）、一个今昔对照、一个献给句。避免形容词堆砌，凡是能用动作写的就不用形容词。

产出 `script.md`（节点卡表 + 逐镜旁白 + 结尾献词），**停在这里等确认**。客户改一个字都是在这一步最便宜。

### 4. 分镜：可拍摄的表

读 `references/storyboard-and-prompts.md` 与 `references/motion-and-dialogue.md`。输出分镜表：镜号 / 时长 / 景别 / 运镜 / 画面描述 / 来源（photo|gen|video）/ 旁白 / 对白 / 字幕 / 音乐情绪。

分镜阶段就要标出哪几镜是动态、哪几镜有对白。**带对白的镜头默认动态**，这条不许省。

同时生成 `project.json`（结构见 `references/input-schema.md`），这是合成脚本唯一认的输入。请用户确认分镜表，确认后不再改结构。

**闸门 1（story）**：故事线与分镜脚本一起给客户过一遍——时间点、人物称呼、有没有编造、每镜是否说得清、情绪有没有"顶"。给的是 Markdown 分镜表，不是 JSON。通过后：

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass story --note "<客户确认的要点>"
```

### 5. 出画面（需要 story 已过）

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

**闸门 2（images）**：所有分镜图出完，**拼成一张图一次看全**（不要一张张发，拼图才看得出节奏），检查人物是否同一人、年代是否正确、构图留白、有没有崩手崩脸。不合格只重生成那一张。通过后：

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass images
```

### 6. 算成本（动手烧钱之前）

```bash
python scripts/estimate.py <项目目录>/project.json
python scripts/estimate.py <项目目录>/project.json --retry 2.0 --json
```

输出动态镜头条数与秒数、静帧张数、配音字数、估算成本与"成本×2/×3"的报价参考。把结果读给用户听，确认后再生成。`pricing.json` 的默认单价是占位示例，提醒用户换成自己账号的真实价格。

### 7. 出声音

- **旁白**：逐镜单独生成，每镜一个 wav，命名 `audio/s01.wav`，脚本按镜对齐。提示词要求"温暖克制、接近纪录片旁白、不要播音腔、句尾下沉"，并在末尾加 0.3 秒留白。
- **对白**：每个角色一套音色，全片不许换。一句不超过 12 字，说人话，允许"嗯""知道了"这种半句。对白文件命名 `audio/s03_shifu.wav`，在 `project.json` 的 `dialogue` 里写清 `speaker` 与 `text`，字幕会自动带"师傅："前缀。
- **BGM**：优先用项目 `bgm/` 里已授权的曲子；没有就用音频生成，只要器乐，不要人声。全片一个情绪基调，最多两个段落变化。**同时填 `audio.bgm_license`**（type/source/license/expires），交付模式会校验。
- 旁白文字与字幕必须逐字一致，改一个字就重新生成。

### 8. 对口型（可选，只在有对白的动态镜头上）

```bash
python scripts/lipsync.py <项目目录>/project.json --dry-run
python scripts/lipsync.py <项目目录>/project.json --scene s03 --cmd "<你的对口型命令，用 {video} {audio} {out}>" --write
```

没有本地模型也能用：`--dry-run` 会准备好 `build/lip_s03.wav` 并打印手动路线（剪映/可灵等），导出到 `clips/s03_lip.mp4` 后 `--write` 写回即可。`render.py` 会自动优先用对口型视频。

### 9. 分段出片（需要 images 已过）

不要一条 10 秒的镜头一次生成——第 8 秒崩了整条作废。切成 4-10 秒一段：

```bash
python scripts/make_clips.py <项目目录>/project.json --plan 5      # 人像特写用 4-5，走动 5-8，空镜 8-10
python scripts/make_clips.py <项目目录>/project.json --list
python scripts/make_clips.py <项目目录>/project.json --prompt s03-2   # 带"第 k/N 段、承接上段"约束
python scripts/make_clips.py <项目目录>/project.json --done s03-2 --file clips/s03-2.mp4
python scripts/make_clips.py <项目目录>/project.json --reject s03-2 --why "脸漂了"   # 只重出这一段
python scripts/make_clips.py <项目目录>/project.json --check
python scripts/make_clips.py <项目目录>/project.json --merge       # 合成本镜并写回 scenes[].src
```

**闸门 3（clips）**：逐条看——人动得像人吗、首尾接得上吗、有没有崩手崩脸。不合格只 `--reject` 那一段，其它段不动。通过后：

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass clips
```

### 10. 合成（需要 clips 已过）

逐镜渲、逐镜看、最后拼：

```bash
python scripts/render.py <项目目录>/project.json --only s03        # 只渲这一镜到 renders/s03.mp4
python scripts/render.py <项目目录>/project.json --only s05        # 哪镜不对重渲哪镜
python scripts/render.py <项目目录>/project.json --assemble        # 拼成片 + 混 BGM + 出字幕，不重渲
```

整片一把出也行（`render.py <项目目录>/project.json`），但**长片建议逐镜 + assemble**：`--assemble` 会检查缺段、分辨率是否一致（混用 `--draft` 会拼不上）、每段时长与排期差多少。

**3 分钟以上必须分段**（`--segment-seconds 120~150`），段内各自混音、BGM 用 `atrim` 偏移保持连续、段边界只留 0.001 秒假淡化，最后整体拼接。一次 40 镜不分段容易超时白跑。

依赖：ffmpeg（脚本会自动查找 `imageio-ffmpeg` 自带的二进制）、中文字体（默认微软雅黑）。缺 ffmpeg 时先 `pip install imageio-ffmpeg`。

### 11. 质检

```bash
python scripts/qc.py <项目目录>/project.json            # 过程自查
python scripts/qc.py <项目目录>/project.json --deliver  # 交付前，必须全绿
```

按 `references/qc-checklist.md` 逐条过：总时长、旁白溢出、黑帧、静音段、字幕错字、音量峰值、人脸失真。`--deliver` 额外硬校验 BGM 授权、对口型缺失、全静帧、目标时长偏差。**必须自己完整看一遍成片再交付**，脚本只能查机器能查的部分。

### 12. 交付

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
- **四道闸门必须全过再出交付版**（brief / story / images / clips），`--force` 只给看粗效果用。
- **一部片只能有一个基调**：基调、主色、主要乐器、运镜幅度、母题必须来自这次素材，不许对所有人套同一套默认值。
- **不许编造不存在的场景**：素材没有的场面，用空镜、物件特写、文字卡代替，不用 AI 硬编。
- **动态镜必须切段生成**（默认 5 秒一段），某段不合格只重出该段，不许整条重来、更不许全片重来。
- **3 分钟以上必须分段渲染**（`--segment-seconds 120~150`），不要指望一次跑完 40 镜。

## 参考文件

- `references/input-schema.md`：档案卡、节点表、project.json 字段规范（含 characters / lipsync / bgm_license）
- `references/story-craft.md`：节点卡公式、叙事模板、句式库、时长换算
- `references/storyboard-and-prompts.md`：分镜表格式、图像/视频/配音提示词模板
- `references/motion-and-dialogue.md`：动态镜头提示词公式、boomerang 循环、对白写法、音色表
- `references/music-and-mix.md`：BGM 情绪选曲表、混音参数、授权登记
- `references/style-recipes.md`：26 套风格配方（含混搭/覆盖/custom）、叙事结构选型、母题与音乐定法、方法论出处（Story Spine / Ken Burns 等）
- `references/qc-checklist.md`：交付前检查清单（含交付模式硬校验）

## 脚本

| 脚本 | 作用 |
|---|---|
| `scripts/init_project.py` | 建项目骨架；`--demo` 生成占位素材，可零依赖自测 |
| `scripts/prompt_build.py` | 按 characters/era_props/scenes 批量生成提示词，保证锚点逐字一致 |
| `scripts/estimate.py` | 生成前的成本估算与报价参考 |
| `scripts/lipsync.py` | 对白音轨抽取 + 外部对口型工具适配层 |
| `scripts/brief.py` | 创作简报：读素材匹配风格配方、生成七件事清单、锁定 style/narrative |
| `scripts/checkpoint.py` | 四道确认闸门（brief/story/images/clips），未过不许往下走 |
| `scripts/make_clips.py` | 动态镜按秒切段、逐段生成与验收、坏的只重出那一段 |
| `scripts/render.py` | 合成出片；`--only` 逐镜渲、`--assemble` 只拼不重渲、`--segment-seconds` 长片分段 |
| `scripts/qc.py` | 质检；`--deliver` 为交付级硬校验 |
| `scripts/export_jianying.py` | 导出剪映草稿（视频/音频/字幕三轨），给客户继续改 |
| `scripts/doctor.py` | 环境自检（Python / ffmpeg / 字体 / 滤镜） |

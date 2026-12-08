---
name: life-story-video
description: 把一个人一生的故事做成"人物一生故事线"纪念短片，自动完成素材体检、故事线梳理、剧本、分镜、画面生成、旁白配音、背景音乐、分段出片与成片合成。主要面向退休人群（退休/荣休仪式、寿宴、金婚纪念、追思、家族留存），也适用于生日献礼、员工荣休、父亲节母亲节礼物。当用户提供人物照片、故事梗概、时间节点、经历片段，或说"把人一生做成视频""做个纪念视频""复刻这种人生回顾短片""给爸妈/爷爷/领导做个一生的片子"时使用；也适用于用户只给一段口述/录音/采访稿，要求整理成故事线并拍成视频。
license: MIT
---

# 人物一生故事线短片

把一个真实人物的经历，做成类似"儿媳给铁路工人公公做退休礼物"的人生纪念片：先谈清楚这条片是什么味道，再做故事线，再做分镜，再生成画面与配音，最后分段合成带字幕和背景音乐的成片。

核心不是"做个视频"，而是**先把人的一辈子讲清楚，再让画面服从故事**。

## 主要服务对象是退休的人

中国每年有上千万人退休，几亿退休人群。这类片子的真实条件是这样的，所有设计都围着它转：

| 现实条件 | 对做法的约束 |
|---|---|
| 素材是纸质老照片翻拍，模糊、偏色、比例乱 | 先做照片体检和安全区处理，不硬裁人脸 |
| 子女代做，说不清父母具体干什么活 | 用"用途与场合 + 人物气质"的问答把细节问出来 |
| 放映场合是退休宴、寿宴、告别厅的大屏 | 画幅和时长由场合定：竖版手机看，横版现场放 |
| 预算敏感，AI 生成按秒计费 | 真实照片为主，AI 只做 2-4 个情绪高点；先算钱再动手 |
| 现场几十人一起看，不能出错 | 四道闸门 + 分段出片，坏一段只重做一段 |
| 老人一辈子干的行当极多（农村、厂矿、海边、林区、糖厂、盐场……） | 配方是起手式不是模具，必须能混搭、覆盖、自定义 |

**不要一上来就开工。** 素材整理完要和客户谈风格、场合、基调、结构、母题，谈完锁进 `brief.md` 才允许出提示词。前期多花半小时，后期少返工几千块。

## 何时用哪种制作路线

| 路线 | 画面来源 | 适用 | 成本/风险 |
|---|---|---|---|
| A 照片纪实 | 真实照片 + 推拉摇移 | 有老照片、要绝对真实、要批量 | 最低，最稳 |
| B AI 重演 | 按分镜生成实拍感镜头 | 缺照片、要电影感、有预算 | 高，人脸一致性有风险 |
| C 混合（默认） | A 为主体，B 只做 2-4 个情绪高点 | 大多数真实案例 | 中 |

默认走 C：**真实照片承载事实，AI 重演承载情绪**。涉及已故亲人出镜，一律用照片 + 画外音，不做 AI 复活正脸。

具体到"这一镜用哪家、哪档、花多少钱"，读 `references/backend-playbook.md`，比价用 `scripts/backends.py`。**别把"用什么模型"当成一开始就要定的事**：先把故事定死，再按镜去买画面。

### 五条工具路线，原有全部保留，按手里的条件选

上面 A/B/C 说的是"画面从哪来"，这张表说的是"用什么做"。**五条都留着，能用哪条走哪条，也可以一个项目里混着用**：

| 路线 | 用什么 | 需要什么 | 单条成本 | 什么时候走这条 |
|---|---|---|---|---|
| ① 全本机 | ffmpeg + 真实照片 + 本机 TTS | Python + 字体 | 0 元 | 有照片、要稳、给家里人看；永远可用的兜底 |
| ② 宿主内置 | 宿主自带的图像/图生视频能力（豆包等） | 宿主额度 | 按宿主计费 | 缺照片、只要 2–4 个情绪高点 |
| ③ 云后端 | `cloud.py`：租机 / 云 ComfyUI / REST / Replicate | 一个 key 或一台租机 | 2–4 元/机时 或 按次 | 要跑开源模型、本机没显卡、素材不能出门 |
| ④ 第三方画布 | LibTV / 即梦 / 可灵网页 | 账号 | 会员或按秒 | 要一格一格改、要宫格看节奏、客户在旁边一起改 |
| ⑤ 混合 | 上面任意组合，逐镜指定 | 一样都不缺 | 30–80 元（3 分钟片） | 大多数真实商业单 |

第 ① 条是底线：**没有 key、没有显卡、没有额度，也照样能出片。**第 ②–④ 条是加分项，不是前置条件。

混着用时，用 `scenes[].backend` 记住这一镜是谁出的，别靠脑子：

```bash
python scripts/make_clips.py <项目目录>/project.json --done s03-1 --file clips/s03-1.mp4 --backend kling-v3
```

写回后 `backends.py --plan` 会把这几镜按已定价算，不再参与比价——**已经做好的镜头，不会被"更便宜的方案"悄悄改掉**。

## 环境准备（换机器先跑这一步）

```bash
python scripts/doctor.py          # 自检：python / ffmpeg / 字体 / 滤镜
pip install -r requirements.txt   # 缺什么补什么
```

只需要 Python 3.8+、ffmpeg（`imageio-ffmpeg` 自带一份，无需单独装）、Pillow、numpy、pyyaml 和一个中文字体。macOS 用苹方、Linux 用 Noto CJK，`doctor.py` 会自动找。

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

**十四个步骤，四道闸门（brief / story / images / clips）。** 闸门不是可选项：越往后越贵，必须在便宜的时候卡住。

| 闸门 | 卡住什么 | 通过后 |
|---|---|---|
| `brief` | 创作简报：场合 + 十一件事（基调/结构/视角/色彩/音乐/节奏/母题/人物气质/地域/性格类型） | 才允许出提示词 |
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

### 0. 商务与场合（有人付钱时先做，自己家做可跳过）

先定"卖给谁、卖多少、什么场合"，再谈创作。顺序不能反：场合决定时长与画幅，套餐决定采访次数，采访次数决定故事能有多厚。

```bash
python scripts/quote.py --list                                    # 四档套餐 + 全部增项 + B 端报价
python scripts/quote.py --tier standard --title "父亲的六十年" --client "王女士" --out 报价单.md
python scripts/quote.py --tier family --addon restore=10 --family 2
```

- 定价源只有一处：`data/packages.json`。改价改那里，不要改脚本，也不要口头报价。
- 场合怎么拍读 `references/occasions.md`（十六种场合的时长/结构/音乐/结尾/禁忌）。
- 客户还没定场合时，先问一句"这条片什么时候放、放给谁看"，比问预算有用。
- 涉及换脸、拟声、逝者素材，**先签授权再收素材**，模板见 `docs/19-合规与伦理.md`。
- 交付形态（竖屏/横屏/大屏/静音字幕/方言/分享版）在报价时就要写清，别等交付时加需求，见 `docs/18-交付与分发.md`。

底线：单人单条低于 2500 元不做，追思片低于 3500 元不做；`quote.py` 会提示，但不会替你改价。

### 1. 收料：把口述变成档案

读 `references/input-schema.md`，按"人物档案卡 + 事件节点表"向用户收集，或从用户提供的文字/录音/采访稿里自动抽取。

必须拿到的：主角姓名或称呼、出生年、关键年份与事件、家庭关系、3-5 个最想被看见的细节、可用照片（尽量标注年份/人物/地点）、是否有人在世/已故、禁忌（不愿提及的事）。

缺失项列成清单一次性问用户，不要逐条追问。照片全部放到 `photos/`，按 `年份_事件.jpg` 命名。

### 2. 照片体检（退休片必做）

老照片是这类片最大的坑：翻拍过暗、4:3 裁成 9:16 把人切掉一半、只有 800px 宽放大就糊。

```bash
python scripts/photo_prep.py <项目目录>                 # 体检报告 photos/照片体检.md
python scripts/photo_prep.py <项目目录> --sheet         # 拼联系表，给客户确认哪张要换
python scripts/photo_prep.py <项目目录> --fit --apply   # 出 9:16 安全区版到 photos/ready/，并写回 scenes[].src
python scripts/photo_prep.py <项目目录> --fit --aspect 16:9   # 现场大屏版
```

`--fit` 是**整图放进去 + 模糊背景填充**，不裁人脸；不要用"居中裁切"处理合影，会切掉人。分辨率不足 1080 宽的，让子女找出原片重拍一次（白天窗边、不打闪光灯、镜头与照片平行），比任何 AI 修复都管用。

### 3. 创作简报：先谈清楚"这条片是什么味道"（闸门 brief）

**这一步不能跳。** 素材不同，色彩、运镜、配乐、旁白口吻都必须不同；否则所有人的一生都长一个样。

```bash
python scripts/brief.py <项目目录> --init     # 读素材，生成 brief.md（十一件事 + 3 个候选配方 + 时代词加权）
python scripts/brief.py --list               # 看全部配方（40 套 + 10 组配色）
```

`brief.md` 里有素材盘点、十一件必须谈清楚的事、以及一个 yaml 结论块：

1. **用途与场合**（决定时长与画幅）：退休/荣休、寿宴、金婚、追思、家族留存
2. 情感基调
3. 叙事结构（职业线 / 交接式 / 故事脊椎 / 顺年 / 今昔对照 / 三幕 / 一封信念白）
4. 旁白视角
5. 色彩与影调
6. 音乐（乐器 + 速度，不要只写"温情"）
7. 节奏与时长
8. 场景母题（3-5 个能被拍出来的具体物件）
9. 人物气质（写看得见的行为，不写"勤劳朴实"这种形容词）
10. **地域**（东北 / 华北 / 西北 / 中原 / 江南 / 岭南 / 西南 / 新疆边疆 / 不确定）：决定屋子长什么样、光是什么色、桌上摆什么、说话什么口音
11. **性格类型**（寡言 / 热络 / 板正 / 急脾气 / 爱琢磨 / 爱开玩笑 / 温和）：决定姿态、机位距离、剪辑节奏、配音语气

> 配方（preset）管"他是干什么的、那个年代什么颜色"；**地域 + 性格这一层管"他是哪里人、什么脾气"**。两层是叠加关系，可以互相独立地换：同一个"农村父亲"配方，配东北是火炕棉门帘，配江南是河埠头竹椅，人物气质也不一样。数据在 `data/modifiers.json`，可以自己加省/地区、加性格类型。

**把十一件事逐条和客户谈**，改 yaml，再：

```bash
python scripts/brief.py <项目目录> --lock     # 写进 project.json，并自动过 brief 闸门
python scripts/brief.py <项目目录> --check    # 复查
```

十一项缺一项 `--lock` 会拒绝——留空等于把选择权交回默认模板。配方库有 40 套，覆盖厂矿、铁路、教师、医护、军旅、供销社、纺织、煤矿、渔民、长途司机、农村父亲、乡村教师、赤脚医生、放映员、理发师、早点摊、修车、林区、牧民、养蚕、戏班、糖厂、盐场、粮库、广播员等行当，**但配方是起手式不是模具**：

- 一个人横跨两种身份：`preset: migrant-father+farm-mother`（前者给情绪与色彩，后者给镜头与音乐，母题合并，最多两级）
- 某几项不合适：直接覆盖 `palette` / `film_look` / `lens` / `mood` / `music` / `motion_amp` / `motion_prefer`
- 一套都不像：`preset: custom` + 必填 `film_look`（这时 `--init` 会留空让你自己写，不会硬塞一个不像的）

时代词会自动加权：知青、下乡、三线、支边、参军、恢复高考、下岗、改制、买断、乡镇企业、供销社、粮票、包产到户、打工潮、深圳、东北、上海、新疆、北大荒……命中一个 +2 分。

方法论与出处见 `references/style-recipes.md`。

`style` 落定后会自动影响：每条图像提示词的风格句、卡片底色与字幕颜色、默认运镜幅度、BGM 分段（`audio.bgm_cues`）、剪映草稿的标题卡配色。

### 4. 编剧：节点卡 + 时长预算

读 `references/story-craft.md`。把档案压缩成 6-9 张**节点卡**，每张卡四件事：年龄锚点 + 一个具体场景 + 一个动作细节 + 一句原话或旁白。

时长预算按中文旁白 4.5 字/秒估算：60 秒≈7 镜（每镜 30-38 字），3 分钟≈24 镜，5 分钟≈40 镜。

叙事必须包含：一个起点创伤或匮乏、一个转折（被谁托了一把）、一个高光（最骄傲的事）、一个今昔对照、一个献给句。避免形容词堆砌，凡是能用动作写的就不用形容词。

产出 `script.md`（节点卡表 + 逐镜旁白 + 结尾献词），**停在这里等确认**。客户改一个字都是在这一步最便宜。

### 5. 分镜：可拍摄的表

读 `references/storyboard-and-prompts.md`。输出分镜表：镜号 / 时长 / 景别 / 运镜 / 画面描述 / 来源（photo|gen|video）/ 旁白 / 对白 / 字幕 / 音乐情绪。

分镜阶段就要标出哪几镜是动态、哪几镜有对白。**带对白的镜头默认动态**，这条不许省。

同时生成 `project.json`（结构见 `references/input-schema.md`），这是合成脚本唯一认的输入。

**闸门 `story`**：故事线与分镜脚本一起给客户过一遍——时间点、人物称呼、有没有编造、每镜是否说得清、情绪有没有"顶"。给的是 Markdown 分镜表，不是 JSON。通过后：

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass story --note "<客户确认的要点>"
```

### 6. 出提示词（需要 story 已过）

```bash
python scripts/prompt_build.py <项目目录>/project.json
```

自然语言成句，顺序固定：**人物锚点 → 动作 → 环境 → 地域 → 年代 → 光线 → 景别 → 影调 → 人物气质 → 性格动作 → 负面约束**。人物锚点全片逐字一致靠这一步保证；不要手改生成的提示词，改 `project.json` 再重跑。视频提示词额外包含"首帧保持不变 + 镜头运动 + 微动作 + 尾部质感"，超过 500 字符会提醒你拆。

### 7. 出画面（需要 story 已过）

- **photo**：用第 2 步的 `photos/ready/` 版本；需要修复的用图像编辑能力去污、上色，**不要重绘人脸**。
- **gen**：按 `prompts/sXX-image.txt` 生成静态帧。
- **video**：用图生视频把情绪高点变成 4-6 秒真实微动（呼吸、点头、抬眼、雨丝、蒸汽、窗帘）。一次只给一个动作，必须写"保持外貌服装光线不变"。生成后放 `clips/s03.mp4`，`loop_mode` 用 `none`（真实片段不倒放）。

所有画面统一到画布尺寸（默认 1080×1920），命名 `images/s01.png`、`clips/s03.mp4`。

**生成前必须先用 `estimate.py` 算钱并跟用户确认**。动态镜头按秒计费，先做 1 条验证风格，再批量。

**闸门 `images`**：所有分镜图出完，**拼成一张图一次看全**（不要一张张发，拼图才看得出节奏），检查人物是否同一人、年代是否正确、构图留白、有没有崩手崩脸。不合格只重生成那一张。

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass images
```

### 7.5 选后端：别问哪家最好，问这一镜值多少钱（需要 story 已过）

**这一步是可选的叠加，不替换第 7 步。**没有 key、没有预算、就 20 张照片，直接按第 7 步走就行——`photo` 用真实照片、`gen` 用宿主能力、`video` 用图生视频，一条都不用改。

只有当你要在几家之间选、要报价、要一格一格改画面时，才用下面这些：

`data/backends.json` 登记了八类能力（静帧 / 动态 / 照片微动 / 配音 / 音乐 / 对口型 / 修复 / 超分）、20+ 后端、公开刊例价与出处。方法见 `references/backend-playbook.md`。

```bash
python scripts/backends.py --list                                   # 全表比价
python scripts/backends.py --cap video --seconds 30 --quality 3      # 30 秒动态，要能交片的档
python scripts/backends.py --plan <项目目录>/project.json             # 逐镜分配 + 三档总价
python scripts/backends.py --check                                  # 本机 key / CLI / ffmpeg
```

三条规矩，每条都是钱：

1. **真实照片优先**：3 分钟片混合路线约 30–80 元，全片 AI 生成 720p 约 285 元、1080p 约 714 元。
2. **先试拍再正式出**：每镜先用最低质档（0.23–0.50 元/秒）确认方向，对了再换平衡档。
3. **切段**：5 秒一段，崩了只重那 5 秒；整条重跑等于给废片付钱。

`--plan` 给三档：**最省**（试拍，不能交片）、**平衡**（默认，720p 可交片）、**最好**（1080p/大屏）。三档差价和代价一起打印，直接拿去和客户谈。默认平衡档不是最便宜那个，是性价比拐点那个——平台一改价，拐点就挪，所以每次重新跑，不要记死某个型号。

要一格一格改画面、要让 Agent 直接建画布，导一份 LibTV 画布包：

```bash
python scripts/export_libtv.py <项目目录>/project.json            # 出 libtv/（节点图 + 镜头清单 + 参考图）
python scripts/export_libtv.py <项目目录>/project.json --check
```

画布上按 `nodes.json` 摆节点，用它的 25 宫格看节奏、角色三视图锁人、片段重拍只换一格；出片放回 `clips/`、`images/` 再 `render.py --assemble`。

**但画布不是必须的，别默认就上。** 单条 3 分钟、素材就是 20 张照片、一次过，用第 7 步最省事；画布真正的价值在三种情况：客户要当场一格格改、几十镜要看整体节奏、同一人物要在很多镜里保持一致。判断标准是**"这条片要改几轮"**，不是"哪个平台更先进"。

**没有本机模型不等于做不了**：本机 0 元的路线（真实照片 + 运镜 + 本机 TTS）永远可用，生成只是加分项。

### 8. 算成本（动手烧钱之前）

```bash
python scripts/estimate.py <项目目录>/project.json
python scripts/estimate.py <项目目录>/project.json --retry 2.0 --json
python scripts/backends.py --plan <项目目录>/project.json     # 按真实后端比价，给三档
```

`estimate.py` 用 `pricing.json` 的单价算"这一版要多少钱"；`backends.py --plan` 用 `backends.json` 算"换哪家能省多少"。两个都跑一遍再报价。

输出动态镜头条数与秒数、静帧张数、配音字数、估算成本与"成本×2/×3"的报价参考。把结果读给用户听，确认后再生成。单价默认是占位示例；把 `data/pricing.example.json` 复制成 `data/pricing.json` 改成真实价格，脚本会自动用它。

### 9. 出声音

- **旁白**：逐镜单独生成，每镜一个 wav，命名 `audio/s01.wav`，脚本按镜对齐。提示词要求"温暖克制、接近纪录片旁白、不要播音腔、句尾下沉"，并在末尾加 0.3 秒留白。
- **对白**：每个角色一套音色，全片不许换。一句不超过 12 字，说人话，允许"嗯""知道了"这种半句。对白文件命名 `audio/s03_shifu.wav`，在 `project.json` 的 `dialogue` 里写清 `speaker` 与 `text`，字幕会自动带"师傅："前缀。
- **BGM**：优先用项目 `bgm/` 里已授权的曲子；没有就用音频生成，只要器乐，不要人声。全片一个情绪基调，最多两个段落变化。**同时填 `audio.bgm_license`**（type/source/license/expires），交付模式会校验。
- 旁白文字与字幕必须逐字一致，改一个字就重新生成。

### 10. 对口型（可选，只在有对白的动态镜头上）

```bash
python scripts/lipsync.py <项目目录>/project.json --dry-run              # 先看请求，不花钱
python scripts/lipsync.py <项目目录>/project.json --provider ssh --write  # 租的 GPU 机
python scripts/lipsync.py <项目目录>/project.json --provider comfyui      # 云 ComfyUI
python scripts/lipsync.py <项目目录>/project.json --provider http         # 任意 REST / 聚合平台
python scripts/lipsync.py <项目目录>/project.json --scene s03 --cmd "<本机命令 {video} {audio} {out}>" --write
```

**没有本机模型不等于做不了**：`scripts/cloud.py` 支持四种后端——`ssh`（仙宫云/AutoDL/揽睿 租机，2-4 元/时，最省）、`comfyui`（云上工作流）、`http`（WaveSpeed 这类聚合 API）、`replicate`（按次，只收公网 URL）。配置复制 `data/cloud.example.json` 到项目下改名 `cloud.json`，四套并存、改 `provider` 一行切换。先 `--dry-run` 看请求与等价 curl，再真跑。方法与排错见 `docs/14-云服务接入.md`。

`render.py` 会自动优先用 `clips/<id>_lip.mp4`。**不想花钱也可以不做**：默认是"人在动 + 有人在说话"，旁白为主、对白少而短，观感同样成立；真要做逐字对口型时再走上面任一条。

### 10.5 锁脸（跨年龄一致性，只有"一眼不像本人"时才做）

L1 锚点文字管粗特征，L2 生成时带参考图管轮廓，L3 换脸管五官。三层不用全上：

```bash
python scripts/faceswap.py <项目目录>/project.json --anchor photos/1978_本人.jpg --dry-run
python scripts/faceswap.py <项目目录>/project.json --anchor 1978.jpg --scene s03 --write
```

原图留 `<id>_raw.png`，结果 `<id>_swap.png`。**一张锚点只锁一个年龄段**（按 `characters[].eras` 分别准备），别拿 20 岁的照片换 60 岁的脸。换完必看耳廓、下颌线、发际线、眼神光四处。伦理红线：逝者不做复活式换脸。

### 11. 分段出动态（需要 images 已过）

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

`--merge` 会自动把该镜的 `loop_mode` 改成 `none`（真实片段不倒放），拼出来比镜头短会提示定格补足。

**闸门 `clips`**：逐条看——人动得像人吗、首尾接得上吗、有没有崩手崩脸。不合格只 `--reject` 那一段，其它段不动。

```bash
python scripts/checkpoint.py <项目目录>/project.json --pass clips
```

### 12. 合成（需要 clips 已过）

逐镜渲、逐镜看、最后拼：

```bash
python scripts/render.py <项目目录>/project.json --only s03        # 只渲这一镜到 renders/s03.mp4
python scripts/render.py <项目目录>/project.json --assemble        # 拼成片 + 混 BGM + 出字幕，不重渲
```

整片一把出也行（`render.py <项目目录>/project.json`），但**长片建议逐镜 + assemble**：`--assemble` 会检查缺段、分辨率是否一致、每段时长与排期差多少。

**3 分钟以上必须分段**（`--segment-seconds 120~150`），段内各自混音、BGM 用 `atrim` 偏移保持连续、段边界只留 0.001 秒假淡化，最后整体拼接。

依赖：ffmpeg（脚本会自动查找 `imageio-ffmpeg` 自带的二进制）、中文字体（默认微软雅黑）。

### 13. 质检

```bash
python scripts/qc.py <项目目录>/project.json                    # 过程自查
python scripts/qc.py <项目目录>/project.json --review          # 出 output/review-分镜.md 给客户确认
python scripts/qc.py <项目目录>/project.json --deliver         # 交付前，必须全绿
```

除了时长/黑帧/静音/峰值，还会查：年份是否递增、年龄与出生年是否自洽、母题在分镜里出现了几个、连续 3 镜同运镜、单独改风格的镜头是否过多、退休/追思片有没有结尾卡、闸门是否全过。按 `references/qc-checklist.md` 逐条过。**必须自己完整看一遍成片再交付**，脚本只能查机器能查的部分。

### 14. 交付

交付：成片 mp4、字幕 srt、分镜表、节点卡脚本、素材包目录。成片用 `present_files` 交付，不要用图片卡片。

如果客户需要自己改（换照片、改字幕、调音量），额外导出一份剪映草稿：

```bash
python scripts/export_jianying.py <项目目录>/project.json
python scripts/export_jianying.py <项目目录>/project.json --from-draft "<某草稿>/draft_content.json"
python scripts/export_jianying.py <项目目录>/project.json --check   # 结构自检
```

草稿含画面、旁白与BGM、字幕三条轨；标题卡按 `style.palette` 配色生成静态卡图补位。**该格式无官方文档、随版本变化**，交付说明里要写清"如打不开请用 --from-draft"。

## 硬性要求

- 旁白中出现的事实必须来自用户提供的资料，不许编造年份、职务、亲历事件。
- 已故亲人只能以照片、旧影像、画外音出现，不做拟真复活影像。
- 使用他人照片、音乐前确认授权；商用交付必须换成已授权 BGM，并在 `audio.bgm_license` 登记。
- 画幅与时长由场合定：退休宴/手机看 9:16、3 分钟；寿宴/告别厅大屏 16:9；家族留存可 5 分钟。
- 单镜 6-12 秒为宜，超过 14 秒必须有运镜或画面变化，否则观众会划走。
- **交付前必须跑 `qc.py --deliver` 并全绿**：授权、对口型、全静帧、目标时长四类硬校验。
- **四道闸门必须全过再出交付版**（brief / story / images / clips），`--force` 只给看粗效果用。
- **一部片只能有一个基调**：基调、主色、主要乐器、运镜幅度、母题必须来自这次素材，不许对所有人套同一套默认值。
- **不许编造不存在的场景**：素材没有的场面，用空镜、物件特写、文字卡代替，不用 AI 硬编。
- **动态镜必须切段生成**（默认 5 秒一段），某段不合格只重出该段，不许整条重来、更不许全片重来。
- **3 分钟以上必须分段渲染**（`--segment-seconds 120~150`），不要指望一次跑完 40 镜。
- **照片先体检再处理**：比例不对用 `--fit` 安全区，不要居中硬裁。
- **报价里的画面成本必须来自 `data/backends.json` 或客户自己的真实账单**，不许凭印象写"大概几毛钱一秒"；平台一改价就重跑 `backends.py --plan`。

## 参考文件

- `references/input-schema.md`：档案卡、节点表、project.json 字段规范（含 characters / lipsync / bgm_license / gates）
- `references/story-craft.md`：节点卡公式、叙事模板、句式库、时长换算
- `references/storyboard-and-prompts.md`：分镜表格式、图像/视频/配音提示词模板与官方出处
- `references/motion-and-dialogue.md`：动态镜头提示词公式、loop_mode 选择、对白写法、音色表
- `references/music-and-mix.md`：BGM 情绪选曲表、混音参数、授权登记
- `references/style-recipes.md`：40 套风格配方（含混搭/覆盖/custom）、地域与性格修饰层、时代烙印表、叙事结构选型、母题与音乐定法、方法论出处
- `references/qc-checklist.md`：交付前检查清单（含退休场景专项与叙事一致性）
- `references/photo-restore.md`：老照片修复/上色的分档判断、提示词写法、四条验收标准与禁止修复的边界
- `references/backend-playbook.md`：后端选型手册——质档定义、三条花钱规矩、决策树、比价与 LibTV 接法
- `references/occasions.md`：十六种场合的时长/画幅/结构/音乐/结尾/禁忌/套餐对应
- `references/interview-kit.md`：120 问提问卡、30 句追问、12 种情绪应对、设备检查单、电话预采访

## 脚本

| 脚本 | 作用 |
|---|---|
| `scripts/init_project.py` | 建项目骨架；`--demo` 生成占位素材，可零依赖自测 |
| `scripts/photo_prep.py` | 照片体检、联系表、9:16 / 16:9 安全区批处理 |
| 仓库根 `tests/test_preset_match.py` | 配方/地域/性格回归：35 条素材，改 tags 或加配方后必跑 |
| `scripts/brief.py` | 创作简报：匹配配方、十一件事清单、锁定 style/narrative、自动过 brief 闸门 |
| `scripts/prompt_build.py` | 按 characters/era_props/scenes 批量生成自然语言提示词，保证锚点逐字一致 |
| `scripts/estimate.py` | 生成前的成本估算与报价参考 |
| `scripts/backends.py` | 后端比价与逐镜分配：八类能力、20+ 后端、三档总价、本机可用性自检 |
| `scripts/export_libtv.py` | 导出 LibTV 画布包（节点图 + 镜头清单 + 参考图），画布上逐格改 |
| `scripts/quote.py` | 报价单生成：套餐 + 增项 + 家族折扣 + 定金拆分（读 `data/packages.json`） |
| `scripts/lipsync.py` | 对白音轨抽取 + 本机命令 / 四种云后端 |
| `scripts/cloud.py` | 云适配层：ssh 租机、云 ComfyUI、通用 REST、Replicate（`--dry-run` 先看请求） |
| `scripts/faceswap.py` | 锁脸：用锚点照片把生成图的脸换回来（跨年龄一致性 L3） |
| `scripts/checkpoint.py` | 四道确认闸门（brief/story/images/clips），未过不许往下走 |
| `scripts/make_clips.py` | 动态镜按秒切段、逐段生成与验收、坏的只重出那一段 |
| `scripts/render.py` | 合成出片；`--only` 逐镜渲、`--assemble` 只拼不重渲、`--segment-seconds` 长片分段 |
| `scripts/qc.py` | 质检；`--review` 出分镜确认稿，`--deliver` 为交付级硬校验 |
| `scripts/export_jianying.py` | 导出剪映草稿（视频/音频/字幕三轨），给客户继续改 |
| `scripts/doctor.py` | 环境自检（Python / ffmpeg / 字体 / 滤镜） |

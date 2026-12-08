# 人物一生故事线视频 · life-story-video

![封面](examples/preview/banner.png)

> 把一个人的一辈子，做成一部能让人当场安静下来的短片。
> 你给照片、年份和几件小事，它给你故事线、分镜、画面、配音、字幕、成片。

**主要做退休**：荣休仪式、退休家宴、寿宴、金婚、追思、家族留存。中国有几亿退休人群，子女想给父母做条片子，却常说不清他们具体干了什么——这套流程就是为这种条件设计的。

<sub>封面为项目自制生成图（静物，无真人）。仓库不收录任何参考片、他人作品或客户素材的截图。</sub>

一套可被 AI Agent 直接调用的技能包（Skill），也是一套能独立运行的本地渲染管线。核心不是"生成视频"，而是**先把人的一辈子讲清楚，再让画面服从故事**。

---

## 为什么做这个

网上教你做"家人纪念视频"的教程，最后大多落成同一种东西：照片一张张切过去，配一段煽情 BGM，字幕写"父爱如山"。

真正打动人的片子不这么拍。它靠三件事：

1. **具体**——不是"他很辛苦"，而是"鞋湿透了，他站在门口不肯进来"。
2. **会说人话**——不是旁白替他总结一生，而是师傅说一句"没看清就问，别靠猜"。
3. **人在动**——人在说话、在点头、在抬眼，画面才是活的。

这个项目把这三件事拆成了可执行的流程、模板和脚本。

---

## 市场在哪：三个数字

| 数字 | 含义 |
|---|---|
| 60 岁以上 **3.1 亿**，占 22.0% | 国家统计局 2024 年公报 |
| 城镇职工养老保险**离退休人员 1.47 亿** | 人社部 2024 年公报，最接近"退休人员"的官方口径 |
| 银发经济 **约 7 万亿**，2035 年预计 30 万亿 | 《银发经济蓝皮书（2024）》 |

再补两个：老年大学约 10.5 万所、线上线下学员约 3000 万，只覆盖 60+ 人口的 8% 左右；60 岁以上网民 1.56 亿——片子要能自己在家族群里转。

**但市场不是空白，是分层。** 模板工具 0–99 元、AI 回忆录 399–3000 元、纪念视频工作室 1999 元起、采访式人生故事 5999 元起、专业家族纪录片 1–5 万元。中间 **3000–9000 元、采访驱动、7–15 天、可改可迭代** 这一段是空的，本项目就落在这里。

完整的数据、竞品拆解、单位经济与渠道打法见 [docs/15 市场与竞争格局](docs/15-市场与竞争格局.md)。

---

## 三条硬规矩

| # | 规矩 | 为什么 |
|---|---|---|
| 1 | 全片 2-5 个动态镜头，只给情绪高点 | 全是静帧，看三秒就是 PPT；全是动态，成本爆炸还容易假 |
| 2 | 关键场面必须有人说话，一部片 2-4 处对白 | 旁白交代事实，对白给情绪，这是纪录片和念稿的分界线 |
| 3 | 对白必须落在动态镜头上 | 人在说话画面纹丝不动，观众立刻出戏 |

这三条写进了技能主文件，Agent 每次执行都会检查。

---

## 它解决了哪些具体问题

| 做纪念片常见的坑 | 这里的做法 | 命令 |
|---|---|---|
| 老照片斜拍、偏暗、4:3 裁成 9:16 把人切掉 | `photo_prep.py`：体检报告 + 联系表 + 安全区批处理（整图放进去、背景虚化，不裁人脸） | `python skill/scripts/photo_prep.py ./项目 --fit --apply` |
| 所有片子都是暖褐+钢琴+缓推，一眼 AI 味 | 40 套风格配方 × 8 个地域 × 7 种性格：基调/结构/色彩/音乐/母题逐项谈定，写进 `style` 驱动提示词与画面 | `python skill/scripts/brief.py ./项目 --init` |
| 一把梭到底，客户说"第三段不对"要全片重来 | `checkpoint.py`：简报 / 故事线 / 分镜图 / 片段四道闸门，不过不许往下走 | `python skill/scripts/checkpoint.py ./项目/project.json` |
| 一个 10 秒镜头崩了，整条作废 | `make_clips.py`：按 5-10 秒切段，逐段验收，坏的只重出那一段 | `python skill/scripts/make_clips.py ./项目/project.json --plan 5` |
| 渲完才发现某镜不对 | `render.py --only` 逐镜渲、`--assemble` 只拼不重渲 | `python skill/scripts/render.py ./项目/project.json --only s03` |
| 3 分钟以上一次渲染会超时 | `render.py --segment-seconds`：分段渲染，BGM 用 `atrim` 偏移保持连续 | `--segment-seconds 150` |
| 跨年龄人物会漂 | 三层：锚点逐字一致（L1）→ 生成带参考图（L2）→ 生成后按锚点换脸（L3） | `python skill/scripts/faceswap.py ./项目/project.json --anchor 1978.jpg --write` |
| 动态镜头按秒计费，报价靠拍脑袋 | `estimate.py`：条数、秒数、字数、成本、报价参考一次算完 | `python skill/scripts/estimate.py ./项目/project.json` |
| 对白只有"人在动"，嘴型对不上 | `lipsync.py` + `cloud.py`：音轨自动拼好，后端四选一——租机（ssh）、云 ComfyUI、任意 REST、Replicate | `python skill/scripts/lipsync.py ./项目/project.json --provider ssh --write` |
| 本机没显卡、装不了 Wav2Lip | `cloud.py` 四后端一份配置，`provider` 改一行切换；`--dry-run` 先看请求再花钱 | `python skill/scripts/cloud.py plan ./项目/cloud.json --kind lipsync --video a.mp4 --audio b.wav` |
| 不知道该收多少钱，报价靠拍脑袋 | 四档套餐 + 13 项增项 + 家族折扣 + 定金拆分，一份 JSON 定价源 | `python skill/scripts/quote.py --tier standard` |
| 换个场合还按老一套拍 | 十六种场合的结构/音乐/结尾/禁忌，先对场合再动笔 | `skill/references/occasions.md` |
| 采访问不出东西，老人只说「都挺好」 | 120 问提问卡 + 30 句追问 + 12 种情绪应对 | `skill/references/interview-kit.md` |
| 商用 BGM 授权靠自觉 | `audio.bgm_license` 字段 + `qc.py --deliver` 硬校验 | `python skill/scripts/qc.py ./项目/project.json --deliver` |
| 交付是个死文件，客户改一个字就要重渲 | `export_jianying.py`：导出视频/音频/字幕三轨的剪映草稿，客户自己拖 | `python skill/scripts/export_jianying.py ./项目/project.json` |

这些能力的代码与文档都在仓库里，但**受账号额度限制，整片实测还没做完**——跑通了欢迎开 Issue 反馈，跑不通更欢迎，那正是这个项目最需要的东西。

---

## 快速开始

> 第一次来，建议先看 [docs/00-使用说明](docs/00-使用说明.md)：它讲清了**能跑在哪、不能跑在哪**，以及一分钟自测怎么做。

### 0. 一分钟自测（不需要任何素材）

```bash
python skill/scripts/init_project.py ./_demo --title "环境自测" --demo
python skill/scripts/render.py ./_demo/project.json --draft --force   # --force 跳过四道确认闸门，仅自测用
python skill/scripts/qc.py     ./_demo/project.json
python tests/test_preset_match.py                            # 配方回归：35 条素材是否落到该落的配方
```

出一段 13 秒占位片，中文字幕正常，就说明这台机器能干活。

### 1. 装环境

```bash
git clone https://github.com/wang-gaoerfu/life-story-video.git
cd life-story-video
pip install -r skill/requirements.txt
python skill/scripts/doctor.py      # 自检：python / ffmpeg / 字体 / 滤镜
```

只需要 Python 3.8+、ffmpeg（`imageio-ffmpeg` 会自带一个，不用单独装）、Pillow、numpy、pyyaml、一个中文字体。

### 2. 建项目

```bash
python skill/scripts/init_project.py ./我的项目 --title "某某的一生"
```

会生成目录骨架、`project.json` 模板，以及 `archive.md` / `script.md` / `storyboard.md` 三张空表。

### 3. 按步骤跑（九步的含义见下面「工作流」）

```bash
# ② 照片体检：先知道自己手里是什么牌
python skill/scripts/photo_prep.py ./我的项目 --sheet --fit --apply

# ③ 创作简报：十一件事谈完再锁，锁了才能往下走
python skill/scripts/brief.py ./我的项目 --init
python skill/scripts/brief.py ./我的项目 --lock

# ④ 故事线与分镜：Agent 写 script.md / storyboard.md，客户逐条确认后放行
python skill/scripts/checkpoint.py ./我的项目/project.json --pass story

# ⑤ 出静帧：批量出提示词 → 逐镜生成 → 客户看拼图确认
python skill/scripts/prompt_build.py ./我的项目/project.json
python skill/scripts/checkpoint.py ./我的项目/project.json --pass images

# ⑥ 出动态片段：按 5-10 秒切段，逐段验收，坏的只重做那一段
python skill/scripts/make_clips.py ./我的项目/project.json --plan 5
python skill/scripts/checkpoint.py ./我的项目/project.json --pass clips

# ⑦⑧ 出声音 + 合成
python skill/scripts/render.py ./我的项目/project.json              # 长片加 --segment-seconds 600

# ⑨ 质检与交付
python skill/scripts/qc.py ./我的项目/project.json --deliver
```

输出：`output/<片名>.mp4` + `output/字幕.srt` + `output/review-分镜.md`。

只做自测、不给人看时，`render.py --force` 可以跳过闸门；**对客户的片子不要加 `--force`**。

素材放：`photos/`（真实照片）、`images/`（生成静帧）、`clips/`（生成的动态镜头）、`audio/`（旁白与对白）、`bgm/`（音乐）。

### 4. 在 AI Agent 里用（可选）

把 `skill/` 整个目录复制到宿主的技能目录，说一句"给某人做一个一生回顾视频"就会触发：

- 豆包 / WorkBuddy：`%LOCALAPPDATA%\DoubaoWork\User Data\Default\.doubaowork\agent_mode\workspace\.user_skills\`
- macOS：`~/DoubaoWork/skills/`
- 其它支持 Skill 的宿主：放进其 skills 目录即可，格式遵循 `SKILL.md + references/ + scripts/`

详见 [docs/07-跨平台安装.md](docs/07-跨平台安装.md)。

---

## 工作流

一条片子九步。前三步不花钱，从第四步开始每一步都比上一步贵，所以四道闸门都卡在"变贵"之前。

```
收料 → 照片体检 → 创作简报（闸） → 故事线与分镜（闸） → 出静帧（闸） → 出动态片段（闸） → 出声音 → 合成 → 质检交付
```

（闸）= 必须停下来让客户确认，确认过才往下走。

| # | 步骤 | 你做什么 | 产出 | 过这一步的条件 |
|---|---|---|---|---|
| 1 | 收料 | 访谈、翻相册、录一段口述 | `archive.md` 人物档案卡 | 能说出 3 个具体场景（在哪、在干什么、说了什么），不是"勤劳一生" |
| 2 | 照片体检 | 跑 `photo_prep.py` | `photos/照片体检.md` + 联系表 | 知道哪几张要重拍、哪几张不能放大 |
| 3 | 创作简报（闸） | 和客户谈定十一件事，跑 `brief.py --lock` | `brief.md` + `project.json` 的 style | 场合、时长、基调、结构、视角、称谓、结尾、音乐、禁忌、交付方式、授权全部落字 |
| 4 | 故事线与分镜（闸） | 写 6-9 张节点卡，再拆成分镜表 | `script.md`、`storyboard.md` | 客户逐条点头：时间点对不对、有没有编造、情绪有没有顶 |
| 5 | 出静帧（闸） | 老照片修好 + 需要补的画面生成 | `images/`、`photos/ready/` | 客户看拼图能认出"这就是我爸/我妈" |
| 6 | 出动态片段（闸） | 只给情绪高点，按 5-10 秒切段生成 | `clips/` | 逐条看过：人动得像人、首尾接得上、没崩手崩脸 |
| 7 | 出声音 | 旁白逐镜生成、对白逐句、BGM 定一首 | `audio/`、`bgm/` | 旁白与字幕逐字一致，授权登记填了 |
| 8 | 合成 | 跑 `render.py`（长片加 `--segment-seconds`） | `output/*.mp4`、`字幕.srt` | 时长与计划一致、无黑帧、无断音 |
| 9 | 质检交付 | 跑 `qc.py --deliver`，再自己完整看一遍 | 成片 + 分镜确认稿 | 机器全绿，人眼也过 |

四道闸门的命令都一样，只换标签：

```bash
python skill/scripts/checkpoint.py ./项目/project.json                 # 现在卡在哪
python skill/scripts/checkpoint.py ./项目/project.json --pass story    # 客户确认了，放行
python skill/scripts/checkpoint.py ./项目/project.json --reset images  # 退回重做
```

闸门标签：`brief`（简报）→ `story`（故事线与分镜）→ `images`（静帧全部出完）→ `clips`（动态片段逐条看过）。

到闸门必须问客户，并给出你的推荐（"我建议结尾用关门声，不用掌声"），不要自己判过——**改一版分镜只要十分钟，改一版成片要重跑一整轮。**

---

## 风格不是模板：配方 × 地域 × 性格

同一个人的一生，换一层修饰就是另一条片子。仓库里给了三层，**都可以改，也都可以不用**：

```yaml
preset: railway-1970s     # 干什么的、那个年代什么颜色（40 套，可 a+b 混搭，可 custom）
region: northeast         # 哪里人、屋子什么样、光什么色、说什么口音（8 个地域）
persona_kind: stoic       # 什么脾气、怎么动、机位多远（7 种性格）
persona: 手背有道疤，吃饭很快，从不剩饭   # 这个人独有的细节，只能人来写
```

- 40 套配方覆盖铁路、煤矿、纺织、教师、医护、军旅、供销社、渔民、长途司机、农村父亲、乡村教师、赤脚医生、放映员、理发匠、早点摊、修车、林区、牧民、养蚕、戏班、糖厂、盐场、粮库、广播员等行当
- 8 个地域：东北 / 华北 / 西北 / 中原 / 江南 / 岭南 / 西南 / 新疆边疆
- 7 种性格：寡言 / 热络 / 板正 / 急脾气 / 爱琢磨 / 爱开玩笑 / 温和

地域与性格只在提示词里加两句话，不改人脸、不改年代：

> 地点在中国东北：冬季长，室内有火墙或暖气片，窗玻璃结霜，户外是雪与灰蓝的天。
> 性格与动作：话少，坐着时手放在膝盖上，听人说话先看对方一眼再点头。不要笑得很开，不要演讲式手势。

加自己的不用改代码：编辑 `skill/data/style-presets.json` 加配方，编辑 `skill/data/modifiers.json` 加地域或性格。方法见 [references/style-recipes.md](skill/references/style-recipes.md)。

---

## 后端不是选的，是算的

生成模型每周都在换，把某一家写死就是把项目写死。但**也不推翻原来的做法**——本机、宿主内置、云后端、第三方画布，五条路线并存，用哪条都行：

| 路线 | 需要什么 | 3 分钟片成本 |
|---|---|---|
| ① 全本机（ffmpeg + 真实照片 + 本机 TTS） | Python + 字体 | 0 元 |
| ② 宿主内置图像 / 图生视频 | 宿主额度 | 按宿主计费 |
| ③ 云后端（租机 / ComfyUI / REST） | key 或租机 | 2–4 元/机时 |
| ④ 第三方画布（LibTV / 即梦 / 可灵） | 账号 | 会员或按秒 |
| ⑤ 混合，逐镜指定 | — | 30–80 元 |

登记了八类能力、20 多个后端，每次按"质档 × 预算 × 素材能不能出本机"现算一遍：

```bash
python scripts/backends.py --list                                   # 八类能力全表比价
python scripts/backends.py --plan <项目>/project.json                 # 逐镜分配 + 三档总价
python scripts/backends.py --check                                  # 本机 key / CLI / ffmpeg 就绪度
python scripts/export_libtv.py <项目>/project.json                   # 导出 LibTV 画布包（节点图）
```

| 720p 动态（元/秒） | 价 | 质档 | 用途 |
|---|---|---|---|
| Seedance 2.0 Mini | 0.50 | 草稿 | 试拍，只看运动方向 |
| 可灵 v3（无声） | 0.60 | 可交片 | **默认档**：最便宜的可交片档 |
| Seedance 2.0 Fast | 0.80 | 可交片 | 竖屏量产 |
| Seedance 2.0 | 0.99 | 影院级 | 只给 2–4 个情绪最高点 |
| 可灵 4.0 | 1.00 | 影院级 | 1080p 立体声、现场大屏 |

同一部 3 分钟片，混合路线（30 秒动态 + 真实照片）约 30–80 元；全片 AI 生成 720p 约 285 元、1080p 约 714 元。**省下的不是画质，是"每条都重来一遍"的返工钱。**

LibTV 这类平台不是替代品，是我们调的后端：`export_libtv.py` 把分镜导成节点图，在它的无限画布上用 25 宫格看节奏、角色三视图锁人、片段重拍只换一格，出片再放回来合成。**它只是选项之一**：一次过、20 张照片的活，直接用本机路线就够，画布反而多花一笔会员钱。详见 `docs/22-生成后端全景.md`。

---

## 效果参考

样片《小辉的一生》——虚构案例，75 秒，9 个镜头：

| 项 | 数值 |
|---|---|
| 时长 / 镜数 | 74.6 秒 / 9 镜 |
| 动态镜头 | 1 条（5 秒图生视频 + 循环铺到 10 秒） |
| 对白 | 3 句（师傅 / 少年 / 妻子），字幕逐句切换 |
| 静帧运镜 | 7 镜（推、拉、横移） |
| 字幕 | 自动断行、底部渐变遮罩、SRT 同步导出 |
| 质检 | 无缺失素材、无黑帧、无静音，峰值 -5.6 dB |

> 样片里的人物是 AI 生成的示意画面，不是原型本人。正式制作时把 `gen` 镜头换成 `photos/` 里的真实照片即可。

---

## 仓库结构

```
life-story-video/
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── CHANGELOG.md
├── .gitignore
├── skill/                             # 技能本体，可整体复制到宿主的 skills 目录
│   ├── SKILL.md                       # 触发描述 + 工作流 + 硬性要求
│   ├── requirements.txt
│   ├── references/
│   │   ├── input-schema.md            # 档案卡 / 节点表 / project.json 字段规范（含 style / gates）
│   │   ├── style-recipes.md           # 配方、地域与性格修饰层、结构选型、母题与音乐定法、出处
│   │   ├── story-craft.md             # 节点卡公式、句式库、时长换算
│   │   ├── storyboard-and-prompts.md  # 分镜表格式、图像/视频/配音提示词
│   │   ├── motion-and-dialogue.md     # 动态镜头公式、循环方式、对白、音色表
│   │   ├── music-and-mix.md           # BGM 选曲与混音参数
│   │   ├── photo-restore.md           # 老照片修复/上色：分档判断、提示词、验收、边界
│   │   ├── occasions.md               # 十六种场合：时长/画幅/结构/音乐/结尾/禁忌
│   │   ├── interview-kit.md           # 120 问提问卡、30 句追问、12 种情绪应对
│   │   ├── backend-playbook.md        # 后端选型手册：质档、三条花钱规矩、决策树、LibTV 接法
│   │   └── qc-checklist.md            # 交付前检查清单
│   ├── data/
│   │   ├── style-presets.json         # 40 套风格配方 + 10 组配色
│   │   ├── modifiers.json             # 8 个地域 + 7 种性格修饰层
│   │   ├── backends.json              # 八类能力 × 20+ 后端：质档、刊例价、接入方式、出处
│   │   ├── pricing.example.json       # 单价模板，复制成 pricing.json 后改真实价格
│   │   ├── cloud.example.json         # 云后端模板，复制成项目/cloud.json 改 provider
│   │   └── packages.json              # 四档套餐 + 增项 + B 端 + 底线价（报价唯一源）
│   └── scripts/
│       ├── init_project.py            # 建项目骨架（--demo 可零依赖自测）
│       ├── photo_prep.py              # 照片体检、联系表、安全区批处理
│       ├── brief.py                   # 创作简报：匹配配方、锁定 style/narrative
│       ├── prompt_build.py            # 批量生成提示词，锚点逐字一致
│       ├── estimate.py                # 成本估算与报价参考
│       ├── backends.py                # 后端比价与逐镜分配（三档总价、本机自检）
│       ├── export_libtv.py            # 导出 LibTV 画布包：节点图 + 镜头清单 + 参考图
│       ├── quote.py                   # 报价单生成（套餐/增项/折扣/定金）
│       ├── lipsync.py                 # 对口型：对白音轨 + 本机命令 / 云后端
│       ├── cloud.py                   # 云适配层：ssh / comfyui / http / replicate
│       ├── faceswap.py                # 锁脸：锚点照片换回生成图的脸
│       ├── checkpoint.py              # 四道确认闸门（brief/story/images/clips）
│       ├── make_clips.py              # 动态镜按秒切段、逐段验收、只重出坏段
│       ├── render.py                  # 渲染主程序（运镜/动态/对白/字幕/混音/分段）
│       ├── qc.py                      # 自动质检（--review 出分镜确认稿，--deliver 硬校验）
│       ├── export_jianying.py         # 导出剪映草稿，给客户继续改
│       └── doctor.py                  # 环境自检
├── docs/                              # 方法论，从 0 到 1 的完整教程
├── examples/
│   ├── 示例-小辉的一生/                 # archive / script / storyboard / project.json
│   └── preview/banner.png             # 项目封面（自制生成图）
├── tests/                             # 开发期回归，不进宿主安装目录
│   ├── test_preset_match.py           # 配方 / 地域 / 性格匹配，35 条脱敏素材
│   ├── test_backends.py               # 后端比价、分辨率降档、预算过滤、逐镜分配，30 条离线用例
│   ├── test_cloud_providers.py        # 四种云后端的请求构造，11 条离线用例
│   ├── preset_cases.json / modifier_cases.json
│   └── smoke_long.py                  # 100 秒 13 镜分段渲染冒烟，验 --segment-seconds 与 --assemble
```

---

## 方法论

| 文档 | 解决什么 |
|---|---|
| [00 使用说明](docs/00-使用说明.md) | 能跑在哪、怎么装、一分钟自测、装进宿主、还欠什么 |
| [01 故事线整理](docs/01-故事线整理.md) | 怎么从家人嘴里问出细节，怎么把一辈子压成 7 张卡 |
| [02 分镜方法论](docs/02-分镜方法论.md) | 一个镜头装多少信息，时长怎么定，来源怎么选 |
| [03 图生视频与运镜](docs/03-图生视频与运镜.md) | 静帧怎么动起来，什么镜头适合生成，崩了怎么修 |
| [04 提示词优化](docs/04-提示词优化.md) | 对齐官方公式（Seedream / Seedance / 可灵）、年代感、光线、负向约束 |
| [05 配音与混音](docs/05-配音与混音.md) | 旁白语速换算、音色表、对白四规矩、BGM 与混音参数 |
| [06 质检与交付](docs/06-质检与交付.md) | 机器能查什么，人必须看什么，常见翻车 |
| [07 跨平台安装](docs/07-跨平台安装.md) | Windows / macOS / Linux 的依赖与字体 |
| [08 成本与长片](docs/08-成本与长片.md) | 生成前先算钱、长片分段与段边界检查 |
| [09 人物一致性](docs/09-人物一致性.md) | 三级方案（锚点/参考图/标准像）、跨年龄只改四件事 |
| [10 导出剪映草稿](docs/10-导出剪映草稿.md) | 草稿结构、时间线映射、版本适配与 diff |
| [11 确认闸门与分段出片](docs/11-确认闸门与分段出片.md) | 四道闸门、按 5-10 秒切片段、坏段只重出、逐镜渲染再拼 |
| [12 素材驱动与风格分层](docs/12-素材驱动与风格分层.md) | 一部片一个味道：十一件事、地域与性格两层、style 如何驱动输出 |
| [13 退休纪念片专项](docs/13-退休纪念片专项.md) | 六种场合的时长/画幅/结尾、老照片五种情况、子女代做怎么问、现场放映、伦理红线 |
| [14 云服务接入](docs/14-云服务接入.md) | 租机/云 ComfyUI/REST/Replicate 四条路、价钱、锁脸三层、排错表、合规红线 |
| [15 市场与竞争格局](docs/15-市场与竞争格局.md) | 人口与银发经济数据、五层竞品与价格带、空档定位、单位经济、渠道与季节性 |
| [16 产品与定价](docs/16-产品与定价.md) | 四档套餐、13 项增项价目、报价话术、合同十條、B 端报价、价格底线 |
| [17 采访与素材采集](docs/17-采访与素材采集.md) | 回忆疗法的依据、三次采访结构、提问卡、追问四法、情绪应对、家庭协作、翻拍指南 |
| [18 交付与分发](docs/18-交付与分发.md) | 十种交付形态、编码参数、现场放映五件事、平台规范、无障碍、长期保存 |
| [19 合规与伦理](docs/19-合规与伦理.md) | 肖像/个人信息/深度合成/AI 标识四条法规、三条内容红线、逝者 SOP、两页授权书、拒绝清单 |
| [20 渠道与增长](docs/20-渠道与增长.md) | 三类客户、八条渠道、B 端五步、20 个内容选题、转化漏斗、转介绍 |
| [21 运营与排期](docs/21-运营与排期.md) | 10 天排期、同时 6 单的错位排法、角色、素材命名、外包边界、客服话术、危机处理 |
| [22 生成后端全景](docs/22-生成后端全景.md) | 八类能力 × 20+ 后端、真实刊例价与出处、三条花钱原则、决策树、LibTV 画布接法 |

---

## 提示词速查

> 下面几条的结构对齐了公开的图像与视频生成提示词指南：图像用**主体 + 行为 + 环境（+ 风格/色彩/光影/构图）**，图生视频用**主体 + 运动，背景 + 运动** 与**主体运动 + 镜头运动 + 环境运动**。完整对照与出处见 [docs/04](docs/04-提示词优化.md)。

**旁白**（逐镜生成，一镜一文件）

```
三十岁左右女性，声音温暖克制，像纪录片旁白，语速偏慢，句尾自然下沉，
不要播音腔，不要夸张情绪。自然地说：“{本镜旁白}”读完停顿0.3秒。
```

**图像**（同一人物全片只改年龄与场景；主体永远放最前）

```
{人物锚点：方圆脸、浓眉、单眼皮、短寸黑发、偏瘦、皮肤偏黑}，{年龄}岁，
{正在做什么}，{时间 + 地点 + 天气 + 关键道具}，
{光线：傍晚侧逆光 / 屋里的白炽灯}，{景别}，中国{年代}年代真实生活质感，
胶片颗粒，低饱和暖褐色调，纪实摄影，浅景深，不要文字，不要水印，不要夸张表情
```

**图生视频**（一次只给一个动作，镜头语言写在最前）

```
以首帧图为基础，保持人物外貌、服装、场景和光线完全不变。
{谁}{一个极小的动作}，{环境里一个微弱变化}，镜头{极缓推/极缓拉/固定}。
写实纪录片质感，动作幅度极小，不要夸张表演，不要变形。
```

`prompt_build.py` 会按上面的顺序自动成句，并带上地域句、性格动作句和负面约束。更多模板见 [docs/04-提示词优化.md](docs/04-提示词优化.md)。

---

## 配置一览（project.json 关键字段）

```json
{
  "canvas": { "width": 1080, "height": 1920, "fps": 25 },
  "subtitle": { "size": 48, "margin_bottom": 300, "max_chars": 15, "max_lines": 3 },
  "audio": { "bgm": "bgm/main.mp3", "bgm_volume": 0.18, "gap": 0.55, "line_gap": 0.45 },
  "style": { "preset": "railway-1970s", "region": { "id": "northeast" }, "palette_name": "warm_brown" },
  "scenes": [
    { "id": "s02", "type": "photo", "src": "photos/1985_老屋.jpg", "motion": "zoom_in",
      "narration": "audio/s02.wav", "subtitle": "十二岁那年，他妈妈走了。" },
    { "id": "s03", "type": "clip", "src": "clips/s03.mp4", "loop_mode": "none",
      "narration": "audio/s03_nar.wav",
      "dialogue": [
        { "src": "audio/s03_shifu.wav", "speaker": "师傅", "text": "没看清就问，别靠猜。" },
        { "src": "audio/s03_shaonian.wav", "speaker": "少年", "text": "知道了，师傅。" }
      ] }
  ]
}
```

字段全表见 [skill/references/input-schema.md](skill/references/input-schema.md)。

---

## 已知限制

诚实写在前面，避免你踩坑：

1. **人物一致性**：锚点逐字一致由 `prompt_build.py` 保证；生成带参考图、生成后换脸各补一层。换脸能锁五官，锁不住这个年龄该有的骨相——一张锚点只对得上一个年龄段（见 [docs/09](docs/09-人物一致性.md)）。
2. **对口型**：不自带模型，但接得上——租机、云 ComfyUI、REST 平台、Replicate 任选，`--dry-run` 先看请求再花钱。效果取决于接的模型与素材：侧脸超过 45°、脸在画面里太小都救不回来，嘴部画质有轻微损失。
3. **成本**：`estimate.py` 能算清结构，`backends.py --plan` 能按真实后端给三档价；但 `pricing.json` 的默认单价是占位示例、`backends.json` 是公开刊例价，**必须换成你账号的真实账单**，否则数字没有意义。
4. **长片**：`--segment-seconds` 已在 3 分 20 秒 / 26 镜的合成项目上跑通（分段 2 段，30 秒出片）；5 分钟以上、动态镜头多的真实项目还没跑满，建议 `--draft` 先验一遍（见 [docs/08](docs/08-成本与长片.md)）。
5. **BGM 授权**：`qc.py --deliver` 能拦"没登记"，拦不住"登记了但其实是盗用"——凭证要人核。仓库不含任何商用音乐。
6. **动态镜头按秒计费**：一条 5 秒镜头成本不低，所以只给情绪高点。
7. **肖像与隐私**：使用他人照片前必须取得授权；已故亲人只做照片 + 画外音，不做拟真复活。
8. **剪映草稿**：只保证结构自洽（id / 引用 / 时间轴 / 时长），没有在所有剪映版本上实测；版本差异用 `--from-draft` 兜底（见 [docs/10](docs/10-导出剪映草稿.md)）。
9. **LibTV 画布包**：`export_libtv.py` 只生成节点图与提示词，**不替你调接口**；`libtv` 的子命令以 `libtv --help` 实际输出为准，画布与 CLI 随版本变化。会员额度制，单镜成本要按月倒推（见 [docs/22](docs/22-生成后端全景.md)）。

---

## Roadmap

- [x] 四道确认闸门与分段出片
- [x] 长片分段渲染、成本估算与报价参考
- [x] 人物锚点结构化 + 提示词批量生成
- [x] BGM 授权登记与交付校验
- [x] 剪映草稿导出
- [x] 老照片体检、联系表与安全区批处理
- [x] 40 套风格配方 + 地域/性格修饰层
- [x] 3 分钟级整片实测（分段渲染 200 秒 / 26 镜）
- [ ] 5 分钟以上真实项目实测报告
- [x] 老照片修复/上色的分档判断与提示词（`skill/references/photo-restore.md`）
- [ ] 16:9 大屏版默认布局
- [x] 云服务接入（租机 / ComfyUI / REST / Replicate）与锁脸
- [x] 市场调研、四档套餐与报价工具、十六种场合手册、120 问采访卡、合规与授权模板
- [ ] 提示词案例库（按年代 / 地区 / 职业分类）
- [ ] 英文版文档

---

## 贡献

最需要的不是代码，是**案例和提示词**。见 [CONTRIBUTING.md](CONTRIBUTING.md)。

- 贡献一个真实案例（脱敏后的 `archive.md` + `script.md` + `storyboard.md`）
- 贡献一条跑通的提示词（附前后对比图）
- 加一套配方或一个地域、性格（写清依据）
- 修 bug / 补平台适配

提交提示词或公式改动时，请附官方文档链接，或至少三组对照实验，不然没法判断改得对不对。

---

## 参考

提示词与运镜的结构对齐了这些公开文档（完整引用见 [docs/03](docs/03-图生视频与运镜.md) 与 [docs/04](docs/04-提示词优化.md)）：

- 火山引擎 · Seedream 提示词指南
- 火山引擎 · Seedance 提示词指南
- 火山引擎 · 智能视频（图生视频公式）
- Kling AI · Camera Control Guide
- 可灵 API · 图生视频

叙事结构参考通用剧作方法（故事脊椎、三幕、今昔对照）与纪录片 Ken Burns 手法；动效与对白规则来自本项目的返工记录（见 [skill/references/style-recipes.md](skill/references/style-recipes.md) 第二节）。

---

## License

[MIT](LICENSE)。请勿用于伪造他人经历、冒充真实人物或制作误导性内容。

---

如果你用它做出了片子，欢迎在 Discussions 里说说它有没有让人安静下来 —— 那是这个项目唯一的目标。

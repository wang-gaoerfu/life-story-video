# 人物一生故事线视频 · life-story-video

> 把一个人的一辈子，做成一部能让人当场安静下来的短片。
> 你给照片、年份和几件小事，它给你故事线、分镜、画面、配音、字幕、成片。

![九宫格预览](examples/preview/preview-grid.png)

一套可被 AI Agent 直接调用的技能包（Skill），也是一套可独立运行的本地渲染管线。核心不是"生成视频"，而是**先把人的一辈子讲清楚，再让画面服从故事**。

---

## 为什么做这个

网上教你做"家人纪念视频"的教程，最后大多落成同一种东西：照片一张张切过去，配一段煽情 BGM，字幕写"父爱如山"。

真正打动人的片子不是这么拍的。它靠三件事：

1. **具体**——不是"他很辛苦"，而是"鞋湿透了，他站在门口不肯进来"。
2. **会说人话**——不是旁白替他总结一生，而是师傅说一句"没看清就问，别靠猜"。
3. **人在动**——人在说话、在点头、在抬眼，画面才是活的。

这个项目把这三件事拆成了可执行的流程、模板和脚本。

---

## 三条硬规矩

| # | 规矩 | 为什么 |
|---|---|---|
| 1 | 全片 2-5 个动态镜头，只给情绪高点 | 全是静帧，看三秒就是 PPT；全是动态，成本爆炸还容易假 |
| 2 | 关键场面必须有人说话，一部片 2-4 处对白 | 旁白交代事实，对白给情绪，这是纪录片和念稿的分界线 |
| 3 | 对白必须落在动态镜头上 | 人在说话画面纹丝不动，观众立刻出戏 |

这三条写进了技能主文件，Agent 每次执行都会检查。

---

## 效果

样片《小辉的一生》——参考真实案例改编，75 秒，9 个镜头：

| 项 | 数值 |
|---|---|
| 时长 / 镜数 | 74.6 秒 / 9 镜 |
| 动态镜头 | 1 条（5 秒图生视频 + boomerang 循环铺到 10 秒） |
| 对白 | 3 句（师傅 / 少年 / 妻子），字幕逐句切换 |
| 静帧运镜 | 7 镜（推、拉、横移） |
| 字幕 | 自动断行、底部渐变遮罩、SRT 同步导出 |
| 质检 | 无缺失素材、无黑帧、无静音，峰值 -5.6 dB |

> 样片里的人物是 AI 生成的示意画面，不是原型本人。正式制作时把 `gen` 镜头换成 `photos/` 里的真实照片即可。

---

## 快速开始

> 第一次来，建议先看 [docs/00-使用说明](docs/00-使用说明.md)：它讲清了**能跑在哪、不能跑在哪**，以及 1 分钟自测怎么做。

### 0. 一分钟自测（不需要任何素材）

```bash
python skill/scripts/init_project.py ./_demo --title "环境自测" --demo
python skill/scripts/render.py ./_demo/project.json --draft
python skill/scripts/qc.py     ./_demo/project.json
```

出一段 13 秒占位片，中文字幕正常就说明这台机器能干活。

### 1. 装环境

```bash
git clone <this-repo>
cd life-story-video
pip install -r skill/requirements.txt
python skill/scripts/doctor.py      # 自检：python / ffmpeg / 字体 / 滤镜
```

只需要 Python 3.8+、ffmpeg（`imageio-ffmpeg` 会自带一个，不用单独装）、Pillow、numpy、一个中文字体。

### 2. 建项目

```bash
python skill/scripts/init_project.py ./我的项目 --title "某某的一生"
```

会生成目录骨架、`project.json` 模板、`archive.md` / `script.md` / `storyboard.md` 三张空表。

### 3. 填素材、出片

```bash
# 照片放 photos/，生成图放 images/，动态镜头放 clips/，配音放 audio/，BGM 放 bgm/
python skill/scripts/render.py ./我的项目/project.json
python skill/scripts/qc.py     ./我的项目/project.json
```

输出：`output/<片名>.mp4` + `output/字幕.srt`。

### 4. 在 AI Agent 里用（可选）

把 `skill/` 整个目录复制到宿主的技能目录，说一句"给某人做一个一生回顾视频"就会触发：

- 豆包 / WorkBuddy：`C:\Users\<你>\DoubaoWork\skills\` 或工作区 `.user_skills\`
- macOS：`~/DoubaoWork/skills/`
- 其它支持 Skill 的宿主：放进其 skills 目录即可，格式遵循 `SKILL.md + references/ + scripts/`

详见 [docs/07-跨平台安装.md](docs/07-跨平台安装.md)。

---

## 工作流

```
收料 ──► 故事线 ──► 分镜 ──► 出画面 ──► 出声音 ──► 合成 ──► 质检 ──► 交付
归档卡    节点卡     分镜表    photo/gen/clip  旁白/对白    渲染     机器+人工
```

| 阶段 | 产物 | 谁来做 | 关键点 |
|---|---|---|---|
| 1 收料 | `archive.md` 人物档案卡 | 人 + Agent | 问出细节，别问形容词 |
| 2 故事线 | `script.md` 6-9 张节点卡 | 人确认 | **必须确认再往下走** |
| 3 分镜 | `storyboard.md` + `project.json` | 人确认 | **必须确认再往下走** |
| 4 画面 | `photos/ images/ clips/` | Agent | 动态只给高点 |
| 5 声音 | `audio/ bgm/` | Agent | 一镜一文件 |
| 6 合成 | `output/*.mp4` | 脚本 | 全自动 |
| 7 质检 | 检查报告 | 脚本 + 人 | 人必须完整看一遍 |

第 2、3 步返工最贵，所以卡了确认环节。

---

## 仓库结构

```
life-story-video/
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── CHANGELOG.md
├── .gitignore
├── skill/                        # 技能本体，可整体复制到宿主的 skills 目录
│   ├── SKILL.md                  # 触发描述 + 工作流 + 硬性要求
│   ├── requirements.txt
│   ├── references/
│   │   ├── input-schema.md       # 档案卡 / 节点表 / project.json 字段规范
│   │   ├── story-craft.md        # 节点卡公式、句式库、时长换算
│   │   ├── storyboard-and-prompts.md  # 分镜表格式、图像/视频/配音提示词
│   │   ├── motion-and-dialogue.md     # 动态镜头公式、boomerang、对白、音色表
│   │   ├── music-and-mix.md      # BGM 选曲与混音参数
│   │   └── qc-checklist.md       # 交付前检查清单
│   └── scripts/
│       ├── init_project.py       # 建项目骨架
│       ├── render.py             # 渲染主程序（运镜/动态/对白/字幕/混音）
│       ├── qc.py                 # 自动质检
│       └── doctor.py             # 环境自检
├── docs/                         # 方法论，从 0 到 1 的完整教程
│   ├── 01-故事线整理.md
│   ├── 02-分镜方法论.md
│   ├── 03-图生视频与运镜.md
│   ├── 04-提示词优化.md
│   ├── 05-配音与混音.md
│   ├── 06-质检与交付.md
│   └── 07-跨平台安装.md
└── examples/
    ├── 示例-小辉的一生/
    │   ├── archive.md
    │   ├── script.md
    │   ├── storyboard.md
    │   └── project.json
    └── preview/
        └── preview-grid.png
```

---

## 方法论

| 文档 | 解决什么 |
|---|---|
| [00 使用说明](docs/00-使用说明.md) | 能跑在哪、怎么装、一分钟自测、装进宿主、还欠什么 |
| [01 故事线整理](docs/01-故事线整理.md) | 怎么从家人嘴里问出细节，怎么把一辈子压成 7 张卡 |
| [02 分镜方法论](docs/02-分镜方法论.md) | 一个镜头装多少信息，时长怎么定，来源怎么选 |
| [03 图生视频与运镜](docs/03-图生视频与运镜.md) | 静帧怎么动起来，什么镜头适合生成，崩了怎么修 |
| [04 提示词优化](docs/04-提示词优化.md) | 对齐官方公式（Seedream / Seedance / 可灵）、年代感、光线、负向约束、8 个场景模板 |
| [05 配音与混音](docs/05-配音与混音.md) | 旁白语速换算、音色表、对白四规矩、BGM 与混音参数 |
| [06 质检与交付](docs/06-质检与交付.md) | 机器能查什么，人必须看什么，常见翻车 |
| [07 跨平台安装](docs/07-跨平台安装.md) | Windows / macOS / Linux 的依赖与字体 |

---

## 提示词速查

> 下面三条的结构不是拍脑袋定的：图像对齐火山引擎 Seedream 官方指南的 **主体 + 行为 + 环境（+ 风格/色彩/光影/构图）**，图生视频对齐 Seedance 的 **主体 + 运动，背景 + 运动** 与可灵的 **主体运动 + 镜头运动 + 环境运动**。完整对照与出处见 [docs/04](docs/04-提示词优化.md)。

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

更多模板见 [docs/04-提示词优化.md](docs/04-提示词优化.md)。

---

## 配置一览（project.json 关键字段）

```json
{
  "canvas": { "width": 1080, "height": 1920, "fps": 25 },
  "subtitle": { "size": 48, "margin_bottom": 300, "max_chars": 15, "max_lines": 3 },
  "audio": { "bgm": "bgm/main.mp3", "bgm_volume": 0.18, "gap": 0.55, "line_gap": 0.45 },
  "scenes": [
    { "id": "s02", "type": "photo", "src": "photos/1985_老屋.jpg", "motion": "zoom_in",
      "narration": "audio/s02.wav", "subtitle": "十二岁那年，他妈妈走了。" },
    { "id": "s03", "type": "clip", "src": "clips/s03.mp4", "loop_mode": "boomerang",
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

1. **人物一致性只到"同一套外貌描述"**。跨年龄换脸型仍会漂；真正稳定需要参考图/局部重绘，见 04 文档。
2. **对白不是逐字对口型**。现在是人真的在动 + 有人在说话，但不是唇形同步。要唇同步得上数字人方案。
3. **动态镜头按秒计费**。一条 5 秒镜头成本不低，所以只给情绪高点。
4. **长片要分段**。3 分钟以上建议按段渲染再拼接，一次 40 镜会超时。
5. **BGM 版权**。仓库不含商用曲库，正式交付必须换成已授权音乐。
6. **肖像与隐私**。使用他人照片前必须取得授权；已故亲人只做照片 + 画外音，不做拟真复活。

---

## Roadmap

- [ ] 分段渲染：支持 3-5 分钟长片
- [ ] 老照片修复与上色预处理脚本
- [ ] 16:9 大屏版布局
- [ ] 口型同步实验分支
- [ ] 提示词案例库（按年代 / 地区 / 职业分类）
- [ ] 英文版文档

---

## 贡献

最需要的不是代码，是**案例和提示词**。见 [CONTRIBUTING.md](CONTRIBUTING.md)。

- 贡献一个真实案例（脱敏后的 `archive.md` + `script.md` + `storyboard.md`）
- 贡献一条跑通的提示词（附前后对比图）
- 修 bug / 补平台适配

---

## 参考与致谢

提示词部分的结构不是自创的，直接对齐了这些官方文档（完整引用见 [docs/03](docs/03-图生视频与运镜.md#十参考来源) 与 [docs/04](docs/04-提示词优化.md#九参考来源)）：

- 火山引擎 · [Seedream 4.0–5.0 提示词指南](https://console.volcengine.com/ark/region:cn-beijing/docs/seedream-4-0-5-0-prompt-guide)
- 火山引擎 · [Seedance-1.0-pro & pro-fast 提示词指南](https://www.volcengine.com/docs/82379/1631633)
- 火山引擎 · [智能视频（图生视频公式）](https://www.volcengine.com/docs/86081/1805694)
- Kling AI · [Camera Control Guide](https://kling.ai/blog/kling-ai-camera-control-video-guide)
- 可灵 API · [图生视频](https://app.klingai.com/cn/dev/document-api/apiReference/model/imageToVideo)

叙事结构（五个功能位、两条暗线）来自对一条真实抖音视频的逐句拆解；动效与对白规则来自本项目的实测返工记录。

---

## License

[MIT](LICENSE)。请勿用于伪造他人经历、冒充真实人物或制作误导性内容。

---

如果你用它做出了片子，欢迎在 Discussions 里说说它有没有让人安静下来 —— 那是这个项目唯一的目标。

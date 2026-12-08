# 更新日志

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## v1.4.0 — 2026-12-08

### 配方库扩容：9 套 → 26 套（10 组配色）

新增 17 套，覆盖此前没有的人生：农村父亲外出打工（`migrant-father`）、长途货车（`longhaul-driver`）、渔民（`coast-fisher`）、煤矿（`coal-miner`）、乡村邮递员（`village-postman`）、赤脚医生（`barefoot-doctor`）、裁缝（`tailor-shop`）、照相馆（`photo-studio`）、供销社粮站（`grain-station`）、纺织女工（`textile-worker`）、食堂厨师（`canteen-cook`）、果农茶农（`orchard-tea`）、村干部会计（`village-cadre`）、公交出租司机（`city-driver`）、机修修车（`mechanic-garage`）、退伍回乡（`army-then-farm`）、代课教师（`substitute-teacher`）。

新增 3 组配色：`dust_yellow`、`night_blue`、`warm_ivory`。

### 配方可以是起手式，不再是单选题

- `preset: a+b` 混搭：前者给情绪与色彩、后者给镜头与音乐，母题合并；**最多两级**，超过直接报错
- 逐项覆盖：`palette` / `film_look` / `lens` / `mood` / `music` / `motion_amp` / `motion_prefer` / `motif` / `avoid`，写了就压过配方默认值
- `preset: custom`：完全不用配方，但**必须自己写 `film_look`**，否则 `--lock` 拒绝
- `brief.py --list`：列出全部配方与关键词，方便挑
- `brief.py --init`：推荐 3 套之外，多给一句混搭建议

### 文档

- `references/style-recipes.md` 重写：四条原则（含"配方是起手式不是模具"）、26 套按五大类分组、混搭/覆盖/自定义三节、母题与音乐定法、反例、加配方模板
- `docs/12` 补 2.1-2.4：混搭规则、可覆盖键、custom、`--list`
- `SKILL.md` 第 2 步写明三种写法；README / 使用说明同步

---

## v1.3.0 — 2026-12-08

### 新增：创作简报与风格分层（`scripts/brief.py` + `skill/data/style-presets.json`）

- `brief.py --init`：读 `project.json` + `archive.md`，用九套配方的 tags 做关键词匹配，生成 `brief.md`（素材盘点、七件必谈的事、3 个候选配方与理由、yaml 结论块）
- `brief.py --lock`：七项（基调/结构/视角/色彩/音乐/节奏/母题）缺一即拒绝，写入 `style` / `narrative` / `audio.bgm_style`
- `brief.py --check`：简报、锁定状态、闸门三项一起校验
- 新增**第一道闸门 `brief`**（在 story 之前）：未锁定则 `prompt_build.py` 直接返回 2，避免批量出"默认暖褐"图
- 九套配方：铁路/教师/军旅/农家母亲/九十年代个体户/医护/手艺人/进城务工/科研技术，各带情绪、配色、镜头、音乐、母题、旁白节奏

### 新增：style 真正驱动产出

- `prompt_build.py` 的风格句改由 `style.film_look + lens + mood` 拼成，`scenes[].style` 可单镜覆盖
- `render.py` 读 `style.palette`：卡片底色、标题色、副标题色、字幕色、遮罩强度；读 `style.motion.amp` 作默认运镜幅度
- `audio.bgm_cues`：按镜换 BGM，循环铺满各自时间跨度后拼成全长音轨，复用原有 `atrim` 混音与分段渲染逻辑

### 文档

- `references/style-recipes.md`：方法论出处（Kenn Adams 故事脊椎 / Pixar in a Box、Ken Burns 手法与其"运动要有目的、不要每张都动"的业界共识、三幕结构、个人散文式纪录片）、结构选型表、母题与音乐定法、反例、如何加配方
- `docs/12-素材驱动与风格分层.md`：为什么先谈风格、brief 三步用法、style 四处落地、差异化自检表、与闸门关系、常见问题
- `SKILL.md` 工作流 11 步 → 12 步（第 2 步插入创作简报），闸门表、脚本表、参考文件、硬性要求同步
- `input-schema.md` 补 style / narrative / brief / bgm_cues / gates(brief)

---

## v1.2.0 — 2026-12-08

### 新增：三道确认闸门（`scripts/checkpoint.py`）

- `story` / `images` / `clips` 三道闸门，状态写入 `project.json` 的 `gates` 字段，随项目走
- `--pass` 放行、`--reset` 回退、`--require` 断言（未过退出码 1）
- `render.py --only` 需 `images` 已过；`render.py` / `--assemble` 需 `clips` 已过；`make_clips.py --plan` 需 `images` 已过
- `--force` 显式跳过，仅用于看粗效果

### 新增：分段出片（`scripts/make_clips.py`）

- 按 N 秒把动态镜切成若干段，生成 `clips/tasks.json`（todo / done / rejected）
- `--prompt` 输出带"第 k/N 段、承接上段姿态与机位、不重新起势"约束的提示词
- `--done` 登记并校验时长，`--reject` 只把这一段打回重做
- `--merge` 把同镜多段拼成 `clips/<id>.mp4` 并写回 `scenes[].src`
- `--check` 一次列清缺段、文件丢失、时长偏差

### 新增：逐镜渲染与只拼不渲

- `render.py --only s03,s05`：只渲指定镜到 `renders/<id>.mp4`，改哪镜重渲哪镜
- `render.py --assemble`：不重渲，按镜序拼接 + BGM + SRT；校验缺段、**分辨率是否一致**（混用 `--draft` 会拼不上）、每段实际时长偏差
- 排期逻辑抽成 `build_plan()`，`render` 与 `assemble` 共用同一套时间轴，保证字幕对齐

### 文档

- 新增 `docs/11-确认闸门与分段出片.md`：为什么停三次、每道闸门人该看什么、切段时长经验值、完整十步流程、七个常见坑
- `SKILL.md` 工作流重写为五阶段三闸门（10 步 → 11 步），脚本表补 `checkpoint.py` / `make_clips.py`，硬性要求加"闸门全过才出交付版""动态镜必须切段"
- README 补齐表扩到八块，自测命令加 `--force`

### 修复

- `media_duration()` 探测 mp4 时把 ffmpeg 的必然非 0 返回当成失败（会导致 `--assemble` 直接崩）

---

## v1.1.1 — 2026-12-08

### 新增：剪映草稿导出（`scripts/export_jianying.py`）

- 把 `project.json` 转成剪映专业版草稿：`draft_content.json` + `draft_meta_info.json` + `README.txt`
- 三条轨：画面（photo/video 连续排列）、旁白与BGM（逐句排期，BGM 循环铺满）、字幕（与配音对齐）
- 标题卡/结尾卡自动用 Pillow 生成暗色卡图补位，保证视频轨无空档、时长自洽
- 时间单位统一微秒；片段、物料、附属物料（speed/placeholder/canvas/sound_channel）引用完整
- `--check`：id 唯一性、引用可解析、零时长段、视频轨空档、轨道总长与 duration 一致
- `--from-draft`：用一份能正常打开的草稿对齐 `config/platform/version/fps/canvas_config`，应对版本差异
- 文档 `docs/10-导出剪映草稿.md`：草稿结构、时间线映射、版本适配、字段 diff 方法、能力边界

### 说明

剪映草稿格式无官方文档且随版本变化，本功能**只保证结构自洽，不保证每个版本都能打开**。已在 13.5 秒样片上通过结构自检，未在剪映客户端实测。

---

## v1.1.0 — 2026-12-08

补齐 v1.0 "诚实清单"里的五项缺口。**代码与文档已完成，受账号额度限制未做整片实测**，实测报告见 Roadmap。

### 新增脚本

- `scripts/estimate.py`：按 `pricing.json` 估算静帧/动态/配音/对口型成本，输出"成本 × 2 / × 3"的报价参考；支持 `--retry` 重试系数、`--json`。
- `scripts/prompt_build.py`：从 `characters` / `eras` / `era_props` / `scenes` 批量生成提示词到 `prompts/`，保证人物锚点全片逐字一致。
- `scripts/lipsync.py`：把一镜内所有对白按顺序拼成 16kHz 音轨，按命令模板调用外部对口型工具，产出 `clips/<id>_lip.mp4` 并写回 `lipsync` 字段；无模型时 `--dry-run` 给手动路线。

### 渲染

- `render.py --segment-seconds N`：分段渲染（段内混音、BGM 用 `atrim` 偏移保持连续、段边界只留 0.001s 淡化），最后整体拼接；`-c copy` 失败自动回退重编码。
- `render.py` 优先使用 `scenes[].lipsync.src`（对口型成品），缺失时告警并回退原片。
- 单段渲染与旧版行为一致（默认 `--segment-seconds 0`）。

### 质检

- `qc.py --deliver`：交付级硬校验——BGM 授权缺失/占位、开了 `lipsync_enabled` 但缺对口型、全静帧（无 `allow_all_stills`）、总时长偏离 `target_seconds` 超 15%。
- 新增：`scenes[].character` 引用校验、对白配静帧告警、动态镜头与对口型统计。

### 配置

- `project.json` 新增 `style`、`target_seconds`、`lipsync_enabled`、`characters[]`、`era_props`、`audio.bgm_license`、`scenes[].lipsync`、`micro_action`、`env_motion`、`allow_all_stills`。
- `init_project.py` 模板同步升级；新建项目自动生成 `bgm/授权说明.md`。

### 文档

- 新增 `docs/08-成本与长片.md`（成本结构、省钱八条、分段原理与复查、报价模板）
- 新增 `docs/09-人物一致性.md`（L1/L2/L3 三级方案、跨年龄只改四件事、验证与回退）
- `docs/03` 增"对口型"一节；`docs/05` 增"授权登记"；`docs/06` 增"交付模式"与"长片检查"；`docs/00` 更新状态表
- `skill/references/`：`input-schema` 全量重写（含新字段）、`qc-checklist` 增交付级校验、`music-and-mix` 增授权表
- `skill/SKILL.md`：工作流从 8 步扩到 10 步（新增成本估算、对口型），补脚本表与交付硬要求

### 修复

- `input-schema` 示例里重复的 `s03` 镜号
- `render.py` 中对口型视频缺失时静默回退（现在会告警）

---

## v1.0.0 — 2026-12-08

首个公开版本。从一条真实的抖音视频（儿媳给铁路工人公公做的退休礼物，11 分半）逆向拆解出来，重做成一套可复用、可执行的流程。

### 技能本体（`skill/`）

- `SKILL.md`：三条硬规矩（不能全静帧 / 关键场面要有人说话 / 对白必须落在动态镜头）、三条制作路线（照片纪实 / AI 重演 / 混合）
- `references/`：输入字段表、故事结构、分镜与提示词、动效与对白、音乐与混音、交付检查
- `scripts/`：
  - `init_project.py`：生成项目骨架与 `project.json` 模板
  - `render.py`：一次渲染出片。支持 `photo`（运镜）/ `clip`（动态镜）、`boomerang` 循环、多角色对白逐句排期、底部渐变 scrim + 描边字幕、自动换行（避免行首标点）、BGM 淡入淡出与限峰
  - `qc.py`：时长、黑帧、静音、峰值、字幕行宽、素材完整性
  - `doctor.py`：Python / ffmpeg / 字体 / 滤镜自检

### 方法论文档（`docs/`）

- `01 故事线整理`：二十个高价值问题、事件表、五个功能位、节点卡公式、时长换算、句式库、七种常见错误
- `02 分镜方法论`：一镜一信息、四要素、来源判定树、时长规则、节奏曲线、运镜选择、9 镜示例
- `03 图生视频与运镜`：官方图生视频公式、boomerang 原理、崩坏对照表、抽帧检查、官方运镜词表
- `04 提示词优化`：对齐 Seedream / Seedance / 可灵官方公式；人物锚点十项、年代物件表、光线情绪表、负向清单、单变量迭代法、8 个场景模板、完整参考来源
- `05 配音与混音`：语速换算、视角选择、音色表、对白四规矩、BGM 提示词、混音参数、版权红线
- `06 质检与交付`：机器检查项与阈值、人必须看的 8 条、翻车对照表、交付清单
- `07 跨平台安装`：四样依赖、字体路径、宿主技能目录、纯脚本用法、跨平台差异

### 示例（`examples/`）

- `示例-小辉的一生`：74.6 秒 / 9 镜 / 1 个动态镜头，含 `archive.md`（梳理结论）、`script.md`、`storyboard.md`、`project.json`
- `preview/preview-grid.png`：九宫格预览

### 已知限制（写在代码里，不掩盖）

- 人物一致性只到"同一套外貌描述 + 参考图"级别，跨年龄仍会漂
- 对白不做唇形同步
- 动态镜头按秒计费，全片建议 2-5 个
- 3 分钟以上建议分段渲染再拼接

---

## 规划中

- `v1.1`：`project.json` 增加 `transition`（镜间转场）与 `speed`（局部变速）
- `v1.2`：渲染进度条与断点续渲（长片必须）
- `v1.3`：`prompts/` 目录，把常用提示词模板拆成可独立调用的文件
- 待定：唇形同步的可选接入（需要外部数字人服务，不进主流程）

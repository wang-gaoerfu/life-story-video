# 更新日志

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## 未发布

### 多路线并存：新增不等于替换

- `SKILL.md`：新增"五条工具路线，原有全部保留"一节——全本机 / 宿主内置 / 云后端 / 第三方画布 / 混合，逐条写清"需要什么、多少钱、什么时候走"。第 7 步（照片 / 生成 / 图生视频）原文不动。
- 7.5 节改为"可选叠加"：没有 key、没有预算就按第 7 步直接走；并写明画布真正值得用的三种情况与不值得用的四种情况（判断标准是"这条片要改几轮"，不是平台热度）。
- `scenes[].backend` 字段：一个项目可以混用多家，`make_clips.py --done ... --backend kling-v3` 自动写回 project.json；`backends.py --plan` 对已锁的镜按各自单价算、不再参与比价，**已做好的镜头不会被"更便宜的方案"悄悄改掉**；写错的后端不中断，按未锁处理。
- `references/input-schema.md`：补 `backend` 字段说明与用法。
- `docs/22`：开头改为"五条路线并存，谁也不替代谁"；新增"值不值得上画布：我的判断"一节。
- `tests/test_backends.py`：34 条（新增 4 条混用与锁定用例）。

### 后端可插拔：不押注任何一家模型

- 新增 `skill/data/backends.json`：八类能力（静帧 / 动态 / 照片微动 / 配音 / 音乐 / 对口型 / 修复 / 超分）× 20 多个后端，每条含质档 1–5、刊例价（按分辨率分档）、接入方式、强项、限制、价格出处。
- 新增 `skill/scripts/backends.py`：`--list` 全表比价、`--cap` 单类、`--route` 按质档与预算筛、`--plan` 读 project.json 出逐镜分配与三档总价、`--check` 查本机 key/CLI/ffmpeg。分辨率缺失自动降档，会员制后端单列为"按额度/自备"，不硬编单价。
- 新增 `skill/scripts/export_libtv.py`：把 project.json 导成 LibTV 画布包（`nodes.json` 节点图 + `镜头清单.md` + `prompts/` + `refs/`），对齐它的无限画布、25 宫格连贯分镜、角色三视图、片段重拍；有 `--check` 自检与 `--force` 覆盖保护，不替你调接口。
- 新增 `docs/22-生成后端全景.md` 与 `skill/references/backend-playbook.md`：质档定义、三条花钱原则（真实照片优先 / 先试拍再正式出 / 切段）、选型决策树、LibTV 四种接法、和通用平台的定位差异、诚实清单。
- `SKILL.md`：路线表补"按镜买画面"；新增 7.5 节选后端；`estimate.py` 与 `backends.py --plan` 的分工写清；硬性要求新增"报价成本必须来自 backends.json 或真实账单"。
- 新增 `tests/test_backends.py`：30 条离线用例（比价排序、质档过滤、分辨率降档、预算过滤、有声档、逐镜分配、额度制不硬算）。

### 市场调研与产品化（把"会做片子"变成"能卖片子"）

- 新增 `docs/15-市场与竞争格局.md`：3.1 亿 60+ 人口、1.47 亿离退休人员、7 万亿银发经济、老年大学 3000 万学员等数据；五层竞品（模板工具 / AI 回忆录 / 纪念视频工作室 / 专业纪录片 / 公共口述史）与价格带；3000–9000 元空档定位；单位经济与渠道。
- 新增 `docs/16-产品与定价.md`：四档套餐（2999/4999/8999/19800）、13 项增项价目、报价话术、合同十條、B 端报价、价格底线。
- 新增 `docs/17-采访与素材采集.md`：回忆疗法的研究依据、三次采访结构、提问卡、追问四法、情绪应对、家庭协作、翻拍与录音指南。
- 新增 `docs/18-交付与分发.md`：十种交付形态、编码参数、现场放映五件事、平台发布规范、无障碍、长期保存。
- 新增 `docs/19-合规与伦理.md`：肖像/个人信息/深度合成/AI 标识四条法规、三条内容红线、逝者 SOP、两页授权书、拒绝清单。
- 新增 `docs/20-渠道与增长.md`：三类客户、八条渠道、B 端五步、20 个内容选题、转化漏斗、转介绍。
- 新增 `docs/21-运营与排期.md`：10 天排期、同时 6 单的错位排法、角色、素材命名、外包边界、客服话术、危机处理。
- 新增 `skill/references/occasions.md`：十六种场合的时长/画幅/结构/音乐/结尾/禁忌与套餐对应。
- 新增 `skill/references/interview-kit.md`：120 问提问卡、30 句追问、12 种情绪应对、设备检查单、电话预采访。
- 新增 `skill/data/packages.json` 与 `skill/scripts/quote.py`：定价唯一源 + 报价单生成（套餐/增项/家族折扣/定金拆分/底线提醒）。

### 修掉的真问题

- `render.py`：`src` 为空时不再把项目根目录当素材；没有字幕条时剥离悬空的 `[bg]` 标签，修掉 `zoompan ... output 0 (bg) unconnected`。模板项目现在开箱即可出片。
- `init_project.py`：模板 `src` 改为空并附待办说明，补建 `renders/`，不再指向不存在的示例照片。
- `photo_prep.py --apply`：`--fit` 结果按文件名自动写回 `scenes[].src`，不用手改 JSON。
- `qc.py`：BGM 授权增加 `expires` 到期校验，过期直接拦住交付。
- `estimate.py`：无 `--pricing` 时自动读 `data/pricing.json`；新增 `--rental` / `--minutes-per-clip` / `--faceswap`，按租机机时算对口型与换脸成本，并提示销毁实例。
- `brief.py`：简报新增时长预算行，按场合建议时长折算镜数与每镜字数，偏离 60%–140% 时提示。
- `modifiers.json`：岭南去掉过泛的 `南方`/`打工`，东北补 `辽北`/`辽南`/`辽东`/`辽西`/`松嫩平原`，修正"去南方打工被判成岭南"。

### 本机没有的，改用云

- 新增 `scripts/cloud.py`：四种后端——`ssh`（仙宫云/AutoDL 等租机）、`comfyui`（云上工作流）、`http`（任意 REST/聚合平台）、`replicate`。一份 `cloud.json` 四套并存，改 `provider` 一行切换；`--dry-run` 打印请求与等价 curl。
- `lipsync.py` 支持 `--provider ssh|comfyui|http|replicate`，不再要求本机装模型。
- 新增 `scripts/faceswap.py`：用锚点照片把生成图的脸换回来，作为跨年龄一致性 L3。
- 新增 `data/cloud.example.json`：四套后端配置模板，含 `cost.hourly` / `minutes_per_clip`。

### 测试与文档

- 新增 `tests/test_preset_match.py`（配方/地域/性格 35 条回归）与 `tests/smoke_long.py`（100 秒 13 镜分段渲染冒烟，验 `--segment-seconds` 与 `--only`）。
- 新增 `tests/test_cloud_providers.py`：四后端 dry-run 的离线测试，11 条，不联网。
- 新增 `docs/14-云服务接入.md`：四条路对比、租机价钱、锁脸三层、排错表、合规红线。
- 新增 `skill/references/photo-restore.md`：老照片修复/上色的分档判断、提示词、四条验收、禁止修复的边界。
- 3 分 20 秒 / 26 镜合成项目实测分段渲染：切 2 段、30 秒出片、200.00 秒成片、QC 通过。

## v1.5.0 — 2026-12-08

这一版把技能包从"通用人生短片"明确收拢到**退休人群**，并把"不像模板"这件事做成结构。

### 定位：主要服务退休场景

- `SKILL.md` 开头新增"主要服务对象是退休的人"一节：六条素材现实（老照片翻拍、子女代做、仪式大屏、预算敏感、现场不能出错、行当极多）→ 对应的六条做法
- 新增 `docs/13-退休纪念片专项.md`：六种场合的时长/画幅/结尾/语气对照表、老照片五种情况的处理与"不要做"、子女代做时的问法对照表（别问"性格怎么样"，问"他生气时什么样"）、现场放映五个技术点、五个常见错误、报价话术、伦理红线、开工检查表
- 创作简报第一问改为**用途与场合**，由场合反推时长、画幅、结尾（`SCENES` 里带 `target/aspect/end/structure`）

### 配方：26 套 → 40 套

新增 14 套：乡村兽医、放映员、小卖部、理发匠、早点摊、修自行车、林场伐木、牧民、养蚕、剧团文工团、糖厂烟厂、盐场、粮库保管员、乡镇广播员。
铁路/煤矿/纺织/机修/糖厂补了行当词（钳工、机床、班组、工装、三班倒、卡尺、师徒…），`下岗`/`改制`/`买断` 的时代词权重从"个体户"改为"工厂类"，避免把老工人误判成下海经商。

### 新增：地域与性格修饰层（`skill/data/modifiers.json`）

配方管"干什么的、什么颜色"，这一层管"哪里人、什么脾气"，两层叠加：

- 8 个地域：东北 / 华北 / 西北 / 中原 / 江南 / 岭南 / 西南 / 新疆边疆（+ 不确定）。各带地名与生活场景 `tags`、环境描写、常见道具、光线、建议配色、口音
- 7 种性格：寡言 / 热络 / 板正 / 急脾气 / 爱琢磨 / 爱开玩笑 / 温和（+ 不确定）。各带**可见动作**、机位倾向、配音语气、`avoid`（不要什么）
- `brief.py`：必填项加 `region`，可选 `persona_kind`；按素材自动猜地域与性格并写进结论块；`--lock` 写入 `style.region` 与 `narrative.persona_hint`
- `prompt_build.py`：提示词新增地域句（"地点在中国东北：冬季长，室内有火墙或暖气片…"）、地域道具兜底、地域光线兜底、性格动作句与"不要什么"句
- 加一层不用改代码：编辑 `modifiers.json` 即可加省/地区、加性格类型

### 新增：`scripts/photo_prep.py`

- 体检：分辨率（<1080 宽告警）、比例差（>0.45 提示用安全区）、亮度（<55 偏暗 / >210 过曝）、命名缺年份
- `--sheet`：拼联系表给客户圈选，比发 20 张单图有效
- `--fit`：整图 + 模糊背景填充的 9:16 / 16:9 安全区版本，**不裁人脸**
- 输出 `photos/照片体检.md`（表格 + 下一步），零外部依赖（Pillow）

### 提示词重写为自然语言成句

`prompt_build.py` 不再拼关键词串，按固定顺序成句：人物锚点 → 动作 → 环境 → 地域 → 年代 → 光线 → 景别 → 影调 → 人物气质 → 性格动作 → 负面约束。景别用中文描述（`SHOT_CN`），视频句首句固定"以首帧图为基础，保持人物外貌、服装、场景和光线完全不变"，超长（视频 >500 / 图像 >900 字符）会提醒拆分。

### 质检加叙事一致性

`qc.py` 新增：年份是否递增、年龄与出生年是否自洽、母题在分镜里出现几个、连续 3 镜同运镜、单独改风格的镜头是否超过 30%、退休/追思片有没有结尾卡、四道闸门是否全过。
新增 `--review`：输出 `output/review-分镜.md`（场合/基调/结构/总时长/镜数/动态镜/对白数 + 逐镜表 + 待确认四项），这是给客户签字的稿子，不是 JSON。

### 其他修复

- `render.py` 支持 `loop_mode: none`：真实生成片段不倒放，短了用 `tpad` 定格补足
- `make_clips.py --merge` 自动写 `loop_mode: none`，并在拼出片段短于镜头时提示
- `export_jianying.py` 标题卡配色改为读 `style.palette`（不再硬编码）
- `brief.py` 接受项目目录或 `project.json` 路径；`--lock` 自动过 `brief` 闸门
- 修复 `brief.py` 命中 0 个关键词时仍打印"推荐配方"、并把某个配方的基调/音乐/母题抄进 `custom` 模板的问题——现在留空让你自己写

---

### 修复与收尾

- `render.py`：`src` 为空时不再把项目根目录当素材（会报图像读取错误），改为提示"画面缺失"；无字幕条时 `[bg]` 标签悬空导致 ffmpeg 滤镜绑定失败，已修
- `init_project.py`：模板不再写一个不存在的 `photos/示例.jpg`，改为空 `src` + `todo` 说明；顺带创建 `renders/`
- `photo_prep.py --apply`：安全区版本生成后可直接把 `photos/ready/` 路径写回 `scenes[].src`，不用手工改 JSON
- `estimate.py`：自动读取 `data/pricing.json`；新增 `data/pricing.example.json` 供复制
- `checkpoint.py`：说明与提示从"三道闸门"改为四道，简报说明补上新增项
- `qc.py`：BGM 授权增加到期日校验（过期直接不通过）
- `.gitignore`：补 `renders/`、`build/`、`_demo*/`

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

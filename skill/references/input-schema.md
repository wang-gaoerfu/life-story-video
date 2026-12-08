# 输入规范

## 一、人物档案卡（收集阶段用）

```markdown
# 人物档案卡

## 基本信息
- 称呼/姓名：
- 出生年 / 今年年龄：
- 出生地 / 长期生活地：
- 职业与单位（干了多少年）：
- 现在的状态（在职/退休/已故）：

## 家庭关系
| 关系 | 称呼 | 一句话印象 | 在世/已故 |
|---|---|---|---|
| 配偶 |  |  |  |
| 子女 |  |  |  |
| 父母 |  |  |  |
| 兄弟姐妹 |  |  |  |

## 时间节点表
| 年份/年龄 | 事件 | 当时的处境 | 一个具体细节 |
|---|---|---|---|
|  |  |  |  |

## 最想被看见的 3-5 个细节
1.
2.

## 照片清单
| 文件名 | 年份 | 画面里有谁 | 地点 | 备注 |
|---|---|---|---|---|

## 禁忌与敏感点
- 不愿提及：
- 不能出现的人：
- 必须出现的元素（口头禅、老物件、地名）：
```

## 二、project.json 字段规范

`render.py` 只认这个文件。放在项目根目录，所有 `src` 相对项目根目录。

```json
{
  "title": "小辉的一生",
  "output_name": "小辉的一生_60s",
  "canvas": { "width": 1080, "height": 1920, "fps": 25 },
  "font": { "path": "C:/Windows/Fonts/msyh.ttc" },
  "style": "胶片颗粒，低饱和暖褐色调，纪实摄影，浅景深",
  "target_seconds": 180,
  "lipsync_enabled": false,
  "subtitle": { "size": 50, "margin_bottom": 250, "max_chars": 15, "border": 3 },
  "characters": [
    {
      "id": "main",
      "name": "小辉",
      "anchor": "中国男性，方圆脸，浓眉，单眼皮，偏瘦，皮肤偏黑，表情克制",
      "eras": [
        { "from": 1960, "to": 1985, "anchor": "中国男性，12岁，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑" },
        { "from": 1986, "to": 2005, "anchor": "中国男性，25岁，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑，穿深蓝工装夹克" },
        { "from": 2006, "to": 2030, "anchor": "中国男性，50岁，方圆脸，浓眉，单眼皮，短发夹白，偏瘦，皮肤偏黑，穿深灰外套" }
      ]
    }
  ],
  "era_props": {
    "1970s": "土坯墙、搪瓷缸、二八自行车",
    "1980s": "水磨石地面、木质窗框、白炽灯、绿皮火车",
    "1990s": "马赛克墙裙、铁皮暖壶、公用电话"
  },
  "audio": {
    "bgm": "bgm/main.mp3",
    "bgm_volume": 0.18,
    "narration_volume": 1.0,
    "gap": 0.55,
    "line_gap": 0.45,
    "fade_in": 1.2,
    "fade_out": 2.2,
    "bgm_license": {
      "type": "generated",
      "source": "自生成（音乐模型，2026-12-08）",
      "license": "AI 生成，可商用",
      "expires": "永久"
    }
  },
  "scenes": [
    {
      "id": "s01",
      "type": "title",
      "card_title": "小辉的一生",
      "card_sub": "1982 — 2026 · 铁路四十四年",
      "duration": 4.0
    },
    {
      "id": "s02",
      "type": "photo",
      "year": 1976,
      "character": "main",
      "action": "站在门口，抬头看着黑着灯的窗户",
      "place": "铁路家属院门口",
      "light": "傍晚侧逆光，尘埃在光里浮动",
      "shot": "中远景",
      "src": "photos/1985_老屋.jpg",
      "motion": "zoom_in",
      "narration": "audio/s02.wav",
      "subtitle": "十二岁那年，他妈妈走了。\n放学回家，他还是会顺口喊一声妈。",
      "note": "12岁 丧母"
    },
    {
      "id": "s03",
      "type": "clip",
      "year": 1980,
      "character": "main",
      "src": "clips/s03.mp4",
      "loop_mode": "boomerang",
      "narration": "audio/s03_nar.wav",
      "subtitle": "十六岁，他跟着师傅上了站台。",
      "micro_action": "弯腰指着脚下道岔，嘴唇小幅开合",
      "env_motion": "蒸汽从两人之间缓慢飘过",
      "lipsync": { "engine": "wav2lip", "src": "clips/s03_lip.mp4" },
      "dialogue": [
        { "src": "audio/s03_shifu.wav", "speaker": "师傅", "text": "站近点，看仔细了。没看清就问，别靠猜。" },
        { "src": "audio/s03_shaonian.wav", "speaker": "少年", "text": "知道了，师傅。" }
      ]
    },
    {
      "id": "s09",
      "type": "endcard",
      "src": "photos/2026_退休.jpg",
      "card_title": "小辉，退休快乐",
      "card_sub": "四十四年，辛苦了。",
      "duration": 5.0
    }
  ]
}
```

字段说明：

- `type`
  - `title`：纯色背景标题卡，需要 `card_title`、`card_sub`
  - `photo`：真实照片，做 9:16 安全裁切 + 运镜
  - `image`：生成或处理过的画面，同 photo 处理
  - `clip`：动态素材（图生视频产物），`loop_mode` 控制铺满方式
  - `endcard`：结尾卡，`src` 可选（有则做暗化背景），需要 `card_title`
- `duration`：不填则等于"旁白 + 对白"总长 + `audio.gap`，最短 4 秒。
- `motion`：`zoom_in` / `zoom_out` / `pan_left` / `pan_right` / `tilt_up` / `tilt_down` / `still`。人像近景用 `zoom_in` 慢推，老照片用 `zoom_out`，横构图用 `pan_*`。
- `amp`：运镜幅度，默认 `0.12`（放大 12%）。静帧想更明显可到 `0.18`；别超过 `0.25`，会糊。
- `loop_mode`（仅 clip）：`boomerang`（正放+倒放循环，默认，无跳帧）/ `loop`（硬循环，仅限无人物空镜）。
- `narration`：单镜旁白 wav，与 `dialogue` 可同时存在，旁白先播。
- `dialogue`：对白数组，每项 `{src, speaker, text, gap?}`。`gap` 默认取 `audio.line_gap`（0.45 秒）。
- `subtitle`：旁白的字幕文本，用 `\n` 手动断行；超过 `max_chars` 脚本会自动再断。对白字幕由脚本按 `speaker：text` 生成，不要写进 `subtitle`。
- `transition`：默认 `fade`（0.3 秒），可设 `none`。
- `backend`（仅 clip，可选）：这一镜是哪家出的，写 `data/backends.json` 里的 `id`（如 `kling-v3`、`seedance-2`、`libtv`、`comfy-local`）。**一个项目可以混用多家**：`make_clips.py --done ... --backend kling-v3` 会自动写回。写了就不再参与 `backends.py --plan` 的比价，已做好的镜头不会被"更便宜的方案"改掉。

### 人物与提示词相关（`prompt_build.py` 用）

- `style`：全片统一的画质描述，拼在每条图像提示词末尾。
- `characters[]`：`{id, name, anchor, eras[]}`。`eras[]` 按 `{from, to, anchor}` 分年龄段，脚本按镜头 `year` 自动选。**锚点必须逐字一致**，这是人物一致性的第一层。
- `era_props`：按年代给环境物件，键是 `1970s` / `1980s` 这种；镜头没写 `props` 时自动补。
- 镜头侧：`year` / `character` / `action` / `place` / `props` / `light` / `shot` / `micro_action` / `env_motion`。

### 对口型与授权（交付校验用）

- `scenes[].lipsync`：`{engine, src}`。`src` 存在时 `render.py` 优先用它。
- `lipsync_enabled`：设为 `true` 后，`qc.py --deliver` 要求每个有对白的 clip 都有对口型文件。
- `audio.bgm_license`：`{type, source, license, expires}`。`type` ∈ `generated` / `licensed` / `public-domain` / `cc0`；`placeholder` 视为未完成。
- `allow_all_stills`：显式允许全静帧（默认不允许，交付模式会拦）。

### 渲染与长片

- `target_seconds`：目标时长；`qc.py` 超过 ±15% 会提示。
- 分段渲染不在 json 里配，走命令行：`render.py project.json --segment-seconds 150`。
- 逐镜渲染：`render.py project.json --only s03,s05` → `renders/<id>.mp4`；拼片：`--assemble`（不重渲）。

### 风格层（由 `brief.py --lock` 写入）

```json
"style": {
  "preset": "farm-mother",
  "palette_name": "sunset_orange",
  "palette": {"bg": "0x180F08", "title": "0xFFE8CE", "sub": "0xF3C99A",
              "subtitle": "0xFFF7EC", "scrim": 0.5},
  "film_look": "自然光，土黄与靛蓝，轻微柔焦，颗粒感",
  "lens": "35mm，手边特写多（手、锅、针线）",
  "mood": "暖、粗粝、有烟火气",
  "motion": {"amp": 0.12, "prefer": ["zoom_in", "pan_left", "tilt_down"]},
  "motif": ["灶台", "针线筐", "晒谷场"],
  "avoid": "不要煽情配乐，不要慢动作哭戏"
},
"narrative": {"structure": "story_spine", "tone": "一句话基调", "pov": "谁在说", "pace": "单镜秒数"},
"brief": {"file": "brief.md", "locked_at": "2026-12-08 21:30"}
```

- `style` 是**对象**（旧版允许字符串，作为单条风格句兼容）；`prompt_build.py` 读 `film_look + lens + mood`
- `style.palette` 驱动卡片底色、标题色、字幕色、遮罩强度；`style.motion.amp` 是默认运镜幅度（0.04-0.16）
- `scenes[].style` 可覆盖全片风格句（单场戏要特殊处理时用）；`scenes[].amp` 可覆盖运镜幅度
- `audio.bgm_cues`：`[{"from": "s01", "file": "bgm/main.wav", "volume": 0.2}, …]`，按镜换曲；`render.py` 会循环铺满各段并拼成全长音轨
- `audio.bgm_style`：客户确认的音乐描述（乐器/速度/感觉），选曲依据，不参与渲染

### 确认闸门（gates）

`gates` 由 `checkpoint.py` 写，也可手写。缺省视为 `pending`：

```json
"gates": {
  "brief":  {"status": "passed", "at": "2026-12-08 21:30", "note": "客户选了农家母亲那套"},
  "story":  {"status": "passed", "at": "2026-12-08 21:40", "note": "客户确认的要点"},
  "images": {"status": "pending"},
  "clips":  {"status": "pending"}
}
```

- `status` 只有 `passed` / `pending`；`render.py` 与 `make_clips.py` 会自动卡。
- `--force` 跳过检查（自测、看粗效果），交付版必须三道全过。
- 分段任务不写在 `project.json` 里，另存 `clips/tasks.json`，由 `make_clips.py` 维护。

## 三、目录结构

```
<项目>/
├── project.json
├── archive.md          # 档案卡
├── script.md           # 节点卡脚本
├── storyboard.md       # 分镜表
├── photos/             # 真实照片
├── images/             # 生成画面
├── clips/              # 动态镜头（图生视频产物）+ tasks.json 分段任务
├── renders/            # 逐镜渲染产物（--only）
├── prompts/            # prompt_build.py 生成的提示词
├── audio/              # 逐镜旁白与对白
├── bgm/                # 背景音乐
├── build/              # 中间文件，可删
├── jianying_draft/     # 剪映草稿（export_jianying.py）
└── output/             # 成片与字幕
```

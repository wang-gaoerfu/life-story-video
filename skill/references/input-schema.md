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
  "subtitle": { "size": 50, "margin_bottom": 250, "max_chars": 15, "border": 3 },
  "audio": {
    "bgm": "bgm/main.mp3",
    "bgm_volume": 0.18,
    "narration_volume": 1.0,
    "gap": 0.55,
    "line_gap": 0.45,
    "fade_in": 1.2,
    "fade_out": 2.2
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
      "src": "photos/1985_老屋.jpg",
      "motion": "zoom_in",
      "narration": "audio/s02.wav",
      "subtitle": "十二岁那年，他妈妈走了。\n放学回家，他还是会顺口喊一声妈。",
      "note": "12岁 丧母"
    },
    {
      "id": "s03",
      "type": "image",
      "src": "images/s03.png",
      "duration": 8.5,
      "motion": "pan_right",
      "narration": "audio/s03.wav",
      "subtitle": "十六岁，他跟着师傅上了站台。"
    },
    {
      "id": "s03",
      "type": "clip",
      "src": "clips/s03.mp4",
      "loop_mode": "boomerang",
      "narration": "audio/s03_nar.wav",
      "subtitle": "十六岁，他跟着师傅上了站台。",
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

## 三、目录结构

```
<项目>/
├── project.json
├── archive.md          # 档案卡
├── script.md           # 节点卡脚本
├── storyboard.md       # 分镜表
├── photos/             # 真实照片
├── images/             # 生成画面
├── clips/              # 动态镜头（图生视频产物）
├── audio/              # 逐镜旁白与对白
├── bgm/                # 背景音乐
├── build/              # 中间文件，可删
└── output/             # 成片与字幕
```

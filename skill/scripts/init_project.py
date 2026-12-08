#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""初始化一个人物一生故事线项目，生成目录骨架和 project.json 模板。

用法：
    python init_project.py <项目目录> --title "小辉的一生" [--ratio 9:16|16:9] [--seconds 60]
    python init_project.py <项目目录> --title "环境自测" --demo

    --demo  额外生成占位画面与静音音轨，可不依赖任何素材直接跑通 render.py，
            用来验证本机环境（字体、ffmpeg、字幕）是否正常。
"""
import argparse
import json
import wave
from pathlib import Path

TEMPLATE = {
    "title": "",
    "output_name": "",
    "canvas": {"width": 1080, "height": 1920, "fps": 25},
    "font": {"path": "C:/Windows/Fonts/msyh.ttc"},
    "style": "胶片颗粒，低饱和暖褐色调，纪实摄影，浅景深",
    "target_seconds": 180,
    "lipsync_enabled": False,
    "subtitle": {"size": 50, "margin_bottom": 250, "max_chars": 15, "border": 3},
    "characters": [
        {
            "id": "main",
            "name": "主角",
            "anchor": "中国男性，方圆脸，浓眉，单眼皮，偏瘦，皮肤偏黑，表情克制",
            "eras": [
                {"from": 1960, "to": 1985, "anchor": "中国男性，12岁，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑"},
                {"from": 1986, "to": 2005, "anchor": "中国男性，25岁，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑，穿深蓝工装夹克"},
                {"from": 2006, "to": 2030, "anchor": "中国男性，50岁，方圆脸，浓眉，单眼皮，短发夹白，偏瘦，皮肤偏黑，穿深灰外套"},
            ],
        }
    ],
    "era_props": {
        "1970s": "土坯墙、搪瓷缸、二八自行车",
        "1980s": "水磨石地面、木质窗框、白炽灯、绿皮火车",
        "1990s": "马赛克墙裙、铁皮暖壶、公用电话",
        "2000s": "白瓷砖、CRT 电视、蓝白校服",
        "2010s": "断桥铝窗、复合地板、LED 灯",
        "2020s": "落地窗、木地板、干净空旷的客厅",
    },
    "audio": {
        "bgm": "bgm/main.mp3",
        "bgm_volume": 0.18,
        "narration_volume": 1.0,
        "gap": 0.55,
        "line_gap": 0.45,
        "fade_in": 1.2,
        "fade_out": 2.2,
        "narration_delay": 0.3,
        "bgm_license": {"type": "", "source": "", "license": "", "expires": ""},
    },
    "scenes": [
        {"id": "s01", "type": "title", "card_title": "", "card_sub": "", "duration": 4.0},
        {
            "id": "s02",
            "type": "photo",
            "year": 1978,
            "character": "main",
            "action": "站在门口，抬头看着窗户",
            "place": "北方小院门口",
            "light": "傍晚侧逆光，尘埃在光里浮动",
            "shot": "中远景",
            "src": "",
            "todo": "把一张照片放进 photos/，把文件名写进 src（比例不对先跑 photo_prep.py --fit，再用 photos/ready/ 里的版本）",
            "motion": "zoom_in",
            "narration": "audio/s02.wav",
            "subtitle": "第一句旁白",
            "note": "年龄 + 事件",
        },
        {"id": "s99", "type": "endcard", "card_title": "献给句", "card_sub": "", "duration": 5.0},
    ],
}

DEMO = {
    "title": "环境自测",
    "output_name": "环境自测",
    "canvas": {"width": 1080, "height": 1920, "fps": 25},
    "font": {"path": "C:/Windows/Fonts/msyh.ttc"},
    "style": "胶片颗粒，低饱和暖褐色调，纪实摄影，浅景深",
    "lipsync_enabled": False,
    "subtitle": {"size": 50, "margin_bottom": 250, "max_chars": 15, "border": 3},
    "characters": [
        {"id": "main", "name": "主角",
         "anchor": "中国男性，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑",
         "eras": [{"from": 1960, "to": 2030, "anchor": "中国男性，40岁，方圆脸，浓眉，单眼皮，短寸黑发，偏瘦，皮肤偏黑"}]}
    ],
    "era_props": {"1970s": "土坯墙、搪瓷缸", "1990s": "水磨石地面、白炽灯"},
    "audio": {
        "bgm": "bgm/main.wav",
        "bgm_volume": 0.0,
        "narration_volume": 1.0,
        "gap": 0.6,
        "fade_in": 1.0,
        "fade_out": 1.5,
        "narration_delay": 0.3,
        "bgm_license": {"type": "placeholder", "source": "init_project --demo", "license": "n/a", "expires": ""},
    },
    "scenes": [
        {
            "id": "s01",
            "type": "title",
            "card_title": "环境自测",
            "card_sub": "如果你看到这段中文字幕，说明字体正常",
            "duration": 3.0,
        },
        {
            "id": "s02",
            "type": "photo",
            "year": 1990,
            "character": "main",
            "action": "站在门口抬头看",
            "place": "北方小院门口",
            "light": "傍晚侧逆光",
            "shot": "中远景",
            "src": "images/demo_01.png",
            "motion": "zoom_in",
            "narration": "audio/demo_01.wav",
            "subtitle": "占位旁白，用来自测。",
            "note": "占位镜 1",
        },
        {
            "id": "s03",
            "type": "photo",
            "year": 2010,
            "character": "main",
            "action": "坐在桌前低头写字",
            "place": "老屋书桌前",
            "light": "台灯一盏，背景全暗",
            "shot": "中景",
            "src": "images/demo_02.png",
            "motion": "pan_left",
            "narration": "audio/demo_02.wav",
            "subtitle": "换成真实素材，就是你家人的故事。",
            "note": "占位镜 2",
        },
        {
            "id": "s04",
            "type": "endcard",
            "card_title": "自测通过",
            "card_sub": "现在可以去填 project.json 了",
            "duration": 3.5,
        },
    ],
}


def write_silence(path, seconds, rate=48000):
    """生成静音 wav，仅用于占位。"""
    frames = int(seconds * rate)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * frames)


def write_tone(path, seconds, freq=220.0, amp=0.06, rate=48000):
    """生成一段很轻的正弦音，用来验证音轨是否真的进了成片（峰值约 -26 dB）。"""
    import math
    import struct
    frames = int(seconds * rate)
    fade = int(0.15 * rate)
    buf = bytearray()
    for i in range(frames):
        v = math.sin(2 * math.pi * freq * i / rate) * amp
        if i < fade:
            v *= i / fade
        elif i > frames - fade:
            v *= max(0.0, (frames - i) / fade)
        buf += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(buf))


def write_placeholder(path, width, height, label):
    """生成一张渐变占位图，仅用于跑通渲染。"""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        print("  ! 未安装 Pillow，跳过占位图（render 会用纯色背景代替）")
        return False
    img = Image.new("RGB", (width, height))
    d = ImageDraw.Draw(img)
    top, bottom = (46, 38, 30), (18, 15, 12)
    for y in range(height):
        k = y / max(1, height - 1)
        d.line([(0, y), (width, y)],
               fill=tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)))
    d.rectangle([60, height // 2 - 260, width - 60, height // 2 + 260], outline=(200, 176, 140), width=4)
    # 不在图上写中文：PIL 自带位图字体不支持 CJK，写了会变方框或直接报错
    img.save(path)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--title", default="人物一生故事线")
    ap.add_argument("--ratio", default="9:16", choices=["9:16", "16:9"])
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--demo", action="store_true", help="生成占位素材，可直接跑通 render.py")
    args = ap.parse_args()

    root = Path(args.project).resolve()
    for d in ["photos", "images", "clips", "audio", "bgm", "build", "renders", "output"]:
        (root / d).mkdir(parents=True, exist_ok=True)

    pj = json.loads(json.dumps(DEMO if args.demo else TEMPLATE))
    pj["title"] = args.title
    pj["output_name"] = args.title
    if args.ratio == "16:9":
        pj["canvas"] = {"width": 1920, "height": 1080, "fps": 25}
        pj["subtitle"]["size"] = 42
        pj["subtitle"]["margin_bottom"] = 90
    if not args.demo:
        pj["scenes"][0]["card_title"] = args.title
        pj["scenes"][0]["card_sub"] = "19XX — 20XX"
    else:
        pj["scenes"][0]["card_title"] = args.title

    target = root / "project.json"
    if target.exists():
        print("project.json 已存在，未覆盖：%s" % target)
    else:
        target.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已生成：%s" % target)

    if args.demo:
        w, h = pj["canvas"]["width"], pj["canvas"]["height"]
        for i, label in [(1, "示例画面 1"), (2, "示例画面 2")]:
            p = root / "images" / ("demo_0%d.png" % i)
            if not p.exists() and write_placeholder(p, w, h, label):
                print("已生成占位图：%s" % p)
        for i, sec in [(1, 2.2), (2, 2.6)]:
            p = root / "audio" / ("demo_0%d.wav" % i)
            if not p.exists():
                write_tone(p, sec)
                print("已生成占位音轨（轻音，非真实配音）：%s" % p)
        bgm = root / "bgm" / "main.wav"
        if not bgm.exists():
            write_silence(bgm, 20)
            print("已生成静音占位 BGM：%s" % bgm)

    for name, content in [
        ("archive.md", "# 人物档案卡\n\n"),
        ("script.md", "# 节点卡脚本\n\n"),
        ("storyboard.md", "# 分镜表\n\n| 镜号 | 时长 | 景别 | 运镜 | 画面描述 | 来源 | 旁白 | 字幕 | 音乐 |\n|---|---|---|---|---|---|---|---|---|\n"),
        ("bgm/授权说明.md",
         "# BGM 授权说明\n\n"
         "交付前必须填完，`qc.py --deliver` 会校验。\n\n"
         "| 项 | 内容 |\n|---|---|\n"
         "| 文件名 | main.mp3 |\n"
         "| 来源 | 自生成 / 曲库名 / 平台名 |\n"
         "| 授权类型 | 自生成 / 已购买商用授权 / 公共领域 / CC0 |\n"
         "| 授权凭证 | 订单号 / 授权书链接 / 生成记录 |\n"
         "| 有效期 | 永久 / 2026-12-31 |\n"
         "| 可商用 | 是 / 否 |\n\n"
         "红线：平台热门曲、影视原声、流行歌，一律不能用在交付成片里，哪怕只用了 10 秒。\n"),
    ]:
        p = root / name
        if not p.exists():
            p.write_text(content, encoding="utf-8")

    print("项目目录：%s" % root)
    print("目标时长：约 %d 秒（旁白按 4.5 字/秒，约 %d 镜）" % (args.seconds, max(6, round(args.seconds / 8))))
    if args.demo:
        here = Path(__file__).resolve().parent
        print("下一步：")
        print("  python \"%s\" \"%s\" --segment-seconds 6" % (here / "render.py", target))
        print("  python \"%s\" \"%s\"" % (here / "qc.py", target))
    else:
        here = Path(__file__).resolve().parent
        print("下一步：")
        print("  1 填 project.json 的 characters（人物锚点）与 scenes（分镜）")
        print("  2 生成提示词：python \"%s\" \"%s\"" % (here / "prompt_build.py", target))
        print("  3 算成本：    python \"%s\" \"%s\"" % (here / "estimate.py", target))
        print("  4 出片：      python \"%s\" \"%s\"" % (here / "render.py", target))
        print("  5 质检：      python \"%s\" \"%s\" --deliver" % (here / "qc.py", target))


if __name__ == "__main__":
    main()

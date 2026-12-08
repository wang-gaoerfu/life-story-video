#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按 project.json 批量生成画面提示词：自然语言成句，不堆关键词。

用法：
    python prompt_build.py <project.json>                # 输出到 <项目>/prompts/
    python prompt_build.py <project.json> --stdout       # 直接打印
    python prompt_build.py <project.json> --out ./p       # 指定输出目录
    python prompt_build.py <project.json> --force         # 跳过闸门

为什么这样写：
    官方指南（Seedream / Seedance）都要求"主体 + 行为 + 环境"的完整句子，
    而不是"胶片, 35mm, 暖色, 中年男人"这种关键词堆。堆关键词模型会各取一部分，
    结果每张图都像不同的人。这里按句拼：人物锚点 → 动作 → 环境 → 年代 → 光线 → 景别 → 风格 → 气质。

一致性：
    人物锚点全片逐字相同（来自 characters[].anchor / eras[].anchor），
    风格句来自 brief.py 锁定的 style（film_look + lens + mood + persona）。
"""
import argparse
import json
import sys
from pathlib import Path

MOTION_CN = {
    "zoom_in": "极缓慢向前推近",
    "zoom_out": "极缓慢向后拉远",
    "pan_left": "极缓慢向左横移",
    "pan_right": "极缓慢向右横移",
    "tilt_up": "极缓慢向上摇",
    "tilt_down": "极缓慢向下摇",
    "still": "固定机位不动",
}

SHOT_CN = {
    "close": "近景，胸部以上，人物占画面主要位置",
    "close_up": "近景，胸部以上",
    "medium": "中景，腰部以上，能看清动作和手",
    "medium_close": "中近景，胸部以上偏中景",
    "wide": "全景，人物与所处环境一起入画",
    "full": "全身景，人物完整站在环境里",
    "extreme_close": "特写，面部或手部的细节",
    "detail": "特写，物件表面与手部细节",
    "over_shoulder": "过肩镜头，从人物背后看向他面对的方向",
}

DEFAULT_STYLE = "纪实摄影，自然光，浅景深，胶片颗粒，低饱和"
NEG = "画面里不要出现任何文字、水印、字幕，不要夸张表情，不要过度磨皮，不要出现手机、汽车等不属于那个年代的物件。"


def pick_anchor(ch, year):
    eras = ch.get("eras") or []
    if not eras:
        return ch.get("anchor") or ""
    for e in eras:
        lo = e.get("from", -9999)
        hi = e.get("to", 9999)
        if lo <= year <= hi:
            return e.get("anchor") or ch.get("anchor") or ""
    return eras[-1].get("anchor") or ch.get("anchor") or ""


def decade_text(year):
    if not year:
        return ""
    return "中国 %d 年代" % ((int(year) // 10) * 10)


def sentence(text):
    t = str(text).strip().strip("。；，,; ")
    if not t:
        return ""
    return t + "。"


def style_bits(pj, sc):
    """风格层：film_look / lens / mood，单镜 style 优先。"""
    if sc.get("style"):
        return str(sc["style"]), ""
    st = pj.get("style")
    if not isinstance(st, dict):
        return (st if isinstance(st, str) and st else DEFAULT_STYLE), ""
    look = st.get("film_look") or DEFAULT_STYLE
    lens = st.get("lens") or ""
    mood = st.get("mood") or ""
    return look, "；".join([x for x in [lens, mood] if x])


def persona_text(pj):
    ps = ((pj.get("narrative") or {}).get("persona")) or []
    return "、".join([p for p in ps if p])


def region_of(pj):
    st = pj.get("style")
    if not isinstance(st, dict):
        return {}
    r = st.get("region")
    return r if isinstance(r, dict) and r.get("id") not in (None, "", "other") else {}


def persona_hint(pj):
    h = ((pj.get("narrative") or {}).get("persona_hint")) or {}
    return h if isinstance(h, dict) and h.get("name") else {}


def build_image(sc, pj, chars):
    year = sc.get("year")
    ch = chars.get(sc.get("character") or "")
    anchor = pick_anchor(ch, year) if ch else (sc.get("anchor") or "")
    parts = []

    if anchor:
        parts.append(sentence(anchor))
    elif sc.get("desc"):
        parts.append(sentence(sc["desc"]))
    elif sc.get("note"):
        parts.append(sentence(sc["note"] + "的场景"))

    act = sc.get("action")
    if act:
        a = str(act).strip()
        parts.append(sentence(a if a.startswith(("他", "她", "人")) else "画面里，" + a))

    env = []
    reg = region_of(pj)
    if sc.get("place"):
        env.append("背景是%s" % sc["place"])
    props = sc.get("props")
    if not props:
        prop_map = pj.get("era_props") or {}
        dk = None
        if year:
            dk = "%ds" % ((int(year) // 10) * 10)
        if dk and prop_map.get(dk):
            props = prop_map[dk]
    if not props and reg.get("props"):
        props = "、".join([p for p in reg["props"] if p][:3])
    if props:
        env.append("画面里有%s" % props)
    if env:
        parts.append(sentence("，".join(env)))

    if reg.get("look"):
        parts.append(sentence("地点在中国%s：%s" % (reg.get("name") or "", reg["look"])))

    dt = decade_text(year)
    if dt:
        parts.append(sentence("这是%s" % dt))

    light = sc.get("light") or reg.get("light")
    if light:
        parts.append(sentence(light))

    shot = sc.get("shot")
    if shot:
        parts.append(sentence(SHOT_CN.get(shot, shot) if str(shot).isascii() else shot))

    look, extra = style_bits(pj, sc)
    parts.append(sentence("整体影调：%s%s" % (look, ("；" + extra) if extra else "")))

    per = persona_text(pj)
    if per:
        parts.append(sentence("人物气质：%s（体现在姿态和神情上，不要演）" % per))
    h = persona_hint(pj)
    if h.get("gesture"):
        parts.append(sentence("性格与动作：%s" % h["gesture"]))
    if h.get("avoid"):
        parts.append(sentence(h["avoid"]))

    parts.append(NEG)
    return "".join(parts)


def build_video(sc, pj, chars):
    """对齐 Seedance / 可灵的结构：（镜头语言+光影）+主体+主体运动+场景+（氛围）+（风格）。"""
    year = sc.get("year")
    ch = chars.get(sc.get("character") or "")
    anchor = pick_anchor(ch, year) if ch else (sc.get("anchor") or "")
    motion = MOTION_CN.get(sc.get("motion", "zoom_in"), "极缓慢向前推近")
    micro = sc.get("micro_action") or "呼吸起伏，眼睛轻微眨动"
    env_motion = sc.get("env_motion") or "光线与空气中的尘埃缓慢浮动"
    look, extra = style_bits(pj, sc)
    reg = region_of(pj)

    head = "以首帧图为基础，保持人物外貌、服装、场景和光线完全不变。"
    head += sentence("镜头%s%s" % (motion, ("，" + (sc.get("light") or reg.get("light") or ""))
                                  if (sc.get("light") or reg.get("light")) else ""))
    head += sentence("%s，%s" % (micro, env_motion))
    tail = "动作幅度极小，写实纪录片质感"
    if extra:
        tail += "，" + extra
    tail += "，不要夸张表演，不要变形，不要文字。"
    head += sentence(tail)

    if anchor and not sc.get("clip_from_frame", True):
        return sentence(anchor) + head
    return head


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default=None)
    ap.add_argument("--stdout", action="store_true")
    ap.add_argument("--force", action="store_true", help="跳过闸门检查")
    args = ap.parse_args()

    p = Path(args.project).resolve()
    pj = json.loads(p.read_text(encoding="utf-8-sig"))
    root = p.parent
    if not args.force:
        if not isinstance(pj.get("style"), dict):
            print("提示：创作简报还没锁定（style 为空），风格会退回默认值——所有人出来都一个味道。\n"
                  "先跑：python brief.py %s --init" % args.project)
            return 2
        if ((pj.get("gates") or {}).get("story") or {}).get("status") != "passed":
            print("提示：故事线与分镜还没确认（闸门 story 未通过），提示词可能白出。\n"
                  "确认后：python checkpoint.py %s --pass story" % args.project)
            print("确实要先出：加 --force")
            return 2

    scenes = pj.get("scenes", [])
    chars = {c.get("id"): c for c in (pj.get("characters") or [])}
    out_dir = Path(args.out).resolve() if args.out else (root / "prompts")
    if not args.stdout:
        out_dir.mkdir(parents=True, exist_ok=True)

    rows, long_video, long_image = [], [], []
    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        typ = sc.get("type", "photo")
        if typ in ("title", "endcard"):
            continue
        img = build_image(sc, pj, chars)
        vid = build_video(sc, pj, chars) if typ == "clip" else ""
        if sc.get("character") and sc["character"] not in chars:
            print("  ! %s 引用了不存在的角色 id：%s" % (sid, sc["character"]))
        if len(img) > 900:
            long_image.append((sid, len(img)))
        if vid and len(vid) > 500:
            long_video.append((sid, len(vid)))
        if not args.stdout:
            (out_dir / ("%s-image.txt" % sid)).write_text(img + "\n", encoding="utf-8")
            if vid:
                (out_dir / ("%s-video.txt" % sid)).write_text(vid + "\n", encoding="utf-8")
        rows.append((sid, sc.get("duration") or "-", typ, img, vid))

    if long_video:
        print("提醒：以下视频提示词超过 500 字符（Seedance 建议 512 内），建议删掉次要修饰：%s"
              % "、".join("%s(%d)" % x for x in long_video))
    if long_image:
        print("提醒：以下图像提示词超过 900 字符，模型可能只取前段，建议精简：%s"
              % "、".join("%s(%d)" % x for x in long_image))

    if args.stdout:
        for sid, d, typ, img, vid in rows:
            print("=== %s (%ss, %s) ===" % (sid, d, typ))
            print("[图像] " + img)
            if vid:
                print("[视频] " + vid)
            print("")
        return

    nar = pj.get("narrative") or {}
    st = pj.get("style") or {}
    md = ["# 提示词清单", "",
          "> 由 `scripts/prompt_build.py` 生成，自然语言成句。人物锚点全片逐字一致；"
          "改锚点请改 `project.json` 的 `characters`，不要手改这里。", "",
          "- 场合：%s" % ((pj.get("brief") or {}).get("scene_name") or "未指定"),
          "- 基调：%s" % (nar.get("tone") or "未指定"),
          "- 风格：%s" % (st.get("film_look") or "默认"),
          "- 镜头：%s" % (st.get("lens") or "未指定"),
          "- 人物气质：%s" % (persona_text(pj) or "未指定"),
          "",
          "| 镜号 | 时长 | 类型 | 图像提示词 | 视频提示词 |", "|---|---|---|---|---|"]
    for sid, d, typ, img, vid in rows:
        md.append("| %s | %s | %s | %s | %s |" % (sid, d, typ, img.replace("|", "/"), (vid or "—").replace("|", "/")))
    (out_dir / "index.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("已生成 %d 条图像提示词、%d 条视频提示词 → %s"
          % (len(rows), sum(1 for r in rows if r[4]), out_dir))
    print("用法：把 sXX-image.txt 的内容直接贴到 Seedream / 即梦；sXX-video.txt 贴到 Seedance / 可灵（首帧用对应的 sXX 图）。")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

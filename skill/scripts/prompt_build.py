#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按 project.json 批量生成画面提示词，保证全片人物描述完全一致。

用法：
    python prompt_build.py <project.json>                # 输出到 <项目>/prompts/
    python prompt_build.py <project.json> --stdout       # 直接打印
    python prompt_build.py <project.json> --out ./p       # 指定输出目录

为什么要这一步：
    人物一致性的第一层（L1）就是"所有镜头的锚点描述逐字相同"。
    靠人复制粘贴迟早会漏一个字，这一步把锚点、年代物件、光线、景别拼成固定句式，
    避免"同一人写成两种长相"。

提示词结构对齐官方指南：
    图像：主体 + 行为 + 环境（+ 风格/色彩/光影/构图）
    视频：镜头语言 + 主体 + 主体运动 + 环境 + 质感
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

DEFAULT_STYLE = "胶片颗粒，低饱和暖褐色调，纪实摄影，浅景深"
NEG = "不要文字，不要水印，不要字幕，不要夸张表情，不要过度磨皮，不要现代物品"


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


def decade_key(year):
    if not year:
        return None
    return "%ds" % ((int(year) // 10) * 10)


def style_text(pj, sc):
    """风格层：brief.py --lock 写进 style 的 film_look / lens / mood 拼成一句。"""
    if sc.get("style"):
        return str(sc["style"])
    st = pj.get("style")
    if isinstance(st, dict):
        return "，".join([p for p in [st.get("film_look"), st.get("lens"), st.get("mood")] if p]) or DEFAULT_STYLE
    if isinstance(st, str) and st:
        return st
    return DEFAULT_STYLE


def build_image(sc, pj, chars):
    year = sc.get("year")
    ch = chars.get(sc.get("character") or "")
    anchor = pick_anchor(ch, year) if ch else (sc.get("anchor") or "")
    parts = []
    if anchor:
        parts.append(anchor)
    if sc.get("desc"):
        parts.append(str(sc["desc"]))
    elif sc.get("note"):
        # 没有画面描述时，用分镜备注兜底（例："12岁 丧母"），比只剩风格句有用
        parts.append(str(sc["note"]))
    if sc.get("action"):
        parts.append(sc["action"])
    env = []
    if sc.get("place"):
        env.append(sc["place"])
    if sc.get("props"):
        env.append(sc["props"])
    prop_map = pj.get("era_props") or {}
    dk = decade_key(year)
    if dk and prop_map.get(dk) and not sc.get("props"):
        env.append("场景里有" + prop_map[dk])
    if year:
        env.append("中国%s年代" % str(year)[:3])
    if env:
        parts.append("，".join(env))
    if sc.get("light"):
        parts.append(sc["light"])
    if sc.get("shot"):
        parts.append(sc["shot"])
    parts.append(style_text(pj, sc))
    parts.append(NEG)
    return "，".join([p for p in parts if p])


def build_video(sc, pj, chars):
    year = sc.get("year")
    ch = chars.get(sc.get("character") or "")
    anchor = pick_anchor(ch, year) if ch else (sc.get("anchor") or "")
    motion = MOTION_CN.get(sc.get("motion", "zoom_in"), "极缓慢向前推近")
    if sc.get("motion") == "still":
        motion = "固定机位不动"
    micro = sc.get("micro_action") or "呼吸起伏，眼睛轻微眨动"
    env_motion = sc.get("env_motion") or "光线与空气中的尘埃缓慢浮动"
    head = "以首帧图为基础，保持人物外貌、服装、场景和光线完全不变。"
    body = "%s，%s，镜头%s。" % (micro, env_motion, motion)
    tail = "写实纪录片质感，动作幅度极小，不要夸张表演，不要变形，不要文字。"
    if anchor and not sc.get("clip_from_frame", True):
        return "%s%s%s" % (anchor + "，", body, tail)
    return head + body + tail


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

    rows = []
    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        typ = sc.get("type", "photo")
        if typ in ("title", "endcard"):
            continue
        img = build_image(sc, pj, chars)
        vid = build_video(sc, pj, chars) if typ == "clip" else ""
        if sc.get("character") and sc["character"] not in chars:
            print("  ! %s 引用了不存在的角色 id：%s" % (sid, sc["character"]))
        if not args.stdout:
            (out_dir / ("%s-image.txt" % sid)).write_text(img + "\n", encoding="utf-8")
            if vid:
                (out_dir / ("%s-video.txt" % sid)).write_text(vid + "\n", encoding="utf-8")
        if typ == "clip":
            rows.append((sid, sc.get("duration") or "-", img, vid))
        else:
            rows.append((sid, sc.get("duration") or "-", img, ""))

    if args.stdout:
        for sid, d, img, vid in rows:
            print("=== %s (%ss) ===" % (sid, d))
            print("[图像] " + img)
            if vid:
                print("[视频] " + vid)
            print("")
        return

    md = ["# 提示词清单", "",
          "> 由 `scripts/prompt_build.py` 生成。人物锚点全片逐字一致，改锚点请改 `project.json` 的 `characters`，不要手改这里。", "",
          "| 镜号 | 时长 | 图像提示词 | 视频提示词 |", "|---|---|---|---|"]
    for sid, d, img, vid in rows:
        md.append("| %s | %s | %s | %s |" % (sid, d, img.replace("|", "/"), (vid or "—").replace("|", "/")))
    (out_dir / "index.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("已生成 %d 条图像提示词、%d 条视频提示词 → %s"
          % (sum(1 for r in rows if r[2]), sum(1 for r in rows if r[3]), out_dir))
    print("用法：把 sXX-image.txt 的内容直接贴到 Seedream / 即梦；sXX-video.txt 贴到 Seedance / 可灵（首帧用对应的 sXX 图）。")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

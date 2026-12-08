#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""成片质检：查时长、缺失素材、旁白溢出、黑帧、静音、音量峰值、字幕长度，
以及交付级校验（BGM 授权、对口型、人物锚点引用）。

用法：
    python qc.py <project.json>
    python qc.py <project.json> --deliver     # 交付模式：授权/对口型缺失算不通过
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path


def ffmpeg_exe():
    c = shutil.which("ffmpeg")
    if c:
        return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg")


FF = ffmpeg_exe()
OK, BAD, WARN = [], [], []


def run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def dur_of(p):
    try:
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        out = run([FF, "-i", str(p)])
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out.stderr)
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--deliver", action="store_true",
                    help="交付模式：BGM 授权、对口型、全静帧等按不通过处理")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    scenes = pj.get("scenes", [])
    gap = float(pj.get("audio", {}).get("gap", 0.55))
    total = 0.0

    # 角色锚点引用校验
    chars = {c.get("id"): c for c in (pj.get("characters") or [])}
    n_clip_plan = 0
    n_dialogue_on_still = 0
    lip_ok = lip_missing = 0

    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        if sc.get("character") and sc["character"] not in chars:
            BAD.append("%s 引用了不存在的角色 id：%s" % (sid, sc["character"]))
        if sc.get("type") == "clip":
            n_clip_plan += 1
        if sc.get("dialogue") and sc.get("type") != "clip":
            n_dialogue_on_still += 1
            WARN.append("%s 有对白但不是 clip，嘴不动会显得假" % sid)
        lip = sc.get("lipsync")
        if lip:
            lp = root / (lip.get("src") or "")
            if lp.exists() and lp.stat().st_size > 1024:
                lip_ok += 1
            else:
                lip_missing += 1
                BAD.append("%s 声明了对口型视频但文件不存在：%s" % (sid, lip.get("src")))
        elif pj.get("lipsync_enabled") and sc.get("dialogue") and sc.get("type") == "clip":
            lip_missing += 1
            (BAD if args.deliver else WARN).append(
                "%s 开了 lipsync_enabled 但没生成对口型视频（跑 lipsync.py --write）" % sid)

    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        src = sc.get("src")
        if src:
            p = root / src
            if not p.exists() or p.stat().st_size < 1024:
                BAD.append("%s 画面缺失或为空：%s" % (sid, src))
        nar = sc.get("narration")
        nd = 0.0
        if nar:
            p = root / nar
            if not p.exists():
                BAD.append("%s 旁白缺失：%s" % (sid, nar))
            else:
                nd = dur_of(p)
        line_gap = float(pj.get("audio", {}).get("line_gap", 0.45))
        nd_total = nd
        for line in sc.get("dialogue", []) or []:
            lp = root / (line.get("src") or "")
            if not lp.exists():
                BAD.append("%s 对白缺失：%s" % (sid, line.get("src")))
                continue
            nd_total += dur_of(lp) + line_gap
            if not (line.get("text") or "").strip():
                WARN.append("%s 有对白音频但没写台词文本" % sid)
        narr_delay = float(pj.get("audio", {}).get("narration_delay", 0.3))
        est = 0.0
        if nd:
            est = narr_delay + nd + line_gap
        for line in sc.get("dialogue", []) or []:
            lp = root / (line.get("src") or "")
            if lp.exists():
                est += dur_of(lp) + line_gap
        if est:
            est += 0.35
        d = float(sc.get("duration") or (est if est else 4.0))
        if est and est - 0.2 > d:
            BAD.append("%s 音轨 %.2fs 超过镜头 %.2fs" % (sid, est, d))
        if d < 3:
            WARN.append("%s 只有 %.1fs，太短" % (sid, d))
        if d > 15:
            WARN.append("%s 长达 %.1fs，需要加运镜或拆镜" % (sid, d))
        st = sc.get("subtitle") or ""
        mc = int(pj.get("subtitle", {}).get("max_chars", 15))
        ml = int(pj.get("subtitle", {}).get("max_lines", 2))
        texts = [st] if st else []
        for line in sc.get("dialogue", []) or []:
            t = line.get("text") or ""
            if t:
                texts.append(("%s：%s" % (line.get("speaker"), t)) if line.get("speaker") else t)
        for tx in texts:
            est_lines = max(1, -(-len(tx.replace("\n", "")) // mc))
            if est_lines > ml:
                WARN.append("%s 字幕约 %d 行，超过设定 %d 行，建议拆句" % (sid, est_lines, ml))
            if tx and len(tx) / max(d, 0.1) > 5.4:
                WARN.append("%s 字幕 %.1f 字/秒，念不完，需要加时长或删字" % (sid, len(tx) / max(d, 0.1)))
        total += d

    # 目标时长
    tgt = pj.get("target_seconds")
    if tgt:
        diff = abs(total - float(tgt))
        if diff > float(tgt) * 0.15:
            (BAD if args.deliver else WARN).append(
                "总时长 %.0fs 与目标 %ss 差 %.0fs（超过 15%%）" % (total, tgt, diff))

    # 动态镜头数量（硬规矩：不能全静帧）
    if n_clip_plan == 0 and total > 30:
        msg = "全片 0 个动态镜头，成片会像幻灯片（SKILL.md 硬规矩 1）"
        (BAD if args.deliver and not pj.get("allow_all_stills") else WARN).append(msg)

    # BGM 授权（交付模式强制）
    aud = pj.get("audio", {})
    lic = aud.get("bgm_license") or {}
    bgm_rel = aud.get("bgm")
    bgm_exists = bool(bgm_rel and (root / bgm_rel).exists())
    lic_type = (lic.get("type") or "").strip()
    if bgm_exists and not lic_type:
        (BAD if args.deliver else WARN).append("BGM 没有授权信息（audio.bgm_license.type 为空）")
    elif lic_type == "placeholder":
        (BAD if args.deliver else WARN).append("BGM 还是占位音轨，交付前必须换成正式音乐")
    elif lic_type and lic_type not in ("generated", "licensed", "public-domain", "cc0"):
        WARN.append("BGM 授权类型不常见：%s（可用 generated / licensed / public-domain / cc0）" % lic_type)
    if lic_type in ("generated", "licensed", "public-domain", "cc0") and not (lic.get("source") or "").strip():
        (BAD if args.deliver else WARN).append("BGM 授权缺少来源（audio.bgm_license.source）")

    if n_clip_plan or lip_ok or lip_missing:
        print("动态镜头：计划 %d 条；对口型：完成 %d，缺 %d" % (n_clip_plan, lip_ok, lip_missing))
    if n_dialogue_on_still:
        print("对白配在静帧上：%d 处" % n_dialogue_on_still)

    print("计划总时长：%.1f 秒 / %d 镜" % (total, len(scenes)))

    outs = list((root / "output").glob("*.mp4")) if (root / "output").exists() else []
    if not outs:
        BAD.append("output/ 下没有成片，先运行 render.py")
    else:
        f = max(outs, key=lambda x: x.stat().st_mtime)
        real = dur_of(f)
        print("成片：%s  实际 %.1f 秒" % (f.name, real))
        if abs(real - total) > 2.0:
            WARN.append("成片时长与计划差 %.1fs" % (real - total))

        out = run([FF, "-i", str(f), "-af", "volumedetect", "-f", "null", "-"])
        m = re.search(r"max_volume: (-?[\d.]+) dB", out.stderr)
        if m:
            mv = float(m.group(1))
            print("峰值音量：%.1f dB" % mv)
            if mv > -0.3:
                BAD.append("峰值 %.1f dB，有削波风险" % mv)
            if mv < -12:
                WARN.append("峰值只有 %.1f dB，整体偏小" % mv)

        out = run([FF, "-i", str(f), "-vf", "blackdetect=d=0.8:pix_th=0.06", "-an", "-f", "null", "-"])
        blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", out.stderr)
        blacks = [b for b in blacks if float(b[1]) - float(b[0]) > 0.8
                  and float(b[1]) < real - 0.5]
        if blacks:
            WARN.append("检测到 %d 段黑帧：%s" % (len(blacks), blacks[:3]))

        out = run([FF, "-i", str(f), "-af", "silencedetect=n=-45dB:d=2", "-f", "null", "-"])
        sils = re.findall(r"silence_start: ([\d.]+)", out.stderr)
        if sils:
            WARN.append("检测到 %d 段 >2s 静音（开头：%s）" % (len(sils), sils[:3]))

    for x in OK:
        print("  OK  " + x)
    for x in WARN:
        print("  !   " + x)
    for x in BAD:
        print("  X   " + x)
    mode = "交付模式" if args.deliver else "草稿模式"
    print("\n结论（%s）：%s" % (mode, "可交付（仍需人工完整看一遍）" if not BAD else "有问题，先修"))
    sys.exit(1 if BAD else 0)


if __name__ == "__main__":
    main()

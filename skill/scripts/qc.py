#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""成片质检：查时长、缺失素材、旁白溢出、黑帧、静音、音量峰值、字幕长度。

用法：
    python qc.py <project.json>
"""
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
    pj_path = Path(sys.argv[1]).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    scenes = pj.get("scenes", [])
    gap = float(pj.get("audio", {}).get("gap", 0.55))
    total = 0.0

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
    print("\n结论：%s" % ("可交付（仍需人工完整看一遍）" if not BAD else "有问题，先修"))
    sys.exit(1 if BAD else 0)


if __name__ == "__main__":
    main()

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
    ap.add_argument("--review", action="store_true",
                    help="额外生成 output/review-分镜.md，用于给客户确认")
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

    # ---- 叙事与风格一致性（v1.5 新增）----
    nar = pj.get("narrative") or {}
    st = pj.get("style") if isinstance(pj.get("style"), dict) else {}
    years = [sc.get("year") for sc in scenes if isinstance(sc.get("year"), int)]
    if years != sorted(years):
        WARN.append("年份不是递增的：%s（回忆片可以插叙，但要确认是有意的）" % years)

    birth = None
    if pj.get("characters"):
        birth = (pj["characters"][0] or {}).get("birth_year")
    if isinstance(birth, int) and years:
        if years[0] < birth:
            BAD.append("第一个镜头的年份 %d 早于出生年 %d" % (years[0], birth))
        for i, sc in enumerate(scenes, 1):
            y, age = sc.get("year"), sc.get("age")
            if isinstance(y, int) and isinstance(age, (int, float)) and abs((y - birth) - age) > 1:
                WARN.append("%s 标 %s 岁，但 %d-%d=%d 岁，差得有点多"
                            % (sc.get("id") or "s%02d" % i, age, y, birth, y - birth))

    motif = st.get("motif") or []
    if motif:
        blob = " ".join(str(sc.get(k) or "") for sc in scenes
                        for k in ("desc", "props", "subtitle", "note", "action"))
        used = [m for m in motif if m and m in blob]
        unused = [m for m in motif if m and m not in blob]
        if len(used) < 2:
            WARN.append("母题定了 %d 个，分镜里只出现 %d 个：母题要反复出现（3 次以上）才立得住" % (len(motif), len(used)))
        elif unused:
            WARN.append("这些母题在分镜里一次都没出现：%s" % "、".join(unused))

    overrides = [sc.get("id") for sc in scenes if sc.get("style")]
    if len(overrides) > max(1, len(scenes) * 0.3):
        WARN.append("%d/%d 个镜头单独改了风格句，全片影调可能散了：%s"
                    % (len(overrides), len(scenes), "、".join([x for x in overrides if x])))

    seq, last, run_len = [], None, 1
    for sc in scenes:
        m = sc.get("motion") or "zoom_in"
        if m == last:
            run_len += 1
        else:
            if run_len >= 3:
                seq.append("%s×%d" % (last, run_len))
            last, run_len = m, 1
    if run_len >= 3:
        seq.append("%s×%d" % (last, run_len))
    if seq:
        WARN.append("连续多个镜头用同一种运镜（%s），观众会觉得单调，建议穿插 still 或反向运镜" % "、".join(seq))

    if (pj.get("brief") or {}).get("scene") in ("retire", "memorial") \
            and not any(sc.get("type") == "endcard" for sc in scenes):
        WARN.append("退休/追思片没有 endcard 结尾卡：这类片结尾需要一个安静的画面 + 一句话收住")

    gates = pj.get("gates") or {}
    gate_missing = [k for k in ("brief", "story", "images", "clips")
                    if (gates.get(k) or {}).get("status") != "passed"]
    if gate_missing:
        (BAD if args.deliver else WARN).append("还有闸门没过：%s（交付前必须全过）" % "、".join(gate_missing))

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
    exp = (lic.get("expires") or "").strip()
    if exp:
        try:
            from datetime import date, datetime as _dt
            d = _dt.strptime(exp, "%Y-%m-%d").date()
            if d < date.today():
                (BAD if args.deliver else WARN).append("BGM 授权已过期（%s），交付前必须续期或换曲" % exp)
        except ValueError:
            WARN.append("BGM 授权到期日写法看不懂：%s（应为 YYYY-MM-DD）" % exp)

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

    if args.review:
        (root / "output").mkdir(exist_ok=True)
        br = pj.get("brief") or {}
        md = ["# 分镜确认稿 · %s" % (pj.get("title") or root.name), "",
              "| 项目 | 内容 |", "|---|---|",
              "| 场合 | %s |" % (br.get("scene_name") or "未指定"),
              "| 基调 | %s |" % (nar.get("tone") or "未指定"),
              "| 结构 | %s |" % (nar.get("structure") or "未指定"),
              "| 视角 | %s |" % (nar.get("pov") or "未指定"),
              "| 人物气质 | %s |" % ("、".join(nar.get("persona") or []) or "未指定"),
              "| 地域 | %s |" % (((st.get("region") or {}).get("name")) or "未指定"),
              "| 性格 | %s |" % (((nar.get("persona_hint") or {}).get("name")) or "未指定"),
              "| 总时长 | %.0f 秒 / %d 镜 |" % (total, len(scenes)),
              "| 动态镜 | %d 条 |" % n_clip_plan,
              "| 对白 | %d 句 |" % sum(len(sc.get("dialogue") or []) for sc in scenes),
              "", "## 分镜", "",
              "| 镜号 | 时长 | 类型 | 景别/运镜 | 画面 | 旁白/字幕 | 对白 | 素材 |",
              "|---|---|---|---|---|---|---|---|"]
        for i, sc in enumerate(scenes, 1):
            sid = sc.get("id") or "s%02d" % i
            dlg = "；".join([("%s：%s" % ((x.get("speaker") or ""), x.get("text") or "")).strip("：")
                             for x in (sc.get("dialogue") or [])]) or "—"
            md.append("| %s | %s | %s | %s / %s | %s | %s | %s | %s |" % (
                sid, sc.get("duration") or "auto", sc.get("type") or "photo",
                sc.get("shot") or "—", sc.get("motion") or "—",
                (sc.get("desc") or sc.get("note") or "—").replace("|", "/"),
                (sc.get("subtitle") or "—").replace("\n", " ").replace("|", "/"),
                dlg.replace("|", "/"), sc.get("src") or "—"))
        md += ["", "## 提示词", "", "见 `prompts/index.md`；单镜文件为 `prompts/sXX-image.txt` / `sXX-video.txt`。", "",
               "## 待确认", "",
               "1. 时间点、称呼、职务有没有错。",
               "2. 有没有编造的事（AI 最容易在这里加戏）。",
               "3. 每镜一句话说清了吗，说不清就是该拆镜。",
               "4. 情绪有没有一个「顶」；结尾那句话对不对。"]
        (root / "output" / "review-分镜.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        print("分镜确认稿：output/review-分镜.md")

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

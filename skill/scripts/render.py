#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 project.json 渲染成人物一生故事线短片。

用法：
    python render.py <project.json> [--draft] [--no-bgm]

支持：
    静态画面（photo/image）运镜、动态镜头（clip）回旋循环、
    旁白（narration）、多角色对白（dialogue）逐句字幕、
    BGM 混音、字幕烧制、SRT 导出。

输出：
    <项目>/output/<output_name>.mp4
    <项目>/output/字幕.srt
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

WARN = []
PUNCT = "，。、；：！？）】》”’"
BREAK_AT = "，。、；：！？"
FF = None


def log(msg):
    print(msg, flush=True)


def ffmpeg_exe():
    cand = shutil.which("ffmpeg")
    if cand:
        return cand
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg：请先执行 pip install imageio-ffmpeg")


def run(args, desc=""):
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.stderr.write("\n[ffmpeg 失败] %s\n%s\n" % (desc, (p.stderr or "")[-3000:]))
        raise SystemExit(1)
    return p


def esc(path):
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def media_duration(path):
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        # 注意：ffmpeg 只是探测，必然返回非 0，不能走 run()
        p = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p.stderr or "")
        if not m:
            return 0.0
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def wrap(text, max_chars, max_lines=2):
    if not text:
        return ""
    lines = []
    for raw in str(text).split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        if len(raw) <= max_chars * 1.4:
            lines.append(raw)
            continue
        buf, i, n = "", 0, len(raw)
        while i < n:
            buf += raw[i]
            i += 1
            if len(buf) >= max_chars:
                while i < n and raw[i] in PUNCT:
                    buf += raw[i]
                    i += 1
                lines.append(buf)
                buf = ""
            elif raw[i - 1] in BREAK_AT and len(buf) >= max_chars * 0.6 and i < n:
                lines.append(buf)
                buf = ""
        if buf:
            lines.append(buf)
    if len(lines) > max_lines:
        merged = "".join(lines[max_lines - 1:])
        if len(merged) <= max_chars * 1.45:
            lines = lines[: max_lines - 1] + [merged]
    return "\n".join(lines)


def motion_expr(motion, frames, amp=0.12):
    n = max(frames, 2)
    if motion == "zoom_in":
        return "min(1+%s*on/%d,%.4f)" % (amp, n, 1 + amp), "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "zoom_out":
        return "max(%.4f-%s*on/%d,1)" % (1 + amp, amp, n), "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "pan_left":
        return "%.4f" % (1 + amp), "(iw-iw/zoom)*(1-on/%d)" % n, "ih/2-(ih/zoom/2)"
    if motion == "pan_right":
        return "%.4f" % (1 + amp), "(iw-iw/zoom)*(on/%d)" % n, "ih/2-(ih/zoom/2)"
    if motion == "tilt_up":
        return "%.4f" % (1 + amp), "iw/2-(iw/zoom/2)", "(ih-ih/zoom)*(1-on/%d)" % n
    if motion == "tilt_down":
        return "%.4f" % (1 + amp), "iw/2-(iw/zoom/2)", "(ih-ih/zoom)*(on/%d)" % n
    return None, None, None


def make_scrim(path, width, height, bottom_alpha=0.55):
    try:
        import numpy as np
        from PIL import Image
    except Exception:
        return None
    alpha = np.linspace(0, bottom_alpha, height)[:, None]
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 3] = (alpha * 255).astype(np.uint8)
    Image.fromarray(arr, "RGBA").save(path)
    return path


def make_boomerang(src, out):
    run([FF, "-y", "-i", str(src), "-an", "-filter_complex",
         "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1[v]", "-map", "[v]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-pix_fmt", "yuv420p", str(out)], "boomerang %s" % Path(src).name)
    return out


def silence_wav(path, dur):
    run([FF, "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
         "-t", "%.3f" % dur, "-c:a", "pcm_s16le", str(path)], "silence")
    return path


def fit_wav(src, path, dur, vol=1.0):
    run([FF, "-y", "-i", str(src), "-af", "volume=%.2f,apad" % vol,
         "-t", "%.3f" % dur, "-ar", "48000", "-ac", "2",
         "-c:a", "pcm_s16le", str(path)], "fit %s" % Path(src).name)
    return path


def build_bgm_track(root, plan, cues, build):
    """按 audio.bgm_cues 铺一条完整 BGM 轨（每段循环铺满自己的时间跨度）。

    cues 形如 [{"from": "s01", "file": "bgm/a.wav", "volume": 0.2}, {"from": "s07", ...}]
    返回生成的全长 wav；没有可用 cue 时返回 None，调用方回退到单曲逻辑。
    """
    starts, t = {}, 0.0
    for p in plan:
        starts[p["id"]] = t
        t += p["dur"]
    total = t

    items = []
    for c in cues:
        rel = c.get("file") or ""
        f = root / rel
        if not f.exists():
            WARN.append("BGM 分段文件缺失：%s" % rel)
            continue
        if c.get("from") not in starts:
            WARN.append("BGM 分段的起始镜不存在：%s" % c.get("from"))
            continue
        items.append((starts[c["from"]], f, float(c.get("volume", 1.0))))
    if not items:
        return None
    items.sort()

    entries = []
    if items[0][0] > 0.01:
        lead = build / "bgm_lead.wav"
        silence_wav(lead, items[0][0])
        entries.append(lead)
    for i, (st, f, vol) in enumerate(items):
        end = items[i + 1][0] if i + 1 < len(items) else total
        dur = end - st
        if dur <= 0.01:
            continue
        out = build / ("bgm_cue_%02d.wav" % i)
        run([FF, "-y", "-stream_loop", "-1", "-i", str(f), "-t", "%.3f" % dur,
             "-af", "volume=%.3f,aresample=48000" % vol, "-ac", "2",
             "-c:a", "pcm_s16le", str(out)], "bgm cue %s" % f.name)
        entries.append(out)

    lst = build / "bgm_list.txt"
    with open(lst, "w", encoding="utf-8") as fh:
        for e in entries:
            fh.write("file '%s'\n" % str(e).replace("\\", "/"))
    full = build / "bgm_full.wav"
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c:a", "pcm_s16le", str(full)], "bgm concat")
    log("  BGM 分段：%d 段，全长 %.2f 秒" % (len(items), total))
    return full


def media_size(path):
    p = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", p.stderr or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def build_plan(pj, root, fps, narr_delay, line_gap):
    """排时间轴：每镜时长、帧数、字幕/配音事件。render 与 assemble 共用同一套排期。"""
    scenes = pj.get("scenes", [])
    if not scenes:
        sys.exit("project.json 里没有 scenes")
    plan = []
    for idx, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % idx
        events = []
        cursor = narr_delay
        notes = []

        nar = sc.get("narration")
        if nar:
            p = root / nar
            if p.exists() and p.stat().st_size > 1024:
                d = media_duration(p)
                events.append((cursor, d, sc.get("subtitle") or "", p))
                cursor += d + line_gap
            else:
                notes.append("旁白缺失 %s" % nar)

        for line in sc.get("dialogue", []) or []:
            p = root / line.get("src", "")
            if not p.exists() or p.stat().st_size <= 1024:
                notes.append("对白缺失 %s" % line.get("src"))
                continue
            d = media_duration(p)
            txt = line.get("text") or ""
            spk = line.get("speaker") or ""
            text = ("%s：%s" % (spk, txt)) if spk else txt
            events.append((cursor, d, text, p))
            cursor += d + float(line.get("gap", line_gap))

        dur = sc.get("duration")
        if dur is None:
            dur = cursor + 0.35 if events else 4.0
        dur = float(dur)
        need = cursor + 0.15 if events else 0
        if need > dur + 0.01:
            notes.append("音轨比镜头长 %.2fs，已自动延长" % (need - dur))
            dur = need
        dur = max(dur, 3.0)
        for n in notes:
            WARN.append("%s %s" % (sid, n))
        plan.append({"id": sid, "scene": sc, "dur": round(dur, 2),
                     "frames": max(2, int(round(dur * fps))), "events": events})
        log("  %-4s %-6s %5.2fs  轨道 %d" % (sid, sc.get("type", "image"), dur, len(events)))
    return plan


def write_srt(out_dir, plan, max_chars, max_lines):
    def ts(t):
        h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
        return "%02d:%02d:%06.3f" % (h, m, s)

    lines, cursor, n = [], 0.0, 0
    for p in plan:
        for (st, d, txt, _) in p["events"]:
            t = wrap(txt, max_chars, max_lines)
            if not t:
                continue
            n += 1
            lines.append("%d\n%s --> %s\n%s\n" % (n, ts(cursor + st), ts(cursor + st + d), t))
        cursor += p["dur"]
    out = Path(out_dir) / "字幕.srt"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def assemble_from_renders(root, plan, out_dir, name, bgm, bgm_vol, fade_in, fade_out):
    """把 renders/<id>.mp4 按镜序拼成成片，并混入 BGM。缺段直接报错，不猜。"""
    rd = Path(root) / "renders"
    missing = [p["id"] for p in plan if not (rd / ("%s.mp4" % p["id"])).exists()]
    if missing:
        sys.exit("缺少片段：%s\n先跑 render.py <project.json> --only %s"
                 % ("、".join(missing), ",".join(missing)))
    for p in plan:
        f = rd / ("%s.mp4" % p["id"])
        d = media_duration(f)
        if abs(d - p["dur"]) > 0.35:
            WARN.append("%s 片段实际 %.2fs 与计划 %.2fs 差得较多，字幕可能对不上"
                        % (p["id"], d, p["dur"]))
    sizes = dict((p["id"], media_size(rd / ("%s.mp4" % p["id"]))) for p in plan)
    uniq = set(sizes.values())
    if len(uniq) > 1:
        detail = "，".join("%s=%dx%d" % (k, v[0], v[1]) for k, v in sizes.items())
        sys.exit("片段分辨率不一致，拼不上：%s\n多半是有的段用了 --draft、有的没用。同一批请统一。"
                 % detail)

    build = Path(root) / "build"
    build.mkdir(exist_ok=True)
    lst = build / "renders.txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in plan:
            f.write("file '%s'\n" % str(rd / ("%s.mp4" % p["id"])).replace("\\", "/"))
    raw = build / "assemble_raw.mp4"
    r = subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", str(raw)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        WARN.append("片段 -c copy 拼接失败，已改用重编码拼接")
        run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
             "-c:a", "aac", "-b:a", "192k", str(raw)], "concat renders")

    total = media_duration(raw)
    final = Path(out_dir) / ("%s.mp4" % name)
    if bgm and bgm.exists():
        fc = ("[1:a]volume=%.3f,afade=t=in:st=0:d=%.3f,afade=t=out:st=%.3f:d=%.3f[b];"
              "[0:a][b]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[a]"
              % (bgm_vol, fade_in, max(0.0, total - fade_out), fade_out))
        run([FF, "-y", "-i", str(raw), "-stream_loop", "-1", "-i", str(bgm),
             "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-shortest", "-movflags", "+faststart", str(final)], "assemble + bgm")
    else:
        run([FF, "-y", "-i", str(raw), "-c", "copy", "-movflags", "+faststart",
             str(final)], "assemble")
    return final, round(total, 2)


def main():
    global FF
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--no-bgm", action="store_true")
    ap.add_argument("--segment-seconds", type=float, default=0,
                    help="按 N 秒切段渲染再拼接（长片用）。0 = 不切段")
    ap.add_argument("--only", default="",
                    help="只渲染指定镜（逗号分隔，如 s03,s05），输出到 renders/<id>.mp4")
    ap.add_argument("--assemble", action="store_true",
                    help="不重渲，把 renders/ 里的片段按镜序拼成成片并混 BGM")
    ap.add_argument("--force", action="store_true",
                    help="跳过确认闸门检查（checkpoint 未通过也允许出片）")
    args = ap.parse_args()

    FF = ffmpeg_exe()
    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))

    gates = pj.get("gates") or {}
    if not args.force:
        need, label = ("images", "分镜图还没确认") if args.only else ("clips", "分镜片段还没确认")
        if (gates.get(need) or {}).get("status") != "passed":
            sys.exit("%s（闸门 %s 未通过）。\n"
                     "确认后执行：python checkpoint.py %s --pass %s\n"
                     "确实要跳过：加 --force" % (label, need, args.project, need))

    W = int(pj.get("canvas", {}).get("width", 1080))
    H = int(pj.get("canvas", {}).get("height", 1920))
    FPS = int(pj.get("canvas", {}).get("fps", 25))
    if args.draft:
        W, H = W // 2 // 2 * 2, H // 2 // 2 * 2

    font_path = pj.get("font", {}).get("path") or "C:/Windows/Fonts/msyh.ttc"
    if not Path(font_path).exists():
        for cand in ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
                     "/System/Library/Fonts/PingFang.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
            if Path(cand).exists():
                font_path = cand
                break

    sub = pj.get("subtitle", {})
    sub_size = max(18, int(sub.get("size", 50) * (W / 1080.0)))
    margin = int(sub.get("margin_bottom", 250) * (H / 1920.0))
    max_chars = int(sub.get("max_chars", 15))
    max_lines = int(sub.get("max_lines", 3))
    border = int(sub.get("border", 3))

    aud = pj.get("audio", {})
    gap = float(aud.get("gap", 0.55))
    line_gap = float(aud.get("line_gap", 0.45))
    bgm_rel = aud.get("bgm")
    bgm = (root / bgm_rel) if bgm_rel else None
    bgm_vol = float(aud.get("bgm_volume", 0.18))
    narr_vol = float(aud.get("narration_volume", 1.0))
    fade_in = float(aud.get("fade_in", 1.2))
    fade_out = float(aud.get("fade_out", 2.2))
    narr_delay = float(aud.get("narration_delay", 0.3))

    # 风格层：由 brief.py --lock 写入，决定卡片底色、标题与字幕颜色、遮罩强度、默认运镜幅度
    style = pj.get("style") if isinstance(pj.get("style"), dict) else {}
    pal = style.get("palette") or {}
    C_BG = str(pal.get("bg") or "0x14100C")
    C_TITLE = str(pal.get("title") or "0xF2E6D2")
    C_CARDS = str(pal.get("sub") or "0xE3D3B4")
    C_SUB = str(pal.get("subtitle") or "white")
    SCRIM_A = float(pal.get("scrim", 0.55))
    MOTION_AMP = float((style.get("motion") or {}).get("amp", 0.12))

    scenes = pj.get("scenes", [])
    if not scenes:
        sys.exit("project.json 里没有 scenes")

    build = root / "build"
    if build.exists():
        shutil.rmtree(build, ignore_errors=True)
    for d in ["v", "a", "t", "c"]:
        (build / d).mkdir(parents=True, exist_ok=True)
    out_dir = root / "output"
    out_dir.mkdir(exist_ok=True)

    # ---------- 1. 排时间轴 ----------
    plan = build_plan(pj, root, FPS, narr_delay, line_gap)
    total = sum(p["dur"] for p in plan)
    log("总时长 %.2f 秒，%d 镜" % (total, len(plan)))

    only_ids = [x.strip() for x in (args.only or "").split(",") if x.strip()]
    if only_ids:
        known = [p["id"] for p in plan]
        unknown = [x for x in only_ids if x not in known]
        if unknown:
            sys.exit("找不到这些镜：%s（现有：%s）" % (",".join(unknown), ",".join(known)))
        plan = [p for p in plan if p["id"] in only_ids]
        log("只渲染：%s，共 %.2f 秒" % (",".join(only_ids), sum(p["dur"] for p in plan)))

    # 分段 BGM：由 audio.bgm_cues 铺一条全长轨，后续混音逻辑（atrim 偏移）完全复用
    cues = aud.get("bgm_cues") or []
    if cues and not only_ids:
        track = build_bgm_track(root, plan, cues, build)
        if track:
            bgm = track

    # ---------- 1.5 只拼片（不重渲） ----------
    if args.assemble:
        name = re.sub(r"[\\/:*?\"<>|]", "_", pj.get("output_name") or pj.get("title") or "life_story")
        final, tsec = assemble_from_renders(root, plan, out_dir, name, bgm, bgm_vol,
                                            fade_in, fade_out)
        write_srt(out_dir, plan, max_chars, max_lines)
        log("\n成片：%s" % final)
        log("时长：%.2f 秒  分辨率：%dx%d" % (tsec, W, H))
        if WARN:
            log("\n提醒：")
            for w in WARN:
                log("  - " + w)
        return

    # ---------- 2. 逐镜画面 ----------
    def text_clip(name, text, size, color, borderw, y_expr=None, enable=None):
        tf = build / "t" / ("%s.txt" % name)
        tf.write_text(text, encoding="utf-8")
        opt = ("drawtext=fontfile='%s':textfile='%s':fontsize=%d:fontcolor=%s"
               ":borderw=%d:bordercolor=black@0.85:line_spacing=%d"
               ":shadowcolor=black@0.45:shadowx=0:shadowy=2"
               ":x=max(28\\,(w-text_w)/2):y=%s"
               % (esc(font_path), esc(tf), size, color, borderw, int(size * 0.35),
                  y_expr or "h-text_h-%d" % margin))
        if enable:
            opt += ":enable='between(t,%.2f,%.2f)'" % enable
        return opt

    for i, p in enumerate(plan):
        sc = p["scene"]
        sid, dur, frames = p["id"], p["dur"], p["frames"]
        typ = sc.get("type", "image")
        out = build / "v" / ("%02d.mp4" % i)
        vfade = ("fade=t=in:st=0:d=0.3,fade=t=out:st=%.2f:d=0.3" % max(0.0, dur - 0.3)
                 if sc.get("transition", "fade") != "none" else "null")
        subs = [(s, min(s + d, dur - 0.05), wrap(t, max_chars, max_lines))
                for (s, d, t, _) in p["events"] if t]

        if typ in ("title", "endcard"):
            title = sc.get("card_title") or pj.get("title", "")
            subc = sc.get("card_sub") or ""
            bg_src = sc.get("src")
            if typ == "endcard" and bg_src and (root / bg_src).exists():
                chain = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1,"
                         "eq=brightness=-0.12:saturation=0.78,boxblur=2:1" % (W, H, W, H))
                inputs = ["-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % dur,
                          "-i", str(root / bg_src)]
            else:
                chain = "color=c=%s:s=%dx%d:r=%d:d=%.2f" % (C_BG, W, H, FPS, dur)
                inputs = []
            fc = chain + ","
            if typ == "title":
                fc += text_clip(sid + "_t", title, int(84 * W / 1080), C_TITLE, 0, "(h-text_h)/2-90") + ","
                if subc:
                    fc += text_clip(sid + "_s", subc, int(34 * W / 1080), C_CARDS, 0, "(h)/2+50") + ","
            else:
                fc += text_clip(sid + "_t", title, int(70 * W / 1080), C_TITLE, 2, "(h-text_h)/2-40") + ","
                if subc:
                    fc += text_clip(sid + "_s", subc, int(32 * W / 1080), C_CARDS, 0, "(h)/2+80") + ","
            fc += vfade
            run([FF, "-y"] + inputs + ["-filter_complex", fc, "-t", "%.2f" % dur,
                                       "-r", str(FPS), "-c:v", "libx264", "-preset",
                                       "veryfast" if args.draft else "medium",
                                       "-crf", "28" if args.draft else "20",
                                       "-pix_fmt", "yuv420p", "-an", str(out)], "scene %s" % sid)
            continue

        src_rel = (sc.get("src") or "").strip()
        src = (root / src_rel) if src_rel else None
        if src is None or not src.exists():
            WARN.append("%s 画面缺失：%s" % (sid, sc.get("src") or "（src 为空）"))
            src = None

        # 对口型：存在 lipsync.src 时优先用它（见 scripts/lipsync.py）
        lip = sc.get("lipsync")
        if lip and src is not None:
            lp = root / (lip.get("src") or "")
            if lp.exists() and lp.stat().st_size > 1024:
                src = lp
                log("  %s 使用对口型视频 %s" % (sid, lip.get("src")))
            else:
                WARN.append("%s 对口型视频缺失，回退到原片：%s" % (sid, lip.get("src")))

        scrim_h = int(H * 0.32)
        scrim = make_scrim(build / ("scrim_%dx%d.png" % (W, scrim_h)), W, scrim_h,
                           bottom_alpha=SCRIM_A) if subs else None

        if typ == "clip" and src:
            # loop_mode: boomerang（短片段来回放，默认）/ none（真实生成片段，短了就定格补足）/ loop（硬循环）
            mode = sc.get("loop_mode", "boomerang")
            if mode == "boomerang":
                use = build / "c" / ("%s_boom.mp4" % sid)
                make_boomerang(src, use)
                inputs = ["-stream_loop", "-1", "-i", str(use)]
                tail = ""
            elif mode == "none":
                inputs = ["-i", str(src)]
                tail = ",tpad=stop_mode=clone:stop_duration=%.2f" % dur
            else:
                inputs = ["-stream_loop", "-1", "-i", str(src)]
                tail = ""
            base = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                    "setsar=1,fps=%d%s[bg]" % (W, H, W, H, FPS, tail))
        elif src:
            inputs = ["-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % dur, "-i", str(src)]
            big_w, big_h = int(W * 1.6) // 2 * 2, int(H * 1.6) // 2 * 2
            base = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1"
                    % (big_w, big_h, big_w, big_h))
            z, x, y = motion_expr(sc.get("motion", "zoom_in"), frames, float(sc.get("amp", MOTION_AMP)))
            if z:
                base += ",zoompan=z='%s':x='%s':y='%s':d=1:s=%dx%d:fps=%d[bg]" % (z, x, y, W, H, FPS)
            else:
                base += ",scale=%d:%d[bg]" % (W, H)
        else:
            inputs = []
            base = "color=c=%s:s=%dx%d:r=%d:d=%.2f[bg]" % (C_BG, W, H, FPS, dur)

        if scrim:
            inputs += ["-i", str(scrim)]
            fc = base + ";[bg][1:v]overlay=0:%d:format=auto" % (H - scrim_h)
        else:
            # 没有字幕条时，base 末尾的 [bg] 没人接，会被 ffmpeg 判成悬空输出；
            # 去掉标签让后面的 drawtext/fade 直接串在这条链上。
            fc = base[:-4] if base.endswith("[bg]") else base

        for k, (t0, t1, txt) in enumerate(subs):
            fc += "," + text_clip("%s_%d" % (sid, k), txt, sub_size, C_SUB, border,
                                  enable=(t0, t1))
        fc += "," + vfade

        run([FF, "-y"] + inputs + ["-filter_complex", fc, "-t", "%.2f" % dur,
                                   "-r", str(FPS), "-c:v", "libx264", "-preset",
                                   "veryfast" if args.draft else "medium",
                                   "-crf", "28" if args.draft else "20",
                                   "-pix_fmt", "yuv420p", "-an", str(out)], "scene %s" % sid)
        log("  渲染 %s 完成" % sid)

    # ---------- 3. 逐镜音轨 ----------
    a_list = build / "a" / "list.txt"
    with open(a_list, "w", encoding="utf-8") as f:
        for i, p in enumerate(plan):
            outa = build / "a" / ("%02d.wav" % i)
            pieces, cursor = [], 0.0
            if p["events"]:
                for j, (st, d, txt, wav) in enumerate(p["events"]):
                    if st > cursor + 0.01:
                        pieces.append(silence_wav(build / "a" / ("%02d_%02d_g.wav" % (i, j)), st - cursor))
                        cursor = st
                    pieces.append(fit_wav(wav, build / "a" / ("%02d_%02d_l.wav" % (i, j)), d, narr_vol))
                    cursor += d
                if p["dur"] > cursor + 0.01:
                    pieces.append(silence_wav(build / "a" / ("%02d_tail.wav" % i), p["dur"] - cursor))
            else:
                pieces.append(silence_wav(build / "a" / ("%02d_sil.wav" % i), p["dur"]))
            lst = build / "a" / ("%02d_list.txt" % i)
            with open(lst, "w", encoding="utf-8") as lf:
                for pc in pieces:
                    lf.write("file '%s'\n" % str(pc).replace("\\", "/"))
            run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                 "-c:a", "pcm_s16le", str(outa)], "audio %s" % p["id"])
            f.write("file '%s'\n" % str(outa).replace("\\", "/"))

    # ---------- 3.5 逐段出片 ----------
    if only_ids:
        rd = root / "renders"
        rd.mkdir(exist_ok=True)
        for i, p in enumerate(plan):
            out = rd / ("%s.mp4" % p["id"])
            run([FF, "-y", "-i", str(build / "v" / ("%02d.mp4" % i)),
                 "-i", str(build / "a" / ("%02d.wav" % i)),
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                 "-shortest", "-movflags", "+faststart", str(out)], "片段 %s" % p["id"])
            log("  片段 %-4s %5.2fs → %s" % (p["id"], p["dur"], out))
        log("\n共 %d 段，在 %s" % (len(plan), rd))
        log("看完不满意就改这一镜再重跑 --only <id>；全满意后 --assemble 拼成片")
        return

    # ---------- 4. 分段拼接 ----------
    # 长片一次合成容易超时/爆内存，按 --segment-seconds 切段，段内先各自混音出片，最后整体拼接。
    seg_max = float(args.segment_seconds or 0)
    groups = []
    if seg_max > 0:
        cur, acc = [], 0.0
        for i, p in enumerate(plan):
            if cur and acc + p["dur"] > seg_max + 0.01:
                groups.append(cur)
                cur, acc = [], 0.0
            cur.append(i)
            acc += p["dur"]
        if cur:
            groups.append(cur)
    else:
        groups = [list(range(len(plan)))]
    if len(groups) > 1:
        log("分段渲染：%d 段（每段上限 %.0f 秒）" % (len(groups), seg_max))

    use_bgm = bool(bgm and bgm.exists() and not args.no_bgm)
    if bgm and not bgm.exists():
        WARN.append("BGM 缺失 %s，已跳过" % bgm)

    name = pj.get("output_name") or pj.get("title") or "life_story"
    name = re.sub(r"[\\/:*?\"<>|]", "_", name)
    final = out_dir / ("%s.mp4" % name)
    parts = []
    seg_offset = 0.0

    for gi, idxs in enumerate(groups):
        seg_ids = [plan[i]["id"] for i in idxs]
        seg_dur = sum(plan[i]["dur"] for i in idxs)

        v_list = build / ("vlist_%02d.txt" % gi)
        with open(v_list, "w", encoding="utf-8") as f:
            for i in idxs:
                f.write("file '%s'\n" % str(build / "v" / ("%02d.mp4" % i)).replace("\\", "/"))
        seg_video = build / ("seg_video_%02d.mp4" % gi)
        run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy",
             str(seg_video)], "concat video %d" % gi)

        a_list_seg = build / ("alist_%02d.txt" % gi)
        with open(a_list_seg, "w", encoding="utf-8") as f:
            for i in idxs:
                f.write("file '%s'\n" % str(build / "a" / ("%02d.wav" % i)).replace("\\", "/"))
        seg_narr = build / ("seg_narration_%02d.wav" % gi)
        run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(a_list_seg), "-c:a", "pcm_s16le",
             str(seg_narr)], "concat audio %d" % gi)

        seg_mix = build / ("seg_mix_%02d.wav" % gi)
        if use_bgm:
            is_first, is_last = (gi == 0), (gi == len(groups) - 1)
            fi = fade_in if is_first else 0.001
            fo = fade_out if is_last else 0.001
            fo_st = max(0.0, seg_dur - fo)
            fc = ("[1:a]atrim=start=%.3f:end=%.3f,asetpts=PTS-STARTPTS,volume=%.3f,"
                  "afade=t=in:st=0:d=%.3f,afade=t=out:st=%.3f:d=%.3f[b];"
                  "[0:a][b]amix=inputs=2:duration=first:dropout_transition=0,alimiter=limit=0.95[a]"
                  % (seg_offset, seg_offset + seg_dur, bgm_vol, fi, fo_st, fo))
            run([FF, "-y", "-i", str(seg_narr), "-stream_loop", "-1", "-i", str(bgm),
                 "-filter_complex", fc, "-map", "[a]", "-t", "%.3f" % seg_dur,
                 "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(seg_mix)],
                "mix bgm %d" % gi)
        else:
            run([FF, "-y", "-i", str(seg_narr), "-af", "alimiter=limit=0.95",
                 "-t", "%.3f" % seg_dur, "-ar", "48000", "-ac", "2",
                 "-c:a", "pcm_s16le", str(seg_mix)], "mix plain %d" % gi)

        part = build / ("part_%02d.mp4" % gi)
        run([FF, "-y", "-i", str(seg_video), "-i", str(seg_mix), "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(part)],
            "mux %d" % gi)
        parts.append(part)
        log("  第 %d/%d 段完成：%s（%.2fs）" % (gi + 1, len(groups), ",".join(seg_ids), seg_dur))
        seg_offset += seg_dur

    # ---------- 5. 输出 ----------
    if len(parts) == 1:
        shutil.copyfile(parts[0], final)
    else:
        plist = build / "parts.txt"
        with open(plist, "w", encoding="utf-8") as f:
            for p in parts:
                f.write("file '%s'\n" % str(p).replace("\\", "/"))
        r = subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(plist),
                            "-c", "copy", str(final)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            WARN.append("分段 -c copy 拼接失败，已改用重编码拼接")
            run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(plist),
                 "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
                "concat parts re-encode")

    # ---------- 7. 字幕 ----------
    write_srt(out_dir, plan, max_chars, max_lines)

    log("\n成片：%s" % final)
    log("时长：%.2f 秒  分辨率：%dx%d" % (total, W, H))
    if WARN:
        log("\n提醒：")
        for w in WARN:
            log("  - " + w)


if __name__ == "__main__":
    main()

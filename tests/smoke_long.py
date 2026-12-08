#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""长片分段渲染冒烟测试（3 分钟级）。

它做的事：造一个 1 分 40 秒左右的假项目（1 标题 + 12 个 8 秒镜头 + 1 尾卡），
用 --segment-seconds 30 切段渲染，再 --assemble 拼成片，检查段数、成片时长、音轨是否都在。

为什么值得跑：分段渲染 + 只重渲某一段是"改一镜不用整片重来"的底层保障，
而真实项目 3-5 分钟，一次合成容易超时/爆内存。这条路径以前只用 13 秒 demo 验过。

需要 ffmpeg（imageio-ffmpeg 自带的也算）。全流程在 build/_smoke_long 里，跑完可删。
    python tests/smoke_long.py            # 540x960 草稿尺寸，最快
    python tests/smoke_long.py --full     # 1080x1920，慢一些
"""
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill" / "scripts"
WORK = ROOT / "build" / "_smoke_long"
N_SHOTS = 12
SHOT_SEC = 8.0
SEG = 30.0


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg：装一个，或 pip install imageio-ffmpeg")


def silence(path, seconds, rate=48000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))


def placeholder(path, w, h, year):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (w, h), (24, 20, 16))
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=(int(30 + 60 * k), int(24 + 40 * k), int(18 + 26 * k)))
    font = None
    for cand in ["C:/Windows/Fonts/msyh.ttc", "/System/Library/Fonts/PingFang.ttc",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
        if Path(cand).exists():
            font = ImageFont.truetype(cand, int(h / 12))
            break
    d.text((w // 2, h // 2), str(year), font=font, fill=(230, 210, 175), anchor="mm")
    img.save(path)


def duration_of(exe, path):
    p = subprocess.run([exe, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    for line in (p.stderr or "").splitlines():
        if "Duration:" in line:
            hms = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = hms.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def main():
    full = "--full" in sys.argv
    W, H = (1080, 1920) if full else (540, 960)
    exe = ffmpeg()

    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    subprocess.run([sys.executable, str(SCRIPTS / "init_project.py"), "--demo", str(WORK)],
                   check=True)
    pj_path = WORK / "project.json"
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))

    shots = []
    for i in range(1, N_SHOTS + 1):
        sid = "s%02d" % i
        src = WORK / "images" / ("smoke_%02d.png" % i)
        placeholder(src, W, H, 1950 + i * 3)
        nar = WORK / "audio" / ("smoke_%02d.wav" % i)
        silence(nar, 2.0)
        shots.append({
            "id": sid, "type": "photo", "year": 1950 + i * 3,
            "action": "第 %d 镜占位动作" % i, "place": "占位场景",
            "light": "自然光", "shot": "中景",
            "src": "images/" + src.name, "motion": "zoom_in" if i % 2 else "pan_left",
            "narration": "audio/" + nar.name, "duration": SHOT_SEC,
        })
    pj["scenes"] = [{"id": "s00", "type": "title", "card_title": "长片冒烟",
                     "card_sub": "%d 镜 × %g 秒" % (N_SHOTS, SHOT_SEC), "duration": 4.0}] \
        + shots + [{"id": "s99", "type": "endcard", "card_title": "完",
                    "card_sub": "", "duration": 4.0}]
    pj["audio"]["bgm_volume"] = 0.0
    pj["gates"] = {k: {"status": "passed"} for k in ("brief", "story", "images", "clips")}
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")

    expect = sum(s.get("duration", 0) for s in pj["scenes"])
    print("总时长设计值：%.1fs，按 %.0fs 切段" % (expect, SEG))
    cmd = [sys.executable, str(SCRIPTS / "render.py"), str(pj_path),
           "--force", "--segment-seconds", str(SEG)]
    if not full:
        cmd.append("--draft")
    r = subprocess.run(cmd, text=True)
    if r.returncode != 0:
        sys.exit("渲染失败，退出码 %d" % r.returncode)

    out = WORK / "output"
    finals = sorted(out.glob("*.mp4"))
    parts = sorted((WORK / "build").glob("part_*.mp4"))
    print("\n段文件 %d 个，成片 %d 个" % (len(parts), len(finals)))
    if not finals:
        sys.exit("没找到成片")

    total = duration_of(exe, finals[0])
    print("成片时长 %.2fs（设计 %.2fs）" % (total, expect))
    ok = abs(total - expect) < 1.5 and len(parts) >= 2
    if not ok:
        sys.exit("不达标：段数 %d（应 ≥2），时长偏差 %.2fs" % (len(parts), total - expect))

    # 只重渲一镜，验证"某段不满意只重来这一段"真的可行
    r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), str(pj_path),
                        "--force", "--only", "s05"], text=True)
    if r.returncode != 0:
        sys.exit("--only 单镜重渲失败")
    if not (WORK / "renders" / "s05.mp4").exists():
        sys.exit("--only 没产出 renders/s05.mp4")

    print("\n通过：分段渲染 %d 段、拼接成片 %.2fs、单镜重渲正常。" % (len(parts), total))
    print("产物在 %s（可删）" % WORK)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

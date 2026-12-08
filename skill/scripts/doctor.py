#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""环境自检：确认这台机器能不能跑 life-story-video。

用法：
    python scripts/doctor.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

OK, BAD, TIP = [], [], []


def check_python():
    v = sys.version_info
    if v >= (3, 8):
        OK.append("Python %d.%d" % (v[0], v[1]))
    else:
        BAD.append("Python %d.%d，需要 3.8+" % (v[0], v[1]))
        TIP.append("装 Python 3.10 以上：https://www.python.org/downloads/")


def check_module(name, pip_name=None):
    try:
        m = __import__(name)
        OK.append("%s %s" % (name, getattr(m, "__version__", "")))
        return True
    except Exception:
        BAD.append("缺 %s" % name)
        TIP.append("pip install %s" % (pip_name or name))
        return False


def check_ffmpeg():
    cand = shutil.which("ffmpeg")
    if cand:
        OK.append("ffmpeg %s" % cand)
        return cand
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        OK.append("ffmpeg（imageio-ffmpeg 自带）%s" % p)
        return p
    except Exception:
        BAD.append("没有可用的 ffmpeg")
        TIP.append("pip install imageio-ffmpeg")
        return None


def check_font():
    cands = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
             "/System/Library/Fonts/PingFang.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
    for c in cands:
        if Path(c).exists():
            OK.append("中文字体 %s" % c)
            return c
    BAD.append("没找到中文字体")
    TIP.append("Windows 装微软雅黑；macOS 自带苹方；Linux: apt install fonts-noto-cjk")
    return None


def check_encode(ff):
    if not ff:
        return
    p = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    need = ["drawtext", "zoompan", "overlay"]
    miss = [f for f in need if f not in p.stdout]
    if miss:
        BAD.append("ffmpeg 缺滤镜：%s" % ", ".join(miss))
        TIP.append("换完整版 ffmpeg（不要用精简构建）")
    else:
        OK.append("ffmpeg 滤镜齐备（drawtext / zoompan / overlay）")


def main():
    print("life-story-video 环境自检\n")
    check_python()
    check_module("PIL", "pillow")
    check_module("numpy")
    ff = check_ffmpeg()
    check_encode(ff)
    check_font()

    for x in OK:
        print("  OK  " + x)
    for x in BAD:
        print("  X   " + x)
    for x in TIP:
        print("  修 " + x)

    print("\n结论：%s" % ("可以出片" if not BAD else "先把上面标 X 的补齐"))
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())

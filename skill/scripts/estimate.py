#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""成本估算：在动手生成之前，先把"要花多少钱"算清楚。

用法：
    python estimate.py <project.json>
    python estimate.py <project.json> --pricing pricing.json
    python estimate.py <project.json> --retry 1.6 --json

它统计：总时长、动态镜头条数与秒数、静帧张数、配音字数与秒数，
再按 pricing.json 里的单价算出估算成本，并给出对外报价建议。

注意：pricing.json 里的默认单价是**占位示例**，各平台、各账号、各活动价格差别很大，
务必按你自己的实际计费替换，否则算出来的数字没有意义。
"""
import argparse
import json
import sys
import wave
from pathlib import Path

DEFAULT_PRICING = {
    "_note": "单价仅为占位示例，请替换为你账号的真实价格（同一模型不同分辨率/时长单价不同）",
    "currency": "CNY",
    "image": {"model": "seedream-4.0", "per_image": 0.30, "unit": "张"},
    "video": {"model": "seedance-1.0-pro", "per_second": 0.60, "per_second_draft": 0.20, "unit": "秒"},
    "tts": {"model": "tts", "per_1k_chars": 0.30, "unit": "千字"},
    "lipsync": {"model": "wav2lip", "per_second": 0.05, "unit": "秒"},
}

# 约定：把 data/pricing.example.json 复制成 data/pricing.json 并改成真实单价，脚本会自动用它
AUTO_PRICING = Path(__file__).resolve().parent.parent / "data" / "pricing.json"


def load_pricing(path):
    if not path:
        if AUTO_PRICING.exists():
            path = AUTO_PRICING
            print("用 data/pricing.json 里的单价")
        else:
            print("没找到 data/pricing.json，用默认占位单价（把 data/pricing.example.json 复制成 pricing.json 再改）")
            return DEFAULT_PRICING
    p = Path(path)
    if not p.exists():
        print("找不到 pricing 文件：%s，改用默认占位单价" % p)
        return DEFAULT_PRICING
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    merged = json.loads(json.dumps(DEFAULT_PRICING))
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v
    return merged


def read_rental(root):
    """从项目 cloud.json 里读租机时价（元/小时）：lipsync.<provider>.cost.hourly 或顶层 rental.hourly。"""
    p = Path(root) / "cloud.json"
    if not p.exists():
        return None
    try:
        cfg = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    for kind in ("lipsync", "faceswap"):
        node = cfg.get(kind) or {}
        sub = node.get(node.get("provider") or "") or {}
        hourly = (sub.get("cost") or {}).get("hourly")
        if hourly:
            return float(hourly)
    hourly = (cfg.get("rental") or {}).get("hourly")
    return float(hourly) if hourly else None


def wav_seconds(p):
    try:
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0


def text_len(s):
    return len("".join((s or "").split()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--pricing", default=None)
    ap.add_argument("--retry", type=float, default=1.6,
                    help="重试系数：生成通常要试几次才对，默认 1.6（即按 60%% 额外开销算）")
    ap.add_argument("--draft", action="store_true", help="动态镜头按 draft（低分辨率）单价算")
    ap.add_argument("--rental", type=float, default=None,
                    help="租机单价（元/小时）。给了就按租机算对口型，不再用 pricing 的每秒单价")
    ap.add_argument("--minutes-per-clip", type=float, default=None,
                    help="租机时一个镜头（含排队、失败重试）平均耗时，默认读 cloud.json，没有就按 2.5 分钟")
    ap.add_argument("--faceswap", action="store_true", help="把换脸/锁脸也算进成本（按每镜 0.4 分钟估）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    price = load_pricing(args.pricing)
    rental_hourly = args.rental

    scenes = pj.get("scenes", [])
    n_photo = n_clip = n_card = 0
    clip_secs = 0.0
    nar_secs = 0.0
    nar_chars = 0
    dlg_secs = 0.0
    dlg_chars = 0
    dlg_lines = 0
    total = 0.0
    clip_list = []

    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        typ = sc.get("type", "photo")
        dur = float(sc.get("duration") or 0)
        if typ in ("title", "endcard"):
            n_card += 1
        elif typ == "clip":
            n_clip += 1
            clip_secs += dur
            clip_list.append((sid, dur))
        else:
            n_photo += 1

        nar = sc.get("narration")
        if nar:
            p = root / nar
            if p.exists():
                d = wav_seconds(p)
                nar_secs += d
                if not dur:
                    dur = d + 1.0
        nar_chars += text_len(sc.get("subtitle"))

        for line in sc.get("dialogue", []) or []:
            lp = root / (line.get("src") or "")
            d = wav_seconds(lp) if lp.exists() else 0.0
            dlg_secs += d
            dlg_chars += text_len(line.get("text"))
            dlg_lines += 1
            if not dur:
                dur += d + 0.45

        if not dur:
            dur = 4.0
        total += dur

    # 成本
    img_cost = n_photo * float(price["image"].get("per_image", 0)) * args.retry
    vkey = "per_second_draft" if args.draft else "per_second"
    vid_cost = clip_secs * float(price["video"].get(vkey, price["video"].get("per_second", 0))) * args.retry
    tts_cost = (nar_chars + dlg_chars) / 1000.0 * float(price["tts"].get("per_1k_chars", 0)) * args.retry
    lip_cost = 0.0
    if pj.get("lipsync_enabled"):
        lip_cost = (nar_secs + dlg_secs) * float(price["lipsync"].get("per_second", 0))

    # 租机模式：租来的 GPU 按小时计费，一个镜头花的是"机时"，不是"秒数×单价"
    rental = rental_hourly or read_rental(root)
    rental_hours = 0.0
    rental_cost = 0.0
    if rental and n_clip:
        mpc = args.minutes_per_clip or 2.5
        rental_hours = n_clip * mpc / 60.0
        if args.faceswap:
            rental_hours += n_photo * 0.4 / 60.0
        rental_cost = rental_hours * rental
        lip_cost = rental_cost

    subtotal = img_cost + vid_cost + tts_cost + lip_cost
    cur = price.get("currency", "CNY")

    result = {
        "project": pj.get("title") or pj_path.stem,
        "duration_sec": round(total, 2),
        "scenes": {"total": len(scenes), "photo": n_photo, "clip": n_clip, "card": n_card},
        "clip": {"count": n_clip, "seconds": round(clip_secs, 2), "list": clip_list},
        "narration": {"seconds": round(nar_secs, 2), "chars": nar_chars},
        "dialogue": {"lines": dlg_lines, "seconds": round(dlg_secs, 2), "chars": dlg_chars},
        "cost": {
            "currency": cur,
            "image": round(img_cost, 2),
            "video": round(vid_cost, 2),
            "tts": round(tts_cost, 2),
            "lipsync": round(lip_cost, 2),
            "rental_hours": round(rental_hours, 2) if rental else 0.0,
            "subtotal": round(subtotal, 2),
            "retry_factor": args.retry,
        },
        "quote": {"x2": round(subtotal * 2, 2), "x3": round(subtotal * 3, 2)},
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print("项目：%s" % result["project"])
    print("计划时长：%.1f 秒（%d 镜：%d 静帧 / %d 动态 / %d 卡片）"
          % (total, len(scenes), n_photo, n_clip, n_card))
    if clip_list:
        print("动态镜头：%d 条，共 %.1f 秒 —— %s"
              % (n_clip, clip_secs, ", ".join("%s %.1fs" % (a, b) for a, b in clip_list)))
    else:
        print("动态镜头：0 条  ← 全是静帧，按 SKILL.md 的硬规矩，成片会像幻灯片")
    print("配音：旁白 %.1fs / %d 字；对白 %d 句 %.1fs / %d 字"
          % (nar_secs, nar_chars, dlg_lines, dlg_secs, dlg_chars))
    print("")
    print("成本估算（%s，重试系数 %.1f）：" % (cur, args.retry))
    print("  静帧 %d 张 × %.2f  = %.2f" % (n_photo, float(price["image"].get("per_image", 0)), img_cost))
    print("  动态 %.1f 秒 × %.2f = %.2f" % (clip_secs, float(price["video"].get(vkey, 0)), vid_cost))
    print("  配音 %d 字          = %.2f" % (nar_chars + dlg_chars, tts_cost))
    if lip_cost:
        if rental:
            print("  对口型（租机 %.2f 元/时 × %.2f 机时） = %.2f"
                  % (rental, rental_hours, lip_cost))
            print("    切段跑完记得销毁实例：漏关一夜就是 %.2f 元"
                  % (rental * 12))
        else:
            print("  对口型             = %.2f" % lip_cost)
    print("  ------------------------------")
    print("  小计               = %.2f %s" % (subtotal, cur))
    print("")
    print("对外报价参考：成本 × 2 ≈ %.2f，成本 × 3 ≈ %.2f %s"
          % (subtotal * 2, subtotal * 3, cur))
    print("")
    print("提醒：pricing.json 里的默认单价是占位示例，务必换成你账号的真实价格再报价。")


if __name__ == "__main__":
    main()

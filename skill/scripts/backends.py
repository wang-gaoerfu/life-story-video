#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成后端选型：谁来画、谁来动、谁来配音、谁来对口型，以及这么选要花多少钱。

用法：
    python backends.py --list                          # 八类能力、全部后端一览
    python backends.py --cap video                     # 只看视频
    python backends.py --check                         # 本机哪些后端已配置（key / CLI / ffmpeg）
    python backends.py --route --cap video --seconds 30 --quality 3 --budget 25
    python backends.py --plan <项目目录>/project.json            # 逐镜分配 + 三档总价
    python backends.py --plan <项目目录>/project.json --resolution 1080p --tier best
    python backends.py --plan <项目目录>/project.json --write    # 存到 output/后端方案.md

它只做两件事：**按质档与预算筛出候选**，**按项目算清每档要花多少**。
不调用任何接口，不花钱，纯本地计算。
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "backends.json"
DEFAULT_RETRY = 1.6
RES_ORDER = ["480p", "720p", "1080p", "4k"]

CAP_CN = {
    "image": "静帧生成",
    "video": "动态片段",
    "photo_motion": "照片微动",
    "tts": "配音合成",
    "music": "背景音乐",
    "lipsync": "对口型",
    "restore": "老照片修复",
    "upscale": "超分放大",
}


def load(path=None):
    p = Path(path) if path else DATA
    if not p.exists():
        sys.exit("找不到 %s" % p)
    return json.loads(p.read_text(encoding="utf-8-sig"))


def unit_price(be, resolution="720p", with_audio=False):
    """返回 (单价, 计价单位, 说明)；算不出数字的返回 (None, unit, note)。"""
    pr = be.get("price") or {}
    unit = pr.get("unit")
    if unit == "per_second":
        tiers = pr.get("tiers") or {}
        table = pr.get("with_audio") if with_audio and pr.get("with_audio") else tiers
        if resolution in table and table.get(resolution) is not None:
            return float(table[resolution]), "元/秒", ""
        # 没有该档位就往下找一档，并在说明里标出来
        for r in reversed(RES_ORDER[: RES_ORDER.index(resolution)] if resolution in RES_ORDER else RES_ORDER):
            if table.get(r) is not None:
                return float(table[r]), "元/秒", "无 %s 档，按 %s 计" % (resolution, r)
        return None, "元/秒", pr.get("note") or "该档位无公开价"
    if unit in ("per_image", "per_1k_chars") and pr.get("value") is not None:
        return float(pr["value"]), ("元/张" if unit == "per_image" else "元/千字"), ""
    return None, unit or "?", pr.get("note") or "按额度/会员折算"


def cost_of(be, seconds=0, images=0, chars=0, resolution="720p", with_audio=False, retry=DEFAULT_RETRY):
    price, unit_cn, note = unit_price(be, resolution, with_audio)
    if price is None:
        return None, note
    if unit_cn == "元/秒":
        raw = seconds * price
    elif unit_cn == "元/张":
        raw = images * price
    elif unit_cn == "元/千字":
        raw = chars / 1000.0 * price
    else:
        return None, note
    return round(raw * retry, 2), note


def resolve(resolution, be):
    """把用户想要的档位落到这个后端真有的档位上。"""
    pr = (be.get("price") or {}).get("tiers") or {}
    if not pr:
        return resolution
    if pr.get(resolution) is not None:
        return resolution
    idx = RES_ORDER.index(resolution) if resolution in RES_ORDER else 1
    for r in reversed(RES_ORDER[:idx]):
        if pr.get(r) is not None:
            return r
    for r in RES_ORDER[idx + 1:]:
        if pr.get(r) is not None:
            return r
    return resolution


def route(cap, seconds=0, images=0, chars=0, min_quality=1, resolution="720p",
          budget=None, with_audio=False, retry=DEFAULT_RETRY, data=None, exclude_adapters=()):
    data = data or load()
    items = (data.get("caps") or {}).get(cap) or []
    rows, skipped = [], []
    for be in items:
        if int(be.get("quality", 0)) < min_quality:
            skipped.append((be["name"], "质量档 %s < 要求 %s" % (be.get("quality"), min_quality)))
            continue
        if be.get("adapter") in exclude_adapters:
            skipped.append((be["name"], "不负责生成（%s）" % be.get("adapter")))
            continue
        res = resolve(resolution, be)
        c, note = cost_of(be, seconds, images, chars, res, with_audio, retry)
        if c is None:
            skipped.append((be["name"], note))
            continue
        if budget is not None and c > budget:
            skipped.append((be["name"], "超出预算 %.2f > %.2f" % (c, budget)))
            continue
        rows.append({
            "id": be["id"], "name": be["name"], "vendor": be.get("vendor", ""),
            "quality": int(be.get("quality", 0)), "access": be.get("access", ""),
            "resolution": res, "cost": c, "note": note,
            "strengths": be.get("strengths", [])[:2], "limits": be.get("limits", [])[:2],
            "source": be.get("source", ""),
        })
    rows.sort(key=lambda r: (r["cost"], -r["quality"]))
    return rows, skipped


def quota_items(cap, min_quality=1, data=None):
    """算不出单价的（会员额度、租机、买断、免费网页）：单独列，不要悄悄丢掉。"""
    data = data or load()
    out = []
    for be in (data.get("caps") or {}).get(cap) or []:
        if int(be.get("quality", 0)) < min_quality:
            continue
        price, unit_cn, note = unit_price(be)
        if price is None:
            out.append((be["name"], fmt_access(be.get("access", "")), note or unit_cn))
    return out


def fmt_access(a):
    return {"local": "本机", "api": "API", "cli": "CLI", "web": "网页", "agent": "Agent"}.get(a, a)


def print_table(cap, rows, skipped, args):
    name = CAP_CN.get(cap, cap)
    print("")
    print("== %s（%s）==" % (name, cap))
    if not rows and not quota_items(cap, args.quality):
        print("  没有符合条件的后端。放宽 --quality 或提高 --budget。")
    else:
        print("  %-22s %-6s %-5s %-8s %-9s %s" % ("后端", "质档", "接入", "档位", "估算", "一两句"))
        for r in rows:
            head = "  %-22s %-6s %-5s %-8s %-9s" % (
                r["name"][:20], r["quality"], fmt_access(r["access"]), r["resolution"],
                "%.2f 元" % r["cost"])
            tail = (r["strengths"][0] if r["strengths"] else "") + (
                "；" + r["limits"][0] if r["limits"] else "")
            print(head + " " + tail)
    if skipped and args.verbose:
        print("  未入选：")
        for n, why in skipped:
            print("    - %s：%s" % (n, why))
    quota = quota_items(cap, args.quality)
    if quota:
        print("  按额度/自备（算不出单秒单价）：")
        for n, acc, note in quota:
            print("    - %s（%s）%s" % (n, acc, note))
    if rows:
        best = rows[0]
        print("  最省：%s，%.2f 元（重试系数 %.1f 已计入）" % (best["name"], best["cost"], args.retry))
        print("  价格出处：%s" % best["source"])


def find_backend(data, bid):
    for items in (data.get("caps") or {}).values():
        for be in items:
            if be.get("id") == bid:
                return be
    return None


def plan(pj_path, args):
    root = Path(pj_path).resolve().parent
    pj = json.loads(Path(pj_path).read_text(encoding="utf-8-sig"))
    scenes = pj.get("scenes", [])
    n_photo = n_gen = n_clip = 0
    clip_secs = 0.0
    chars = 0
    for i, sc in enumerate(scenes, 1):
        t = sc.get("type", "photo")
        dur = float(sc.get("duration") or 0)
        if t == "clip":
            n_clip += 1
            clip_secs += dur or 5.0
        elif t in ("title", "endcard"):
            pass
        elif sc.get("source") == "gen" or t == "gen":
            n_gen += 1
        else:
            n_photo += 1
        chars += len("".join((sc.get("subtitle") or "").split()))
        for line in sc.get("dialogue") or []:
            chars += len("".join((line.get("text") or "").split()))

    tiers = [
        ("最省（试拍/内部看）", 2, "只能验证构图与运动方向，不能交片"),
        ("平衡（默认，可交片）", 3, "720p 竖屏成片可用，特写偶有瑕疵"),
        ("最好（大屏/重要客户）", 4, "现场放映或送客户这一档"),
    ]
    if args.tier:
        key = {"cheap": 0, "balanced": 1, "best": 2}[args.tier]
        tiers = [tiers[key]]

    # 已经定死后端的镜（scenes[].backend）不再参与比价：这一镜用了谁，就按谁算
    data = load(args.data)
    locked, bad_locked, free_secs = [], [], clip_secs
    for i, sc in enumerate(scenes, 1):
        if sc.get("type") != "clip":
            continue
        bid = sc.get("backend")
        if not bid:
            continue
        sid = sc.get("id") or "s%02d" % i
        dur = float(sc.get("duration") or 5.0)
        be = find_backend(data, bid)
        if not be:
            bad_locked.append((sid, bid))
            continue
        free_secs -= dur
        locked.append((sid, be, dur))
    if bad_locked:
        for sid, bid in bad_locked:
            print("提醒：%s 写的后端 %s 不在 backends.json 里，按未锁处理" % (sid, bid))

    out = []
    for label, q, note in tiers:
        vrows, _ = route("video", seconds=max(free_secs, 0), min_quality=q,
                         resolution=args.resolution, with_audio=args.with_audio,
                         retry=args.retry, data=data)
        irows, _ = route("image", images=n_gen, min_quality=q, retry=args.retry,
                         exclude_adapters=("photo",), data=data)
        # 试拍档：先用最低质档跑一遍，再按平衡档正式出（这一步很多人省掉，结果整条重来）
        v = vrows[0] if (vrows and free_secs > 0) else None
        im = irows[0] if irows else None
        locked_cost = 0.0
        for sid, be, dur in locked:
            c, _ = cost_of(be, seconds=dur, resolution=resolve(args.resolution, be),
                           with_audio=args.with_audio, retry=args.retry)
            locked_cost += c or 0.0
        total = (v["cost"] if v else 0) + (im["cost"] if im else 0) + locked_cost
        out.append({"tier": label, "min_quality": q, "note": note,
                    "video": v, "image": im, "locked_cost": round(locked_cost, 2),
                    "total": round(total, 2)})

    print("")
    print("项目：%s" % (pj.get("title") or Path(pj_path).stem))
    print("素材：%d 镜（真实照片 %d / 需生成静帧 %d / 动态 %d，共 %.1f 秒）；配音 %d 字"
          % (len(scenes), n_photo, n_gen, n_clip, clip_secs, chars))
    print("")
    print("  %-22s %-24s %-24s %s" % ("档位", "动态后端（未锁的镜）", "静帧后端", "估算合计"))
    for o in out:
        vn = "%s（%.2f）" % (o["video"]["name"], o["video"]["cost"]) if o["video"] else "—"
        inm = "%s（%.2f）" % (o["image"]["name"], o["image"]["cost"]) if o["image"] else "—"
        if n_gen == 0:
            inm = "—（无需生成）"
        print("  %-22s %-24s %-24s %.2f 元" % (o["tier"], vn[:24], inm[:24], o["total"]))
    if locked:
        print("")
        print("  已定后端的镜（不参与比价，按各自单价算）：")
        for sid, be, dur in locked:
            print("    - %s → %s，%.1fs" % (sid, be["name"], dur))
        print("    合计 %.2f 元" % out[-1]["locked_cost"])
    print("")
    for o in out:
        print("  · %s：%s" % (o["tier"], o["note"]))
    if len(out) > 1 and out[0]["total"] > 0:
        save = out[-1]["total"] - out[0]["total"]
        if save > 0:
            print("  · 从最贵档换到最省档，省 %.2f 元（%.0f%%）；代价是清晰度与稳定性。"
                  % (save, save / out[-1]["total"] * 100))
    if n_clip == 0:
        print("  · 没有动态镜头：按硬规矩成片会像幻灯片，先回去补 2–5 个情绪高点。")
    if chars and not args.with_audio:
        print("  · 以上不含配音；配音按字数另算（%d 字）。" % chars)

    if args.write:
        outdir = root / "output"
        outdir.mkdir(exist_ok=True)
        lines = ["# 后端方案", "", "| 档位 | 动态后端 | 静帧后端 | 估算合计 |", "|---|---|---|---|"]
        for o in out:
            vn = "%s（%.2f）" % (o["video"]["name"], o["video"]["cost"]) if o["video"] else "—"
            inm = "%s（%.2f）" % (o["image"]["name"], o["image"]["cost"]) if o["image"] else "—"
            lines.append("| %s | %s | %s | %.2f 元 |" % (o["tier"], vn, inm, o["total"]))
        lines += ["", "重试系数 %.1f；分辨率 %s；价格随账号与活动浮动，报价前用真实账单核。" % (args.retry, args.resolution)]
        (outdir / "后端方案.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("")
        print("已写入 %s" % (outdir / "后端方案.md"))

    return out


ENV_HINTS = [
    ("LIBTV_ACCESS_KEY", "LibTV（画布 / CLI / Plugin）"),
    ("ARK_API_KEY", "火山方舟（Seedream / Seedance）"),
    ("KLING_ACCESS_KEY", "可灵"),
    ("MINIMAX_API_KEY", "海螺"),
    ("VIDU_API_KEY", "Vidu"),
    ("REPLICATE_API_TOKEN", "Replicate"),
    ("FAL_KEY", "fal.ai"),
]


def check(data):
    print("")
    print("== 本机可用性自检 ==")
    for env, name in ENV_HINTS:
        print("  %-22s %s" % (name, "已配置" if os.environ.get(env) else "未配置  (%s)" % env))
    for cmd in ("libtv", "ffmpeg", "python"):
        p = shutil.which(cmd)
        print("  %-22s %s" % ("命令 " + cmd, p or "未找到"))
    print("")
    print("  未配置不等于不能做：没有 API 就走网页（网页档在表里标 access=web），")
    print("  没有本机模型就走租机（cloud.py），两条都不通才考虑换方案。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--cap", default=None, choices=list(CAP_CN.keys()))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--route", action="store_true")
    ap.add_argument("--plan", default=None, help="project.json 路径")
    ap.add_argument("--seconds", type=float, default=0)
    ap.add_argument("--images", type=int, default=0)
    ap.add_argument("--chars", type=int, default=0)
    ap.add_argument("--quality", type=int, default=1)
    ap.add_argument("--resolution", default="720p", choices=RES_ORDER)
    ap.add_argument("--budget", type=float, default=None)
    ap.add_argument("--with-audio", action="store_true", help="用带音轨的档位比价")
    ap.add_argument("--retry", type=float, default=DEFAULT_RETRY)
    ap.add_argument("--tier", default=None, choices=["cheap", "balanced", "best"])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    data = load(args.data)

    if args.check:
        check(data)
        return

    if args.plan:
        out = plan(args.plan, args)
        if args.json:
            print(json.dumps({"plan": out}, ensure_ascii=False, indent=2))
        return

    if args.list:
        for cap in CAP_CN:
            rows, skipped = route(cap, seconds=args.seconds or 5, images=args.images or 1,
                                  chars=args.chars or 100, min_quality=1,
                                  resolution=args.resolution, retry=args.retry, data=data)
            print_table(cap, rows, skipped, args)
        print("")
        print("说明：估算按 %s 档、重试系数 %.1f；额度制（会员/租机）的条目算不出单价，只在表里列出。" % (args.resolution, args.retry))
        return

    if args.cap:
        rows, skipped = route(args.cap, args.seconds, args.images, args.chars,
                              args.quality, args.resolution, args.budget,
                              args.with_audio, args.retry, data)
        print_table(args.cap, rows, skipped, args)
        if args.json:
            print(json.dumps({"cap": args.cap, "rows": rows}, ensure_ascii=False, indent=2))
        return

    ap.print_help()


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""报价单生成：从 data/packages.json 出一份可以直接发给客户的 Markdown。

用法：
    python quote.py --list                                   # 看四档与全部增项
    python quote.py --tier standard --title "父亲的六十年" --client "王女士"
    python quote.py --tier family --addon restore=10 --addon photobook=1 --out quote.md
    python quote.py --tier standard --addon rush --family 2   # 加急 + 家族第二单 9 折
    python quote.py --tier memorial --json                    # 给程序用

设计原则：
    1. 价格只从 packages.json 读，脚本里不写死数字——改价改一处。
    2. 报价单必须自带"不含项 / 改稿 / 付款 / 合规"四段，避免口头承诺。
    3. 低于底线价会警告，但不会替你改价——生意是你的。
"""
import argparse
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "packages.json"

EXCLUDES = [
    "上门拍摄（传承版除外），需要现场素材按增项计",
    "商业音乐授权费（使用平台曲库或自制音乐）",
    "加急、异地差旅、二次成片（换主角/换主题按新单计）",
    "任何效果承诺与疗效承诺",
]

COMPLIANCE = [
    "成片含 AI 生成/修复画面时，交付书面告知；公开发布按《人工智能生成合成内容标识办法》标识。",
    "涉及换脸、拟声、口型同步的，另行签署深度合成单独同意书。",
    "涉及已故亲人的，由近亲属共同确认；不做逝者“复活式”换脸与拟声。",
    "素材仅用于本项目，项目结束 24 个月后删除原始素材（成片与授权文件除外）。",
]


def load():
    return json.loads(DATA.read_text(encoding="utf-8-sig"))


def find_tier(data, tid):
    for t in data["tiers"]:
        if t["id"] == tid:
            return t
    return None


def find_addon(data, aid):
    for a in data["addons"]:
        if a["id"] == aid:
            return a
    return None


def money(x):
    return ("%.0f" % x) if abs(x - round(x)) < 0.01 else ("%.2f" % x)


def build(data, tier, addons, discount, family_order, title, client):
    base = float(tier["price"])
    rows = []
    total = base
    for aid, qty in addons:
        a = find_addon(data, aid)
        if not a:
            raise SystemExit("没有这个增项：%s（用 --list 看）" % aid)
        if a.get("percent") is not None:
            amt = base * float(a["percent"]) / 100.0
            rows.append((a["name"], "按套餐价 %d%%" % a["percent"], amt))
        elif a.get("tier_percent") is not None:
            amt = base * float(a["tier_percent"]) / 100.0
            rows.append((a["name"], "按套餐价 %d%%" % a["tier_percent"], amt))
        else:
            amt = float(a["price"]) * qty
            rows.append((a["name"], "%s 元 × %g %s" % (money(a["price"]), qty, a.get("unit", "")), amt))
        total += amt

    if family_order:
        rate = data["policy"]["family_discount"]["second" if family_order == 2 else "third"]
        total *= rate
        rows.append(("家族第 %d 单优惠" % family_order, "× %.2f" % rate, -(total / rate) * (1 - rate)))

    if discount and discount < 1:
        before = total
        total *= discount
        rows.append(("整体折扣", "× %.2f" % discount, -(before - total)))

    policy = data["policy"]
    deposit_rate = policy["deposit_large"] if total >= policy["deposit_large_threshold"] else policy["deposit"]
    deposit = total * deposit_rate

    return {
        "title": title or "（片名待定）",
        "client": client or "（客户称呼待填）",
        "tier": tier,
        "rows": rows,
        "base": base,
        "total": round(total, 2),
        "deposit": round(deposit, 2),
        "balance": round(total - deposit, 2),
        "deposit_rate": deposit_rate,
        "floor": policy["floor_price"],
        "under_floor": total < policy["floor_price"],
    }


def render_md(q, data):
    t = q["tier"]
    L = []
    L.append("# 报价单｜%s" % q["title"])
    L.append("")
    L.append("客户：%s　　报价日期：____年__月__日　　有效期：15 天" % q["client"])
    L.append("")
    L.append("## 一、方案")
    L.append("")
    L.append("| 项目 | 内容 |")
    L.append("|---|---|")
    L.append("| 套餐 | **%s** |" % t["name"])
    L.append("| 成片时长 | %s |" % t["duration"])
    L.append("| 镜头数 | %s |" % t["scenes"])
    L.append("| 采访 | %s |" % t["interviews"])
    L.append("| 照片处理 | %s |" % t["photos"])
    L.append("| 动态镜头 | %s |" % t["motion"])
    L.append("| 配音 | %s |" % t["voice"])
    L.append("| 改稿 | %s |" % t["revisions"])
    L.append("| 周期 | %s（素材齐备、简报确认次日起算） |" % t["days"])
    L.append("| 适合 | %s |" % t["fit"])
    L.append("")
    L.append("## 二、交付物")
    L.append("")
    for d in t["deliverables"]:
        L.append("- %s" % d)
    L.append("- 交付说明（含 AI 生成说明与授权范围）")
    L.append("")
    L.append("## 三、费用")
    L.append("")
    L.append("| 项目 | 说明 | 金额（元） |")
    L.append("|---|---|---|")
    L.append("| %s 套餐 | — | %s |" % (t["name"], money(q["base"])))
    for name, note, amt in q["rows"]:
        L.append("| %s | %s | %s%s |" % (name, note, "-" if amt < 0 else "", money(abs(amt))))
    L.append("| **合计** | | **%s** |" % money(q["total"]))
    L.append("")
    L.append("付款：签约付 **%s 元（%d%%）**，验收后 7 日内付 **%s 元**。"
             % (money(q["deposit"]), round(q["deposit_rate"] * 100), money(q["balance"])))
    L.append("")
    if q["under_floor"]:
        L.append("> ⚠️ 合计低于单人单条底线价 %s 元。这个价做下来会亏工时，也会把市场价打坏，建议降档而不是降价。"
                 % money(q["floor"]))
        L.append("")
    L.append("## 四、不含项")
    L.append("")
    for e in EXCLUDES:
        L.append("- %s" % e)
    L.append("")
    L.append("## 五、改稿与验收")
    L.append("")
    L.append("套餐含 %s。超出按 300 元/轮；结构性重做（换主题、换主角）按新单 50%% 计。" % t["revisions"])
    L.append("交付后 7 日内提出书面意见，逾期视为验收；验收标准以本单《交付物》为准。")
    L.append("")
    L.append("## 六、合规与隐私")
    L.append("")
    for c in COMPLIANCE:
        L.append("- %s" % c)
    L.append("")
    L.append("## 七、下一步")
    L.append("")
    L.append("1. 确认套餐与交付物，签合同、付定金；")
    L.append("2. 收素材（照片原图、录音、年表），约第一次采访；")
    L.append("3. 故事线与分镜确认后再进入制作——这一步之前改，几乎零成本。")
    L.append("")
    L.append("---")
    L.append("")
    L.append("*本报价依据 `skill/data/packages.json` 生成；如与合同不一致，以合同为准。*")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="从 packages.json 生成报价单")
    ap.add_argument("--tier", default="standard", help="memorial / standard / family / legacy")
    ap.add_argument("--addon", action="append", default=[],
                    help="增项，形如 restore=10、photobook=1、rush（百分比类不写数量）")
    ap.add_argument("--discount", type=float, default=None, help="整体折扣，如 0.9")
    ap.add_argument("--family", type=int, default=None, choices=[2, 3], help="家族第 2/3 单折扣")
    ap.add_argument("--title", default=None)
    ap.add_argument("--client", default=None)
    ap.add_argument("--out", default=None, help="写入 md 文件")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    data = load()

    if args.list:
        print("套餐：")
        for t in data["tiers"]:
            print("  %-9s %-5s %6s 元  %s  %s" % (t["id"], t["name"], t["price"], t["duration"], t["fit"]))
        print("\n增项：")
        for a in data["addons"]:
            price = a.get("price")
            note = ("%d%% 套餐价" % a["percent"]) if a.get("percent") is not None else \
                   ("%d%% 套餐价" % a["tier_percent"]) if a.get("tier_percent") is not None else \
                   ("%s 元/%s" % (money(price), a.get("unit", "")))
            print("  %-14s %-22s %s" % (a["id"], a["name"], note))
        print("\nB 端：")
        for b in data["b2b"]:
            print("  %-16s %-20s %s 元/%s" % (b["id"], b["name"], money(b["price"]), b["unit"]))
        return 0

    tier = find_tier(data, args.tier)
    if not tier:
        raise SystemExit("没有这个套餐：%s（用 --list 看）" % args.tier)

    addons = []
    for raw in args.addon:
        if "=" in raw:
            k, v = raw.split("=", 1)
            addons.append((k.strip(), float(v)))
        else:
            addons.append((raw.strip(), 1))

    q = build(data, tier, addons, args.discount, args.family, args.title, args.client)

    if args.json:
        print(json.dumps(q, ensure_ascii=False, indent=2, default=str))
        return 0

    md = render_md(q, data)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print("已写入 %s（合计 %s 元，定金 %s 元）" % (args.out, money(q["total"]), money(q["deposit"])))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

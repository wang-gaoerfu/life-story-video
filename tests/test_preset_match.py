#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""配方 / 地域 / 性格匹配的回归测试。

用法：
    python tests/test_preset_match.py            # 跑全部用例
    python tests/test_preset_match.py -v         # 打印每条命中的关键词
    python tests/test_preset_match.py 渔民        # 只跑名字里含"渔民"的

它只依赖标准库；不需要装任何东西，也不会调用生成接口。
加用例：编辑 tests/preset_cases.json，字段 name / text / expect（列表，按优先级）/ region / persona。

为什么要有这个：配方匹配错一次，后面提示词、配色、音乐全错，返工成本最高。
改 data/style-presets.json 的 tags 或 brief.py 的权重后，先跑这个。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skill" / "scripts"))

import brief  # noqa: E402

CASES = ROOT / "tests" / "preset_cases.json"
MOD_CASES = ROOT / "tests" / "modifier_cases.json"


def run_modifiers(verbose, keys):
    """地域 / 性格两层的单独回归。"""
    if not MOD_CASES.exists():
        return []
    cases = json.loads(MOD_CASES.read_text(encoding="utf-8"))
    fails = []
    for c in cases:
        if keys and not any(k in c["name"] for k in keys):
            continue
        reg, rh = brief.suggest_region(c["text"])
        pk, ph = brief.suggest_persona(c["text"])
        ok_reg = c.get("region", "any") in ("any", reg)
        ok_pk = c.get("persona", "any") in ("any", pk)
        if not (ok_reg and ok_pk):
            fails.append(c["name"])
        mark = "OK  " if (ok_reg and ok_pk) else "FAIL"
        print("%s %-14s → region=%-12s persona=%-9s %s"
              % (mark, c["name"], reg, pk, ("/".join(rh + ph))[:28]))
    return fails


def main():
    verbose = "-v" in sys.argv
    keys = [a for a in sys.argv[1:] if not a.startswith("-")]
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    presets = brief.load_presets()
    fails = []

    for c in cases:
        if keys and not any(k in c["name"] for k in keys):
            continue
        ranked = brief.rank_presets(c["text"], presets)
        top = ranked[0][2]["id"]
        score, hits = ranked[0][0], ranked[0][1]
        ok = top in c["expect"]
        reg, rhits = brief.suggest_region(c["text"])
        pk, phits = brief.suggest_persona(c["text"])
        ok_reg = c.get("region", "any") in ("any", reg)
        ok_pk = c.get("persona", "any") in ("any", pk)
        if not (ok and ok_reg and ok_pk):
            fails.append(c["name"])
        mark = "OK  " if (ok and ok_reg and ok_pk) else "FAIL"
        print("%s %-14s → %-18s %5.2f  %s" % (mark, c["name"], top, score, "/".join(hits[:4])))
        if verbose or not ok:
            print("      期望：%s" % " 或 ".join(c["expect"]))
            print("      亚军：%s" % "  ".join("%s(%.1f)" % (p["id"], s) for s, _, p in ranked[1:4]))
            print("      地域：%s（期望 %s）  性格：%s（期望 %s）"
                  % (reg, c.get("region", "any"), pk, c.get("persona", "any")))

    total = len([c for c in cases if not keys or any(k in c["name"] for k in keys)])
    print("\n配方：%d 条用例，失败 %d 条" % (total, len(fails)))
    mod_fails = run_modifiers(verbose, keys)
    if mod_fails:
        fails += mod_fails
    if fails:
        print("失败：" + "、".join(fails))
        print("怎么修：多半是 data/style-presets.json 里缺这个行当的词，补 tags（别只补一个词，补 3-5 个同义说法）；"
              "改完再跑一遍。别为了让某条过而把别的配方 tags 搞乱。")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

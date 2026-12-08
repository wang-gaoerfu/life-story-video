#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""离线回归：后端比价与逐镜分配。

    python tests/test_backends.py

不需要任何 key、不联网、不花钱。改 data/backends.json 的价目后必须重跑。
"""
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("backends", ROOT / "skill" / "scripts" / "backends.py")
be = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(be)

DATA = be.load()
PASS = []
FAIL = []


def ok(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else "  <- " + str(detail)))


def ids(rows):
    return [r["id"] for r in rows]


def main():
    print("== 比价 ==")
    rows, _ = be.route("video", seconds=30, min_quality=3, resolution="720p", data=DATA)
    ok("视频平衡档有候选", bool(rows), rows)
    ok("按单价升序", [r["cost"] for r in rows] == sorted(r["cost"] for r in rows), [r["cost"] for r in rows])
    ok("平衡档最省是可灵 v3", rows and rows[0]["id"] == "kling-v3", ids(rows))
    ok("草稿档被质量过滤掉", "seedance-2-mini" not in ids(rows), ids(rows))
    ok("30 秒 720p 可灵 v3 = 28.8 元", rows and abs(rows[0]["cost"] - 28.8) < 0.01, rows and rows[0]["cost"])

    rows2, _ = be.route("video", seconds=30, min_quality=1, resolution="720p", data=DATA)
    ok("不限质档时最省是 mini", rows2 and rows2[0]["id"] == "seedance-2-mini", ids(rows2))
    ok("mini 30 秒 720p = 24 元", rows2 and abs(rows2[0]["cost"] - 24.0) < 0.01, rows2 and rows2[0]["cost"])

    rows3, _ = be.route("video", seconds=30, min_quality=1, resolution="480p", data=DATA)
    ok("480p 单价更低", rows3 and rows3[0]["cost"] < rows2[0]["cost"], (rows3[0]["cost"], rows2[0]["cost"]))

    rows4, skipped4 = be.route("video", seconds=30, min_quality=4, resolution="1080p", data=DATA)
    ok("1080p 只留支持该档的", all(r["resolution"] == "1080p" for r in rows4), [(r["id"], r["resolution"]) for r in rows4])
    ok("不支持 1080p 的被记入未入选", any("Fast" in n or "Mini" in n for n, _ in skipped4), skipped4)
    ok("1080p 最省是可灵 v3", rows4 and rows4[0]["id"] == "kling-v3", ids(rows4))
    ok("1080p 可灵 v3 = 38.4 元", rows4 and abs(rows4[0]["cost"] - 30 * 0.8 * 1.6) < 0.01, rows4 and rows4[0]["cost"])

    rows5, _ = be.route("video", seconds=30, min_quality=3, resolution="720p", budget=25, data=DATA)
    ok("预算过滤生效", all(r["cost"] <= 25 for r in rows5), [(r["id"], r["cost"]) for r in rows5])

    rows6, _ = be.route("video", seconds=30, min_quality=5, with_audio=True, data=DATA)
    kling = next(x for x in DATA["caps"]["video"] if x["id"] == "kling-v3")
    c_silent, _ = be.cost_of(kling, seconds=30, retry=1.6)
    c_audio, _ = be.cost_of(kling, seconds=30, with_audio=True, retry=1.6)
    ok("有声档比无声贵", c_audio > c_silent, (c_silent, c_audio))

    print("== 其他能力 ==")
    lite = next(x for x in DATA["caps"]["image"] if x["id"] == "seedream-5-lite")
    c_lite, _ = be.cost_of(lite, images=10, retry=1.6)
    ok("静帧按张计价", abs(c_lite - 10 * 0.22 * 1.6) < 0.01, c_lite)
    irows, _ = be.route("image", images=10, min_quality=3, data=DATA)
    ok("静帧有 0 元选项（真实照片）", any(r["cost"] == 0 for r in irows), ids(irows))
    irows2, skipped2 = be.route("image", images=10, min_quality=3, data=DATA,
                                exclude_adapters=("photo",))
    ok("排除真实照片后最省是 Lite", irows2 and irows2[0]["id"] == "seedream-5-lite", ids(irows2))
    ok("真实照片被记入未入选", any("真实照片" in n for n, _ in skipped2), skipped2)

    trows, _ = be.route("tts", chars=1000, min_quality=1, data=DATA)
    ok("配音无公开单价时不硬算", trows == [], trows)
    ok("配音额度制条目照样列出", bool(be.quota_items("tts")), be.quota_items("tts"))

    lrows, _ = be.route("lipsync", seconds=10, min_quality=1, data=DATA)
    ok("对口型额度制条目照样列出", bool(be.quota_items("lipsync")), be.quota_items("lipsync"))
    ok("对口型不硬编单价", lrows == [], lrows)

    print("== 逐镜分配 ==")
    pj = {
        "title": "测试片",
        "scenes": [
            {"id": "s01", "type": "title", "duration": 3, "subtitle": "片头"},
            {"id": "s02", "type": "photo", "src": "photos/a.jpg", "duration": 5, "subtitle": "照片一"},
            {"id": "s03", "type": "gen", "duration": 5, "subtitle": "生成一"},
            {"id": "s04", "type": "gen", "duration": 5, "subtitle": "生成二"},
            {"id": "s05", "type": "clip", "duration": 6, "subtitle": "动态一"},
            {"id": "s06", "type": "clip", "duration": 4, "subtitle": "动态二"},
            {"id": "s07", "type": "endcard", "duration": 4, "subtitle": "结尾"},
        ],
    }
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "project.json"
        p.write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")

        class A:
            resolution = "720p"
            tier = None
            with_audio = False
            retry = 1.6
            write = False
            data = None

        out = be.plan(str(p), A())
        ok("三档都出", len(out) == 3, len(out))
        ok("三档金额递增或持平", out[0]["total"] <= out[1]["total"] <= out[2]["total"],
           [o["total"] for o in out])
        ok("最省档用草稿后端", out[0]["video"] and out[0]["video"]["quality"] <= 2, out[0]["video"])
        ok("平衡档用可灵 v3", out[1]["video"] and out[1]["video"]["id"] == "kling-v3", out[1]["video"])
        ok("10 秒动态 720p = 9.6 元", abs(out[1]["video"]["cost"] - 10 * 0.6 * 1.6) < 0.01,
           out[1]["video"]["cost"])
        ok("静帧只算 2 张生成", abs(out[1]["image"]["cost"] - 2 * 0.22 * 1.6) < 0.01,
           out[1]["image"]["cost"])

        A.tier = "best"
        A.resolution = "1080p"
        out2 = be.plan(str(p), A())
        ok("best 档只出一条", len(out2) == 1, len(out2))
        ok("best 1080p 单价不低于平衡档", out2[0]["video"]["cost"] >= out[1]["video"]["cost"],
           (out2, out))

        # 混用多后端：一镜已定死用可灵 4.0，其余镜仍参与比价
        pj2 = {
            "title": "混用测试",
            "scenes": [
                {"id": "s01", "type": "clip", "duration": 6, "backend": "kling-4", "subtitle": "锁定镜"},
                {"id": "s02", "type": "clip", "duration": 4, "subtitle": "自由镜"},
                {"id": "s03", "type": "clip", "duration": 5, "backend": "no-such-backend", "subtitle": "写错的"},
            ],
        }
        p2 = Path(d) / "p2.json"
        p2.write_text(json.dumps(pj2, ensure_ascii=False), encoding="utf-8")
        A.tier = None
        A.resolution = "720p"
        out3 = be.plan(str(p2), A())
        ok("锁定镜按自己的单价算", abs(out3[1]["locked_cost"] - 6 * 1.0 * 1.6) < 0.01,
           out3[1]["locked_cost"])
        ok("写错的后端不中断", out3[1]["total"] > out3[1]["locked_cost"], out3[1])
        ok("自由镜用平衡档最便宜的", out3[1]["video"] and out3[1]["video"]["id"] == "kling-v3",
           out3[1]["video"])
        ok("自由镜只算未锁的秒数", abs(out3[1]["video"]["cost"] - 9 * 0.6 * 1.6) < 0.01,
           out3[1]["video"]["cost"])

    print("")
    print("%d 通过 / %d 失败" % (len(PASS), len(FAIL)))
    if FAIL:
        print("失败项：" + "，".join(FAIL))
        raise SystemExit(1)


if __name__ == "__main__":
    main()

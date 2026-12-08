#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""确认闸门：简报 / 故事线 / 分镜图 / 分镜片段，四道关一关不过就不许往下走。

用法：
    python checkpoint.py <project.json>                  # 看状态
    python checkpoint.py <project.json> --pass story --note "第3镜时间改成1987"
    python checkpoint.py <project.json> --reset story
    python checkpoint.py <project.json> --require images  # 未通过则退出码 1

状态写在 project.json 的 gates 字段里，跟着项目走，不另外藏状态文件。

    "gates": {
      "story":  {"status": "passed", "at": "2026-12-08 21:10", "note": "..."},
      "images": {"status": "pending"},
      "clips":  {"status": "pending"}
    }
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

GATES = [
    ("brief", "创作简报（风格/结构/色彩/音乐）", "素材盘点 + 十一件事谈清楚：场合、基调、结构、视角、色彩、音乐、节奏、母题、气质、地域、性格"),
    ("story", "故事线与分镜脚本", "看完故事线、时间点、每镜画面和台词，确认事实与情绪走向"),
    ("images", "全部分镜图", "所有照片/生成图就位，看拼图确认人物、年代、构图都对了"),
    ("clips", "分镜片段", "逐段出片后逐个看，每条都满意（不满意就只重出那条）"),
]


def load(project):
    p = Path(project).resolve()
    if not p.exists():
        sys.exit("找不到 project.json：%s" % p)
    return p, json.loads(p.read_text(encoding="utf-8-sig"))


def save(p, pj):
    p.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")


def status_of(pj, key):
    return ((pj.get("gates") or {}).get(key) or {}).get("status", "pending")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--pass", dest="pass_key", default="")
    ap.add_argument("--reset", dest="reset_key", default="")
    ap.add_argument("--require", dest="require_key", default="")
    ap.add_argument("--note", default="")
    args = ap.parse_args()

    p, pj = load(args.project)
    keys = [k for k, _, _ in GATES]

    for k in filter(None, [args.pass_key, args.reset_key, args.require_key]):
        if k not in keys:
            sys.exit("未知闸门：%s（可选：%s）" % (k, ", ".join(keys)))

    if args.pass_key:
        pj.setdefault("gates", {})[args.pass_key] = {
            "status": "passed",
            "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "note": args.note,
        }
        save(p, pj)
        label = dict((k, n) for k, n, _ in GATES)[args.pass_key]
        print("闸门「%s」已通过%s" % (label, ("：" + args.note) if args.note else ""))

    if args.reset_key:
        pj.setdefault("gates", {})[args.reset_key] = {"status": "pending"}
        save(p, pj)
        print("闸门「%s」已重置为待确认" % args.reset_key)

    if args.require_key:
        if status_of(pj, args.require_key) != "passed":
            label = dict((k, n) for k, n, _ in GATES)[args.require_key]
            sys.exit("闸门「%s」还没通过，先确认再继续" % label)
        print("闸门「%s」已通过" % args.require_key)

    if not (args.pass_key or args.reset_key or args.require_key):
        rows = [(n, status_of(pj, k), ((pj.get("gates") or {}).get(k) or {}).get("at", ""),
                 ((pj.get("gates") or {}).get(k) or {}).get("note", ""))
                for k, n, _ in GATES]
        print("项目：%s" % pj.get("title", p.name))
        for name, st, at, note in rows:
            mark = "✔ 通过" if st == "passed" else "○ 待确认"
            print("  %s  %s%s" % (mark, name, ("  " + at) if at else ""))
            if note:
                print("       备注：%s" % note)
        nxt = next((k for k, _, _ in GATES if status_of(pj, k) != "passed"), None)
        if nxt:
            label = dict((k, n) for k, n, _ in GATES)[nxt]
            print("\n下一步：先确认「%s」，然后 --pass %s" % (label, nxt))
        else:
            print("\n四道闸门都通过了，可以出成片。")
        for k, name, how in GATES:
            if status_of(pj, k) != "passed":
                print("  · %s：%s" % (name, how))


if __name__ == "__main__":
    main()

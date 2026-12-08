#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""导出 LibTV 画布包：把 project.json 变成一个能直接摊在无限画布上的节点图。

用法：
    python export_libtv.py <项目目录>/project.json
    python export_libtv.py <项目目录>/project.json --check
    python export_libtv.py <项目目录>/project.json --out ./libtv

产出（默认写到项目下 libtv/）：
    libtv/nodes.json          节点图：文本/图像/视频/音频节点 + 依赖 + 时长 + 提示词
    libtv/镜头清单.md          人看的表，也是给 LibTV Agent 的一段可读指令
    libtv/README.md           三步上手：导入、授权、按节点生成
    libtv/prompts/sXX-*.txt   已有提示词原样搬过去
    libtv/refs/               人物锚点与关键参考图

为什么要有这一步：LibTV 的强项是"无限画布 + 节点 + 25 宫格连贯分镜 + 角色三视图"，
正好是分镜驱动的活儿。我们的 project.json 本来就是分镜表，导过去就能一格一格改，
哪一格不满意重拍哪一格，不用回本机重跑整条。
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

CANVAS = {"width": 1080, "height": 1920, "fps": 25}


def load_prompts(root):
    out = {}
    pdir = root / "prompts"
    if not pdir.exists():
        return out
    for p in sorted(pdir.glob("*.txt")):
        try:
            out[p.stem] = p.read_text(encoding="utf-8").strip()
        except Exception:
            pass
    return out


def build_nodes(pj, root, prompts):
    scenes = pj.get("scenes", [])
    chars = pj.get("characters") or []
    nodes, timeline = [], []
    for i, sc in enumerate(scenes, 1):
        sid = sc.get("id") or "s%02d" % i
        typ = sc.get("type", "photo")
        kind = {"clip": "video", "gen": "image", "title": "text", "endcard": "text"}.get(typ, "image")
        prompt = prompts.get("%s-image" % sid) or prompts.get("%s-video" % sid) or ""
        if kind == "video":
            prompt = prompts.get("%s-video" % sid) or prompt
        node = {
            "id": "n%02d" % i,
            "scene": sid,
            "kind": kind,
            "duration": float(sc.get("duration") or 0) or 5.0,
            "composition": " / ".join(x for x in (sc.get("shot"), sc.get("motion")) if x),
            "subtitle": sc.get("subtitle") or "",
            "narration": sc.get("narration") or "",
            "dialogue": [
                {"speaker": d.get("speaker", ""), "text": d.get("text", ""), "src": d.get("src", "")}
                for d in (sc.get("dialogue") or [])
            ],
            "prompt": prompt,
            "refs": [],
            "depends_on": [],
        }
        src = sc.get("src") or ""
        if src and (root / src).exists():
            node["src"] = src
            if src.startswith("photos/") or src.startswith("images/"):
                node["refs"].append(src)
        nodes.append(node)
        timeline.append(node["id"])

    # 顺序依赖：后一镜挂在前一镜上，画布上就是一条时间线
    for a, b in zip(nodes, nodes[1:]):
        b["depends_on"] = [a["id"]]

    refs = [{"id": c.get("name") or c.get("id") or "角色", "anchor": c.get("anchor") or "",
             "eras": c.get("eras") or []} for c in chars]
    return nodes, timeline, refs


def write_readme(dest, pj, n_nodes, n_video):
    title = pj.get("title") or "人物一生故事线"
    text = """# LibTV 画布包 · {title}

这个目录是从 project.json 导出的**节点图**，不是成片。用法三步：

## 1. 建画布
打开 liblib.tv 网页端（复杂工作流建议网页做），新建一张 9:16 画布。
本机装了官方 CLI 的话，先登录再指定画布：

```bash
libtv --help                     # 子命令与参数以它为准
libtv project use <画布UUID>      # 在画布目录执行，写入 .libtv/project.json
```

Agent 侧接入用官方 Plugin（`codex plugin marketplace add https://github.com/liblib-ai/marketplace.git --ref main`，
再 `codex plugin add libtv@libtv`），授权后在对话里直接说"按 libtv/nodes.json 建节点"即可。
OpenAPI 走 Bearer，环境变量 `LIBTV_ACCESS_KEY`，地址默认 `https://im.liblib.tv`。

## 2. 摊节点
把 `nodes.json` 里的节点按 `timeline` 顺序摆开：每个节点带 `kind`（text/image/video）、`prompt`、
`duration`、`refs`（人物锚点）和 `depends_on`（上一镜）。共 {n} 个节点，其中 {v} 个是动态。

- 有 25 宫格连贯分镜工具时，把这张表按每 25 镜一组铺成宫格，一次看全节奏，再逐格重拍。
- 角色三视图：把 `refs[].anchor` 对应的照片先建成角色，后面每一镜挂同一个角色，人脸才不飘。
- 哪一格不满意就**只重拍那一格**，画布上其它节点不动。这正是分镜驱动比"整条重跑"省钱的地方。

## 3. 回传
画布出片后，把片段下载成 `clips/<镜号>.mp4`、静帧成 `images/<镜号>.png`，
放回项目目录，再跑 `python scripts/make_clips.py <项目>/project.json --check` 与
`python scripts/render.py <项目>/project.json --assemble` 合成。

> 注意：本目录只是搬运格式，不含任何素材版权；上传前确认家人已授权，逝者素材按 docs/19 的 SOP 处理。
> LibTV 的画布与 CLI 会随版本变化，命令以 `libtv --help` 实际输出为准。
""".format(title=title, n=n_nodes, v=n_video)
    (dest / "README.md").write_text(text, encoding="utf-8")


def write_sheet(dest, pj, nodes):
    lines = ["# 镜头清单（给 LibTV 画布 / Agent）", "",
             "项目：%s　画幅：%dx%d　帧率：%d" % (pj.get("title") or "", CANVAS["width"], CANVAS["height"], CANVAS["fps"]),
             "", "| 节点 | 镜号 | 类型 | 时长 | 景别/运镜 | 字幕 | 参考图 |", "|---|---|---|---|---|---|---|"]
    for n in nodes:
        sub = " ".join((n["subtitle"] or "").split())[:26]
        lines.append("| %s | %s | %s | %.1fs | %s | %s | %s |" % (
            n["id"], n["scene"], n["kind"], n["duration"], n["composition"] or "—",
            sub or "—", ", ".join(n["refs"]) or "—"))
    lines += ["", "## 逐节点提示词", ""]
    for n in nodes:
        lines.append("### %s / %s（%s，%.1fs）" % (n["id"], n["scene"], n["kind"], n["duration"]))
        if n["prompt"]:
            lines.append("")
            lines.append("```")
            lines.append(n["prompt"])
            lines.append("```")
        else:
            lines.append("")
            lines.append("_没有提示词：先跑 `python scripts/prompt_build.py <project.json>`_")
        if n["dialogue"]:
            lines.append("")
            for d in n["dialogue"]:
                lines.append("- 对白（%s）：%s" % (d["speaker"], d["text"]))
        lines.append("")
    (dest / "镜头清单.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default=None, help="输出目录，默认 <项目>/libtv")
    ap.add_argument("--check", action="store_true", help="只校验已有导出是否完整")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的导出目录（里面可能有你手工改过的节点）")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    dest = Path(args.out).resolve() if args.out else root / "libtv"
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))

    if args.check:
        need = ["nodes.json", "镜头清单.md", "README.md"]
        miss = [n for n in need if not (dest / n).exists()]
        nodes = json.loads((dest / "nodes.json").read_text(encoding="utf-8")) if (dest / "nodes.json").exists() else {}
        ns = nodes.get("nodes") or []
        no_prompt = [n["scene"] for n in ns if n.get("kind") in ("image", "video") and not n.get("prompt")]
        print("目录：%s" % dest)
        print("缺文件：%s" % (", ".join(miss) if miss else "无"))
        print("节点：%d 个（动态 %d）" % (len(ns), sum(1 for n in ns if n.get("kind") == "video")))
        print("缺提示词：%s" % (", ".join(no_prompt) if no_prompt else "无"))
        return

    prompts = load_prompts(root)
    nodes, timeline, refs = build_nodes(pj, root, prompts)

    if dest.exists():
        if not args.force:
            sys.exit("目录已存在：%s\n里面可能有你手工改过的节点。确认要覆盖就加 --force。" % dest)
        shutil.rmtree(dest)
    (dest / "prompts").mkdir(parents=True)
    (dest / "refs").mkdir()

    for stem, text in prompts.items():
        (dest / "prompts" / (stem + ".txt")).write_text(text + "\n", encoding="utf-8")

    copied = 0
    for r in refs:
        a = r.get("anchor") or ""
        if a and (root / a).exists():
            shutil.copy2(root / a, dest / "refs" / Path(a).name)
            copied += 1

    bundle = {
        "project": pj.get("title") or "",
        "canvas": CANVAS,
        "source": str(pj_path),
        "style": pj.get("style") or {},
        "characters": refs,
        "timeline": timeline,
        "nodes": nodes,
    }
    (dest / "nodes.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    write_sheet(dest, pj, nodes)
    write_readme(dest, pj, len(nodes), sum(1 for n in nodes if n["kind"] == "video"))

    print("已导出：%s" % dest)
    print("  节点 %d 个（动态 %d / 静帧 %d / 文字 %d），参考图 %d 张，提示词 %d 条"
          % (len(nodes), sum(1 for n in nodes if n["kind"] == "video"),
             sum(1 for n in nodes if n["kind"] == "image"),
             sum(1 for n in nodes if n["kind"] == "text"), copied, len(prompts)))
    if not prompts:
        print("  提示：还没有提示词，先跑 python scripts/prompt_build.py <project.json> 再导出一次")
    print("  下一步：打开 liblib.tv 建画布，按 nodes.json 摆节点（详见 libtv/README.md）")


if __name__ == "__main__":
    main()

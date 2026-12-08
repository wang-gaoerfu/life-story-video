#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""分镜片段任务队列：把动态镜切成 N 秒一段，逐段生成、逐段验收，坏的只重出那一小段。

用法：
    python make_clips.py <project.json> --plan 5      # 按 5 秒切分，生成 clips/tasks.json
    python make_clips.py <project.json> --list        # 看清单与状态
    python make_clips.py <project.json> --prompt s03-2  # 打印这一段可直接粘的提示词
    python make_clips.py <project.json> --done s03-2 --file clips/s03-2.mp4
    python make_clips.py <project.json> --reject s03-2 --why "脸漂了，笑容不对"
    python make_clips.py <project.json> --check       # 全部就位？缺的、坏的一次列清
    python make_clips.py <project.json> --merge       # 同镜多段拼成 clips/<id>.mp4 并写回 src
    python make_clips.py <project.json> --reset       # 清空任务重新切

为什么要切：一条 10 秒的镜头一次生成，脸崩了就得整条重来；切成 5 秒，
崩的往往只是其中一段，重出 1 段就够，成本大约是原来的 1/2 甚至 1/5。
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from datetime import datetime
from pathlib import Path

FF = None
WARN = []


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
        sys.stderr.write("\n[ffmpeg 失败] %s\n%s\n" % (desc, (p.stderr or "")[-2000:]))
        raise SystemExit(1)
    return p


def media_duration(path):
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        # 探测时 ffmpeg 必然返回非 0，不能走 run()
        p = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p.stderr or "")
        if not m:
            return 0.0
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def scene_duration(sc, default=5.0):
    d = sc.get("duration")
    return float(d) if d else default


def base_prompt(root, sid, sc):
    """优先用 prompt_build.py 生成的 sXX-video.txt，保证和正式提示词一致。"""
    f = root / "prompts" / ("%s-video.txt" % sid)
    if f.exists():
        return f.read_text(encoding="utf-8").strip()
    parts = []
    if sc.get("desc"):
        parts.append(str(sc["desc"]))
    if sc.get("motion"):
        parts.append("镜头：%s" % sc["motion"])
    return "。".join(parts) or "（未找到提示词，请先跑 prompt_build.py）"


def seg_prompt(text, k, n, sec):
    if n == 1:
        return text
    return ("%s\n\n【分段】这是同一个镜头的第 %d/%d 段，约 %.0f 秒。承接上一段结尾的人物姿态与机位，"
            "继续同一个动作，不要重新起势、不要换场景、不要换装。" % (text, k, n, sec))


def load(project):
    p = Path(project).resolve()
    if not p.exists():
        sys.exit("找不到 project.json：%s" % p)
    return p, json.loads(p.read_text(encoding="utf-8-sig"))


def save_project(p, pj):
    p.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")


def tasks_path(root):
    return root / "clips" / "tasks.json"


def load_tasks(root):
    f = tasks_path(root)
    if not f.exists():
        return {"sec": 5, "tasks": []}
    return json.loads(f.read_text(encoding="utf-8-sig"))


def save_tasks(root, data):
    f = tasks_path(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def do_plan(root, pj, sec, force):
    gates = pj.get("gates") or {}
    if not force and (gates.get("images") or {}).get("status") != "passed":
        sys.exit("分镜图还没确认（闸门 images 未通过），先看图再切片段。\n"
                 "确认后：python checkpoint.py <project.json> --pass images\n"
                 "确实要跳过：加 --force")
    scenes = pj.get("scenes", [])
    clip_scenes = [s for s in scenes if s.get("type") == "clip"]
    if not clip_scenes:
        sys.exit("没有 type=clip 的镜头。把需要人物动起来的镜改成 \"type\": \"clip\" 再来切。")

    tasks = []
    for s in clip_scenes:
        sid = s.get("id")
        dur = scene_duration(s, sec)
        n = max(1, int(math.ceil(dur / sec - 0.01)))
        each = round(dur / n, 2)
        base = base_prompt(root, sid, s)
        for k in range(1, n + 1):
            tasks.append({
                "id": "%s-%d" % (sid, k),
                "scene": sid,
                "k": k,
                "n": n,
                "seconds": each,
                "status": "todo",
                "file": "",
                "note": "",
                "prompt": seg_prompt(base, k, n, each),
            })
    save_tasks(root, {"sec": sec, "tasks": tasks})
    log("已切分：%d 镜 → %d 段（每段约 %.1f 秒）" % (len(clip_scenes), len(tasks), sec))
    log("清单：%s" % tasks_path(root))
    log("\n逐段出片后登记：python make_clips.py <project.json> --done <id> --file <mp4>")


def find_task(data, tid):
    for t in data["tasks"]:
        if t["id"] == tid:
            return t
    sys.exit("没有这个任务：%s" % tid)


def do_list(data):
    if not data["tasks"]:
        sys.exit("任务清单是空的，先 --plan 5 切分")
    cur = None
    for t in data["tasks"]:
        if t["scene"] != cur:
            cur = t["scene"]
            log("\n[%s]" % cur)
        mark = {"todo": "待生成", "done": "已验收", "rejected": "要重做"}.get(t["status"], t["status"])
        log("  %-8s %4.1fs  %-4s %s" % (t["id"], t["seconds"], mark, t.get("note", "")))
    n_done = sum(1 for t in data["tasks"] if t["status"] == "done")
    log("\n进度：%d/%d" % (n_done, len(data["tasks"])))


def do_check(root, data, pj):
    bad = []
    for t in data["tasks"]:
        if t["status"] != "done":
            bad.append("%s 还是 %s" % (t["id"], t["status"]))
            continue
        f = root / t["file"] if t["file"] else None
        if not f or not f.exists():
            bad.append("%s 登记的文件不存在：%s" % (t["id"], t["file"]))
            continue
        d = media_duration(f)
        if abs(d - t["seconds"]) > max(0.6, t["seconds"] * 0.25):
            bad.append("%s 时长 %.2fs，与计划 %.2fs 差太多" % (t["id"], d, t["seconds"]))
    if bad:
        log("还不能合片：")
        for b in bad:
            log("  - " + b)
        sys.exit(1)
    log("全部 %d 段就位，可以 --merge" % len(data["tasks"]))


def do_merge(root, pj, data):
    """同一镜的多段拼成 clips/<id>.mp4，写回 scenes[].src。"""
    if not data["tasks"]:
        sys.exit("任务清单是空的")
    bad = [t["id"] for t in data["tasks"] if t["status"] != "done"]
    if bad:
        sys.exit("还有没验收的段：%s" % ", ".join(bad))
    by_scene = {}
    for t in data["tasks"]:
        by_scene.setdefault(t["scene"], []).append(t)

    by_id = dict((s.get("id"), s) for s in pj.get("scenes", []))
    for sid, ts in by_scene.items():
        ts.sort(key=lambda x: x["k"])
        out = root / "clips" / ("%s.mp4" % sid)
        if len(ts) == 1:
            src = root / ts[0]["file"]
            if src.resolve() != out.resolve():
                shutil.copyfile(src, out)
        else:
            lst = root / "clips" / ("%s_list.txt" % sid)
            with open(lst, "w", encoding="utf-8") as f:
                for t in ts:
                    f.write("file '%s'\n" % str(root / t["file"]).replace("\\", "/"))
            r = subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                                "-c", "copy", str(out)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode != 0:
                WARN.append("%s -c copy 拼接失败，已重编码" % sid)
                run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                     "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                     "-pix_fmt", "yuv420p", str(out)], "merge %s" % sid)
        sc = by_id.get(sid)
        if sc is not None:
            sc["type"] = "clip"
            sc["src"] = "clips/%s.mp4" % sid
            # 真实生成片段不要 boomerang（倒放会看出假），短了用定格补足
            sc["loop_mode"] = "none"
        got = media_duration(out)
        want = scene_duration(by_id.get(sid) or {}, got)
        if got < want * 0.8:
            WARN.append("%s 拼出来 %.1fs，比镜头 %.1fs 短，渲染会定格补足；建议切段时覆盖全长"
                        % (sid, got, want))
        log("  合并 %s：%d 段 → %s（%.2fs）" % (sid, len(ts), out.name, got))
    save_project(root / "project.json", pj)
    log("\n已写回 project.json 的 scenes[].src，接着跑：")
    log("  python render.py project.json --only %s" % ",".join(by_scene.keys()))


def main():
    global FF
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--plan", type=float, default=0, help="按 N 秒一段切分")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--done", default="")
    ap.add_argument("--backend", default="", help="这一段是哪家出的（写进 project.json，混用多后端时用）")
    ap.add_argument("--file", default="")
    ap.add_argument("--reject", default="")
    ap.add_argument("--why", default="")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    FF = ffmpeg_exe()
    p, pj = load(args.project)
    root = p.parent

    if args.reset:
        f = tasks_path(root)
        if f.exists():
            f.unlink()
        log("任务清单已清空")
        return

    if args.plan:
        do_plan(root, pj, args.plan, args.force)
        return

    data = load_tasks(root)

    if args.prompt:
        t = find_task(data, args.prompt)
        log("----- %s（约 %.1f 秒）-----" % (t["id"], t["seconds"]))
        log(t["prompt"])
        log("----- 出片后：--done %s --file clips/%s.mp4 -----" % (t["id"], t["id"]))
        return

    if args.done:
        if not args.file:
            sys.exit("--done 需要配合 --file 指定生成的视频")
        fp = Path(args.file)
        if not fp.is_absolute():
            fp = root / fp
        if not fp.exists():
            sys.exit("文件不存在：%s" % fp)
        t = find_task(data, args.done)
        d = media_duration(fp)
        t["status"] = "done"
        t["file"] = str(fp.relative_to(root)).replace("\\", "/")
        t["note"] = "%.2fs" % d
        t["at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if args.backend:
            # 记下这一段是哪家出的：同一个项目可以混用几家，重做时不用猜
            t["backend"] = args.backend
            sid = t["id"].split("-")[0]
            for sc in pj.get("scenes", []):
                if (sc.get("id") or "") == sid:
                    sc["backend"] = args.backend
                    break
            save_project(p, pj)
        save_tasks(root, data)
        log("%s 登记完成（%.2fs，计划 %.2fs）" % (t["id"], d, t["seconds"]))
        if args.backend:
            log("  后端记为 %s，已写回 project.json 的 scenes[].backend" % args.backend)
        if abs(d - t["seconds"]) > max(0.6, t["seconds"] * 0.25):
            log("  提醒：时长差得较多，合片后可能要补一帧或裁掉一点")
        return

    if args.reject:
        t = find_task(data, args.reject)
        t["status"] = "rejected"
        t["note"] = args.why or "重做"
        save_tasks(root, data)
        log("%s 标为要重做：%s" % (t["id"], t["note"]))
        log("重出这一段即可，其它段不用动：--prompt %s" % t["id"])
        return

    if args.check:
        do_check(root, data, pj)
        return

    if args.merge:
        do_merge(root, pj, data)
        return

    do_list(data)
    if WARN:
        for w in WARN:
            log("  - " + w)


if __name__ == "__main__":
    main()

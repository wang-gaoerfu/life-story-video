#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对口型：把"人在动 + 有人在说话"升级成"嘴型对得上"。

用法：
    # 1) 只看看会执行什么（不调用任何外部工具）
    python lipsync.py <project.json> --dry-run

    # 2) 用本机的 Wav2Lip / LatentSync 等工具跑（推荐先跑一条验证）
    python lipsync.py <project.json> --scene s03 --cmd "python E:/wav2lip/inference.py --checkpoint E:/wav2lip/checkpoints/wav2lip_gan.pth --face {video} --audio {audio} --outfile {out}" --write

    # 3) 全部有对白的镜头
    python lipsync.py <project.json> --all --cmd "..." --write

说明：
    本项目不内置任何对口型模型（体积大、协议各异）。这里做的是一个**适配层**：
    把某个镜头里所有对白拼成一条音轨，再按你给的命令模板调用外部工具，
    产出 clips/<id>_lip.mp4，并写回 project.json 的 lipsync.src。
    render.py 发现 lipsync.src 存在时，会优先用这条视频，其余逻辑完全不变。

    没有模型也能用：--dry-run 会打印可执行的命令、以及"手动路线"的具体操作步骤
    （剪映/可灵/其他在线对口型工具），照着做同样能得到 clips/<id>_lip.mp4。
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path


def ffmpeg_exe():
    c = shutil.which("ffmpeg")
    if c:
        return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("找不到 ffmpeg：pip install imageio-ffmpeg")


FF = ffmpeg_exe()


def wav_seconds(p):
    try:
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        out = subprocess.run([FF, "-i", str(p)], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out.stderr)
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def run(args, desc):
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.stderr.write("\n[失败] %s\n%s\n" % (desc, (p.stderr or p.stdout or "")[-2000:]))
        raise SystemExit(1)
    return p


def build_line_audio(root, build, sc, include_narration=False):
    """把这一镜里要"说出来的"音频按顺序拼成一条，中间补静音。"""
    sid = sc.get("id")
    line_gap = float(sc.get("line_gap", 0.45))
    pieces, cursor, total = [], 0.0, 0.0
    gaps = []
    seq = []
    if include_narration and sc.get("narration"):
        seq.append((sc["narration"], 0.0))
    for line in sc.get("dialogue", []) or []:
        seq.append((line.get("src"), float(line.get("gap", line_gap))))

    for src, gap_after in seq:
        p = root / (src or "")
        if not p.exists() or p.stat().st_size <= 1024:
            continue
        d = wav_seconds(p)
        fixed = build / ("lip_%s_%d.wav" % (sid, len(pieces)))
        run([FF, "-y", "-i", str(p), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(fixed)],
            "resample %s" % p.name)
        pieces.append(fixed)
        total += d
        gaps.append(gap_after)

    if not pieces:
        return None, 0.0
    if len(gaps) > 1:
        total += sum(gaps[:-1])

    # 补间隔
    seq2, cur = [], 0.0
    idx = 0
    for src, gap_after in seq:
        p = root / (src or "")
        if not p.exists() or p.stat().st_size <= 1024:
            continue
        if idx > 0 and gap_after > 0:
            sil = build / ("lip_%s_gap%d.wav" % (sid, idx))
            run([FF, "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
                 "-t", "%.3f" % gap_after, "-c:a", "pcm_s16le", str(sil)], "silence")
            seq2.append(sil)
        seq2.append(pieces[idx])
        idx += 1

    lst = build / ("lip_%s_list.txt" % sid)
    with open(lst, "w", encoding="utf-8") as f:
        for p in seq2:
            f.write("file '%s'\n" % str(p).replace("\\", "/"))
    out = build / ("lip_%s.wav" % sid)
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c:a", "pcm_s16le", str(out)], "concat lip audio")
    return out, total


def patch_project(pj_path, patches):
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    for sc in pj.get("scenes", []):
        if sc.get("id") in patches:
            sc["lipsync"] = patches[sc["id"]]
    pj["lipsync_enabled"] = True
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--scene", action="append", default=None, help="只处理指定镜号，可重复")
    ap.add_argument("--all", action="store_true", help="处理所有含对白的动态镜头")
    ap.add_argument("--cmd", default=None,
                    help="外部命令模板，可用占位符 {video} {audio} {out}")
    ap.add_argument("--engine", default="wav2lip", help="引擎名，仅用于记录")
    ap.add_argument("--provider", default=None,
                    choices=["local", "ssh", "comfyui", "replicate", "http"],
                    help="ssh=租的 GPU 机，comfyui=云 ComfyUI，http=任意 REST（WaveSpeed 等），local=本机 --cmd")
    ap.add_argument("--config", default=None, help="cloud.json 路径，默认找项目目录下的 cloud.json")
    ap.add_argument("--include-narration", action="store_true",
                    help="把旁白也算进对口型音频（默认只对口白）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true", help="把 lipsync 字段写回 project.json")
    ap.add_argument("--out-suffix", default="_lip")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    build = root / "build"
    build.mkdir(exist_ok=True)
    clips = root / "clips"
    clips.mkdir(exist_ok=True)

    targets = []
    for i, sc in enumerate(pj.get("scenes", []), 1):
        sid = sc.get("id") or "s%02d" % i
        if sc.get("type") != "clip":
            continue
        if not (sc.get("dialogue") or (args.include_narration and sc.get("narration"))):
            continue
        if args.scene and sid not in args.scene:
            continue
        targets.append(sc)

    if not targets:
        print("没有需要对口型的镜头（需要 type=clip 且有 dialogue）。")
        print("提示：对白必须落在动态镜头上，静帧配对白在观感上就是假的。")
        return

    patches = {}
    cloud_cfg, cloud_path, cloud_prov = {}, None, None
    if args.provider and args.provider != "local":
        import cloud as cloud_mod
        cloud_cfg, cloud_path = cloud_mod.load_config(args.config, root)
        b, cloud_prov = cloud_mod.backend(cloud_cfg, "lipsync")
        if not b:
            print("! 没找到 lipsync 的后端配置（%s）。复制 skill/data/cloud.example.json 到项目下改名 cloud.json"
                  % (cloud_path or "项目/cloud.json"))
            return
        cfg_prov = b.get("provider")
        if cfg_prov and cfg_prov != args.provider:
            print("! cloud.json 里写的是 %s，命令行给的是 %s，以 cloud.json 为准（改一处，别两处打架）"
                  % (cfg_prov, args.provider))
        cloud_prov = cfg_prov or args.provider
        b = dict(b)
        b["_root"] = str(root)
        print("后端：%s%s" % (cloud_prov, "（%s）" % cloud_path if cloud_path else ""))

    for sc in targets:
        sid = sc["id"]
        audio, dur = build_line_audio(root, build, sc, args.include_narration)
        if not audio:
            print("  ! %s 对白音频缺失，跳过" % sid)
            continue
        out = clips / ("%s%s.mp4" % (sid, args.out_suffix))
        video = root / (sc.get("src") or "")
        print("\n[%s] 视频 %s" % (sid, sc.get("src")))
        print("      音频 %s（%.2f 秒）" % (audio.relative_to(root), dur))
        print("      输出 %s" % out.relative_to(root))

        if cloud_prov:
            try:
                res = cloud_mod.run(cloud_prov, b, {"video": video, "audio": audio}, out,
                                    params={"engine": args.engine}, dry=args.dry_run)
            except cloud_mod.CloudError as e:
                print("      ! 云端失败：%s" % str(e)[-600:])
                print("        换后端：--provider ssh（自己租机）/ comfyui / http，或改 cloud.json")
                continue
            if res.get("plan"):
                print("      dry-run 计划：")
                print(json.dumps(res["plan"], ensure_ascii=False, indent=6))
                if res.get("curl"):
                    print("      等价命令：" + res["curl"])
                print("      OK 配置不对会在这里暴露，不会白花钱。去掉 --dry-run 才真跑。")
            if not res.get("ok"):
                continue
        elif args.dry_run or not args.cmd:
            sample = ("python E:/wav2lip/inference.py --checkpoint E:/wav2lip/checkpoints/wav2lip_gan.pth "
                      "--face \"%s\" --audio \"%s\" --outfile \"%s\""
                      % (video, audio, out))
            print("      未提供 --cmd / --provider，三条路任选：")
            print("        1) 本机模型：--cmd \"" + sample.replace(str(root) + "\\", "") + "\"")
            print("        2) 租机/云 API：--provider ssh|comfyui|http，配置见 skill/data/cloud.example.json")
            print("        3) 手动：把 %s 和 %s 丢进剪映数字人/可灵/任意对口型工具，导出到 %s"
                  % (sc.get("src"), audio.name, out.relative_to(root)))
            (build / ("lipsync_%s.txt" % sid)).write_text(sample + "\n", encoding="utf-8")
        else:
            cmd = (args.cmd.replace("{video}", str(video))
                   .replace("{audio}", str(audio)).replace("{out}", str(out)))
            print("      执行：%s" % cmd)
            r = subprocess.run(cmd, shell=True)
            if r.returncode != 0:
                print("      ! 命令返回 %d，检查模型路径/参数" % r.returncode)
                continue
            if not out.exists() or out.stat().st_size < 1024:
                print("      ! 没有产出文件，检查命令里的 --outfile 是否指向 {out}")
                continue

        patches[sid] = {"engine": args.engine,
                        "src": str(out.relative_to(root)).replace("\\", "/"),
                        "audio_seconds": round(dur, 2)}
        if out.exists() and out.stat().st_size > 1024:
            print("      OK  %s" % out.name)
        else:
            print("      待生成：%s（按上面命令跑完再用 --write 写回）" % out.relative_to(root))

    if args.write and patches:
        patch_project(pj_path, patches)
        print("\n已写回 %d 个镜头的 lipsync 字段到 project.json，重新 render 即可生效。"
              % len(patches))
    elif patches:
        print("\n未写回（加 --write 才写）。要手动写的话，给对应镜头加：")
        for sid, v in patches.items():
            print('  "%s": %s' % (sid, json.dumps(v, ensure_ascii=False)))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

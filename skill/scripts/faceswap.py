#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""换脸/锁脸：把「跨年龄越长越不像」按回来。

问题：同一个人的脸，20 岁、40 岁、60 岁各生成一次，模型会给你三张不同的脸。
锚点文字只能锁住"方圆脸、浓眉、单眼皮"这种粗特征，锁不住骨相。

解法：分层。
    L1  锚点文字        prompt_build.py 已保证逐字一致（免费，但只能到"像一家人"）
    L2  参考图生成      生成时带 1-3 张真人照片（seedream 多图参考 / IP-Adapter）
    L3  生成后换脸      拿一张最像本人的照片当 source，把生成图的脸换回去 ← 本脚本干这个

L3 不是"补救"，行业里做数字人、老照片修复的标准流程就是"先生成再看脸，脸不对就换"，
因为换脸比重新生成便宜得多，也可控得多（换脸只动五官，不动构图、光线、衣服）。

用法：
    # 看计划：会处理哪些镜头、源脸用谁、发给谁
    python faceswap.py 项目/project.json --anchor photos/1978_本人.jpg --dry-run

    # 真跑（配置在 项目/cloud.json 的 faceswap 段）
    python faceswap.py 项目/project.json --anchor photos/1978_本人.jpg --write

    # 只修某几镜
    python faceswap.py 项目/project.json --anchor photos/1978_本人.jpg --scene s03 --scene s05 --write

规则：
    - 只处理 type=gen|photo 且 src 存在的镜头；title/endcard 不动。
    - 原图另存为 <id>_raw.png，换脸结果写 <id>_swap.png；--write 才把 src 指向新图。
    - 换脸强度、是否保留原表情由后端参数决定（--param 传，例如 --param face_restore=1）。
    - 输出图默认保持原尺寸与比例，避免构图被裁。
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cloud as cloud_mod  # noqa: E402


def pick_targets(pj, scenes_filter):
    out = []
    for i, sc in enumerate(pj.get("scenes", []), 1):
        sid = sc.get("id") or "s%02d" % i
        if sc.get("type") not in ("gen", "photo"):
            continue
        if not sc.get("src"):
            print("  - %s 没有 src，跳过" % sid)
            continue
        if scenes_filter and sid not in scenes_filter:
            continue
        out.append((sid, sc))
    return out


def main():
    ap = argparse.ArgumentParser(description="用锚点照片把生成图的脸换回来（锁跨年龄一致性）")
    ap.add_argument("project")
    ap.add_argument("--anchor", required=True, help="源脸照片：一张正面、清晰、光线均匀的本人照片")
    ap.add_argument("--scene", action="append", default=None, help="只处理指定镜号，可重复")
    ap.add_argument("--config", default=None, help="cloud.json 路径，默认项目目录下")
    ap.add_argument("--param", action="append", default=[], help="透传给后端的参数 k=v，可重复")
    ap.add_argument("--write", action="store_true", help="把 scenes[].src 指向换脸结果")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="已有 _swap.png 也重做")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    anchor = Path(args.anchor)
    if not anchor.is_absolute():
        anchor = (root / anchor) if not anchor.exists() else anchor
    if not anchor.exists():
        sys.exit("找不到源脸照片：%s" % anchor)
    if anchor.stat().st_size < 30 * 1024:
        print("! 源脸照片只有 %d KB，太小的图换出来会糊；建议长边 ≥ 800px" % (anchor.stat().st_size // 1024))

    cfg, cfg_path = cloud_mod.load_config(args.config, root)
    b, prov = cloud_mod.backend(cfg, "faceswap")
    if not prov:
        print("没找到 faceswap 后端配置：复制 skill/data/cloud.example.json 到 %s，"
              "改 faceswap.provider 与对应段" % (root / "cloud.json"))
        return 1
    b = dict(b)
    b["_root"] = str(root)
    params = dict(x.split("=", 1) for x in args.param)

    targets = pick_targets(pj, args.scene)
    if not targets:
        print("没有可处理的镜头（需要 type=gen|photo 且有 src）。")
        return 0

    print("后端 %s%s｜源脸 %s｜%d 个镜头"
          % (prov, "（%s）" % cfg_path if cfg_path else "", anchor.name, len(targets)))
    if b.get("_注释"):
        print("  配置备注：%s" % b["_注释"])

    done, patches = 0, {}
    for sid, sc in targets:
        src = root / sc["src"]
        if not src.exists():
            print("  ! %s 画面缺失：%s" % (sid, sc["src"]))
            continue
        dst = src.with_name(src.stem + "_swap.png")
        if dst.exists() and not args.force:
            print("  = %s 已有换脸结果，跳过（--force 重做）" % dst.name)
        else:
            print("\n[%s] %s → %s" % (sid, src.name, dst.name))
            try:
                res = cloud_mod.run(prov, b, {"image": src, "face": anchor}, dst,
                                    params=params, dry=args.dry_run)
            except cloud_mod.CloudError as e:
                print("  ! 失败：%s" % str(e)[-500:])
                continue
            if res.get("plan"):
                print("  dry-run 计划：" + json.dumps(res["plan"], ensure_ascii=False))
                if res.get("curl"):
                    print("  等价命令：" + res["curl"])
                continue
            if not res.get("ok"):
                continue
            print("  OK  %s（%.1fs）" % (dst.name, res.get("seconds", 0)))
            done += 1

        raw = src.with_name(src.stem + "_raw.png")
        if src.name != raw.name and not raw.exists():
            shutil.copy2(src, raw)
        patches[sid] = {"src": str(dst.relative_to(root)).replace("\\", "/"),
                        "raw": str(raw.relative_to(root)).replace("\\", "/"),
                        "anchor": str(anchor.name)}

    if args.write and patches:
        for sc in pj.get("scenes", []):
            if sc.get("id") in patches:
                sc.setdefault("faceswap", {}).update(patches[sc["id"]])
                if sc.get("type") in ("gen", "photo"):
                    sc["src"] = patches[sc["id"]]["src"]
        pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n已写回 %d 个镜头（原图保留为 *_raw.png）。重新 render 生效。" % len(patches))
    elif patches:
        print("\n未写回（加 --write）。或手动改 scenes[].src → *_swap.png。")
    print("\n提示：换脸只动五官，不动构图光线；换完仍要人眼过一遍——"
          "看耳廓、下颌线、发际线是否和本人对得上。")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

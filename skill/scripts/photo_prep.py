#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""老照片体检与规范化：退休片的素材九成是纸质照片翻拍，先量一遍再动手。

用法：
    python photo_prep.py <项目目录>                 # 只体检，打印 + 写 photos/照片体检.md
    python photo_prep.py <项目目录> --sheet          # 额外拼一张联系表 photos/联系表.jpg（给客户确认）
    python photo_prep.py <项目目录> --fit            # 额外输出 9:16 安全区版本到 photos/ready/
    python photo_prep.py <项目目录> --fit --aspect 16:9   # 大屏版
    python photo_prep.py <项目目录> --fit --size 1620x2880 # 2 倍输出（细节多时用）

它查什么：
    分辨率够不够（低于 1080 宽，放大后会糊）、比例差多少（4:3 转 9:16 会裁掉人）、
    亮度是否过暗/过曝（翻拍常见）、文件名是否按"年份_事件"命名。
它不做什么：
    不修脸、不去污、不猜人脸位置。裁切安全区只是"整图放进去 + 模糊背景填充"，不会切掉人。
"""
import argparse
import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat
except ImportError:
    sys.exit("缺 Pillow：pip install pillow")

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
FONT_CANDIDATES = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
                   "/System/Library/Fonts/PingFang.ttc",
                   "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]


def load_font(size):
    for c in FONT_CANDIDATES:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def brightness(im):
    g = im.convert("L").resize((64, 64))
    return ImageStat.Stat(g).mean[0]


def scan(root):
    d = root / "photos"
    if not d.exists():
        sys.exit("没有 photos/ 目录。先把照片放进去（建议命名为 年份_事件.jpg）")
    files = sorted([p for p in d.iterdir()
                    if p.suffix.lower() in EXTS and p.is_file()
                    and p.name not in ("联系表.jpg", "照片体检.md")])
    if not files:
        sys.exit("photos/ 里没有图片")
    rows = []
    for f in files:
        try:
            im = Image.open(f)
        except Exception as e:
            rows.append({"file": f.name, "err": str(e)})
            continue
        w, h = im.size
        rows.append({"file": f.name, "w": w, "h": h, "ratio": w / h,
                     "b": round(brightness(im), 1), "path": f})
    return rows


def check(rows, target_ratio):
    issues = []
    for r in rows:
        if r.get("err"):
            issues.append((r["file"], "打不开", r["err"]))
            continue
        if r["w"] < 1080:
            issues.append((r["file"], "分辨率偏低", "宽 %d < 1080，放大到 1080 会糊" % r["w"]))
        if r["b"] < 55:
            issues.append((r["file"], "偏暗", "平均亮度 %.0f，翻拍时可能背光" % r["b"]))
        if r["b"] > 210:
            issues.append((r["file"], "过曝", "平均亮度 %.0f，高光细节可能没了" % r["b"]))
        if abs(r["ratio"] - target_ratio) > 0.45:
            issues.append((r["file"], "比例差得多",
                           "%.2f vs 目标 %.2f，直接裁会切掉人，建议 --fit 用安全区" % (r["ratio"], target_ratio)))
        stem = Path(r["file"]).stem
        if not any(ch.isdigit() for ch in stem):
            issues.append((r["file"], "命名缺年份", "建议 1987_结婚.jpg 这种，方便对故事线"))
    return issues


def fit_one(src, dst, W, H):
    im = Image.open(src).convert("RGB")
    # 背景：铺满 + 高斯模糊 + 压暗
    scale = max(W / im.width, H / im.height)
    bw, bh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    bg = im.resize((bw, bh), Image.LANCZOS)
    left, top = (bw - W) // 2, (bh - H) // 2
    bg = bg.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(18))
    bg = Image.eval(bg, lambda v: int(v * 0.55))
    # 前景：完整放进去，不裁
    s2 = min(W / im.width, H / im.height)
    fw, fh = max(1, int(im.width * s2)), max(1, int(im.height * s2))
    fg = im.resize((fw, fh), Image.LANCZOS)
    bg.paste(fg, ((W - fw) // 2, (H - fh) // 2))
    bg.save(dst, quality=95)
    return dst


def contact_sheet(rows, out, cols=4, cell=380):
    items = [r for r in rows if not r.get("err")]
    if not items:
        return None
    # 格子比例跟着这批照片的中位数走，横片不挤、竖片不浪费
    ratios = sorted([r["ratio"] for r in items]) or [4 / 3]
    ratio = ratios[len(ratios) // 2]
    ratio = min(1.7, max(0.55, ratio))
    ch = int(cell / ratio)
    rows_n = (len(items) + cols - 1) // cols
    pad, label_h = 12, 34
    W = cols * cell + pad * (cols + 1)
    H = rows_n * (ch + label_h) + pad * (rows_n + 1)
    sheet = Image.new("RGB", (W, H), (24, 22, 20))
    dr = ImageDraw.Draw(sheet)
    font = load_font(18)
    for i, r in enumerate(items):
        im = Image.open(r["path"]).convert("RGB")
        s = min(cell / im.width, ch / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        cx = pad + (i % cols) * (cell + pad)
        cy = pad + (i // cols) * (ch + label_h + pad)
        sheet.paste(im, (cx + (cell - im.width) // 2, cy + (ch - im.height) // 2))
        dr.text((cx, cy + ch + 6), "%s  %dx%d" % (r["file"][:22], r["w"], r["h"]), font=font, fill=(230, 225, 215))
    sheet.save(out, quality=88)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project_dir")
    ap.add_argument("--fit", action="store_true", help="输出安全区版本到 photos/ready/")
    ap.add_argument("--apply", action="store_true",
                    help="把 photos/ready/ 的路径写回 project.json 的 scenes[].src（需同时 --fit）")
    ap.add_argument("--sheet", action="store_true", help="拼联系表给客户确认")
    ap.add_argument("--aspect", default="9:16", help="9:16 或 16:9")
    ap.add_argument("--size", default="", help="输出尺寸，如 1080x1920；默认按 aspect")
    args = ap.parse_args()

    root = Path(args.project_dir).resolve()
    if not root.exists():
        sys.exit("目录不存在：%s" % root)
    pw = root / "project.json"
    pj = json.loads(pw.read_text(encoding="utf-8-sig")) if pw.exists() else {}

    if args.size:
        W, H = [int(x) for x in args.size.lower().split("x")]
    else:
        W, H = (1080, 1920) if args.aspect == "9:16" else (1920, 1080)
    target_ratio = W / H

    rows = scan(root)
    issues = check(rows, target_ratio)

    print("照片：%d 张（目标 %dx%d，比例 %.2f）" % (len(rows), W, H, target_ratio))
    for r in rows:
        if r.get("err"):
            print("  X  %s  打不开：%s" % (r["file"], r["err"]))
        else:
            print("  ·  %-28s %5dx%-5d  亮度 %3.0f" % (r["file"], r["w"], r["h"], r["b"]))

    if issues:
        print("\n需要处理：")
        for f, t, m in issues:
            print("  - [%s] %s：%s" % (t, f, m))
    else:
        print("\n照片都能用：分辨率够、亮度正常、比例接近目标。")

    md = ["# 照片体检", "",
          "目标输出 %dx%d（比例 %.2f）。" % (W, H, target_ratio), "",
          "| 文件 | 尺寸 | 比例 | 亮度 | 结论 |", "|---|---|---|---|---|"]
    bad = {}
    for f, t, m in issues:
        bad.setdefault(f, []).append("%s（%s）" % (t, m))
    for r in rows:
        if r.get("err"):
            md.append("| %s | — | — | — | 打不开 |" % r["file"])
            continue
        md.append("| %s | %dx%d | %.2f | %.0f | %s |" % (
            r["file"], r["w"], r["h"], r["ratio"], r["b"], "；".join(bad.get(r["file"], [])) or "可用"))
    md += ["", "## 下一步", "",
           "1. 低分辨率或模糊的，先找出原片重拍一次（手机翻拍：白天窗边、不打闪光灯、镜头与照片平行）。",
           "2. 比例差得多的，跑 `--fit` 生成安全区版本（整图放进去 + 模糊背景，不裁人脸）。",
           "3. `--sheet` 出联系表，给客户确认哪几张要换、哪几张要修。",
           "4. 命名统一成 `年份_事件.jpg`，故事线对年份会轻松很多。"]
    (root / "photos" / "照片体检.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n已写：photos/照片体检.md")

    if args.sheet:
        out = root / "photos" / "联系表.jpg"
        p = contact_sheet(rows, out)
        if p:
            print("联系表：%s" % p)

    if args.fit:
        rd = root / "photos" / "ready"
        rd.mkdir(exist_ok=True)
        n = 0
        for r in rows:
            if r.get("err"):
                continue
            fit_one(r["path"], rd / (Path(r["file"]).stem + ".jpg"), W, H)
            n += 1
        print("安全区版本：%d 张 → %s" % (n, rd))

        if args.apply:
            if not pw.exists():
                print("没有 project.json，跳过 --apply")
            else:
                pj2 = json.loads(pw.read_text(encoding="utf-8-sig"))
                hit, miss = 0, []
                for sc in pj2.get("scenes") or []:
                    src = (sc.get("src") or "").strip()
                    if not src:
                        continue
                    stem = Path(src).stem
                    rp = rd / (stem + ".jpg")
                    if rp.exists():
                        sc["src"] = "photos/ready/%s.jpg" % stem
                        hit += 1
                    else:
                        miss.append(stem)
                pw.write_text(json.dumps(pj2, ensure_ascii=False, indent=2), encoding="utf-8")
                print("已写回 project.json：%d 个镜头改用安全区版本" % hit)
                if miss:
                    print("这些镜头没找到对应照片（检查文件名）：%s" % "、".join(miss[:8]))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

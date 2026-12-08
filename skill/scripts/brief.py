#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""创作简报：先谈清楚"这条片是什么味道"，再动笔。素材不同，配方必须不同。

用法：
    python brief.py <project.json> --init      # 读素材，生成 brief.md（含 3 个候选配方 + 推荐）
    # 人跟客户谈完，改 brief.md 末尾的 yaml 块
    python brief.py <project.json> --lock      # 把结论写进 project.json 的 style / narrative
    python brief.py <project.json>             # 看当前简报状态
    python brief.py <project.json> --check     # 必填项齐不齐，未锁定退出码 1

为什么要有这一步：
    同一个模板套所有人，出来就是"所有人的一生都长一个样"。
    人物是铁路工人还是乡村教师，色彩、运镜、配乐、旁白口吻都该不一样。
    这些选择必须在写故事线之前定下来，否则每条分镜都要返工。
"""
import argparse
import json
import sys
from pathlib import Path

KEY = Path(__file__).resolve().parent.parent
PRESETS_FILE = KEY / "data" / "style-presets.json"

REQUIRED = ["tone", "structure", "pov", "music", "pace", "motif", "palette"]

STRUCTURES = {
    "story_spine": "故事脊椎（Once upon a time / Every day / Until one day / Because of that / Until finally / Ever since）",
    "chronological": "顺年纪录（童年→求学→工作→家庭→现在），靠细节密度撑住",
    "then_and_now": "今昔对照（现在的一件物 → 过去的一个人 → 回到现在）",
    "three_act": "三幕（日常 → 断裂 → 重建）",
    "letter": "一封信念白（全片是写给某个人的话）",
}

QUESTIONS = [
    ("tone", "情感基调", "这条片让人看完是什么感觉？（一句话，动词优先，不要形容词堆砌）",
     ["克制的骄傲，不煽情", "温厚的怀念，允许掉眼泪", "不服输的韧，带点硬气", "平静的告别，收着说"]),
    ("structure", "叙事结构", "按哪种骨架讲？（决定分镜顺序，选错要重排）",
     [k for k in STRUCTURES]),
    ("pov", "旁白视角", "谁在说话？（视角一变，全片台词重写）",
     ["晚辈第三人称旁白（儿媳/儿子/学生）", "本人第一人称回忆", "老同事/战友旁白", "没有旁白，只用现场声与字幕"]),
    ("palette", "色彩与影调", "画面什么颜色？（也决定字幕底色与卡片配色）",
     ["warm_brown 暖褐", "cool_teal 冷青", "monochrome 黑白", "film_green 米白墨绿", "sunset_orange 土黄", "ink_blue 灰蓝"]),
    ("music", "音乐", "什么乐器、什么速度？（不要只写\"温情\"）",
     ["手风琴/口琴，慢", "钢琴单音+弦乐，很慢", "二胡/竹笛，中慢", "合成器/鼓机，九十年代街面感", "只有环境音，无配乐"]),
    ("pace", "节奏与时长", "单镜多长？（30 秒的片子塞 40 镜必然赶）",
     ["慢，单镜 7-9 秒，总长 3-5 分钟", "中慢，单镜 6-8 秒，总长 2-3 分钟", "中，单镜 5-7 秒，总长 90 秒-2 分钟"]),
    ("motif", "场景母题", "反复出现的 3-5 个具体物件/地点（不是\"家\"\"工作\"这种抽象词）",
     []),
]


def load_presets():
    if not PRESETS_FILE.exists():
        sys.exit("找不到风格配方库：%s" % PRESETS_FILE)
    return json.loads(PRESETS_FILE.read_text(encoding="utf-8"))


def project_facts(pj, root):
    chars = pj.get("characters") or []
    scenes = pj.get("scenes") or []
    blob = [pj.get("title") or ""]
    for c in chars:
        blob.append(c.get("name") or "")
        blob.append(c.get("anchor") or "")
        for e in c.get("eras") or []:
            blob.append(e.get("anchor") or "")
    for s in scenes:
        for k in ("desc", "place", "props", "action", "subtitle"):
            if s.get(k):
                blob.append(str(s[k]))
    arc = root / "archive.md"
    if arc.exists():
        blob.append(arc.read_text(encoding="utf-8", errors="replace"))
    text = " ".join(blob)
    years = [s.get("year") for s in scenes if s.get("year")]
    photos = list((root / "photos").glob("*")) if (root / "photos").exists() else []
    return {
        "text": text,
        "chars": chars,
        "scenes": scenes,
        "years": years,
        "photos": photos,
        "clips": [s for s in scenes if s.get("type") == "clip"],
        "dialogues": sum(len(s.get("dialogue") or []) for s in scenes),
        "target": pj.get("target_seconds"),
    }


def rank_presets(text, presets):
    scored = []
    for p in presets["presets"]:
        hits = [t for t in p.get("tags") or [] if t and t in text]
        scored.append((len(hits), hits, p))
    scored.sort(key=lambda x: -x[0])
    return scored


def build_md(pj, facts, presets, ranked):
    title = pj.get("title") or "未命名项目"
    yrs = sorted([y for y in facts["years"] if isinstance(y, int)])
    span = ("%d - %d" % (yrs[0], yrs[-1])) if yrs else "未标注"
    lines = []
    A = lines.append
    A("# 创作简报 · %s" % title)
    A("")
    A("> 这份文件是**开工前必须谈完**的东西。填完末尾 yaml 再 `--lock`，之后所有分镜、提示词、配乐都按它走。")
    A("")
    A("## 一、素材盘点（脚本自动读出来的，只陈述事实）")
    A("")
    A("- 人物：%s" % ("、".join([c.get("name") or c.get("id") or "?" for c in facts["chars"]]) or "**还没填 characters**"))
    A("- 时间跨度：%s" % span)
    A("- 镜头：%d 个（其中动态镜 %d）" % (len(facts["scenes"]), len(facts["clips"])))
    A("- 对白：%d 句" % facts["dialogues"])
    A("- 照片：%d 张%s" % (len(facts["photos"]), "" if facts["photos"] else "（**photos/ 还是空的，先去要照片**）"))
    A("- 目标时长：%s" % ("%s 秒" % facts["target"] if facts["target"] else "未设定"))
    A("")
    A("## 二、必须谈清楚的七件事")
    A("")
    A("每一条都给了候选。**推荐值在最后**，但推荐只是起点——素材里有更硬的东西时，以素材为准。")
    A("")
    for i, (key, name, q, opts) in enumerate(QUESTIONS, 1):
        A("### %d. %s" % (i, name))
        A("")
        A(q)
        A("")
        for o in opts:
            if key == "structure":
                A("- `%s` — %s" % (o, STRUCTURES[o]))
            else:
                A("- %s" % o)
        if not opts:
            A("- （从照片和口述里挑，必须是能被拍出来的东西）")
        A("")
    A("## 三、推荐（基于素材关键词匹配，只作参考）")
    A("")
    A("| 配方 | 命中关键词 | 为什么适合 |")
    A("|---|---|---|")
    for n, hits, p in ranked[:3]:
        why = p.get("emotion") or ""
        A("| `%s` %s | %s | %s |" % (p["id"], p["name"], "、".join(hits) if hits else "无直接命中", why))
    A("")
    if ranked and ranked[0][0] == 0:
        A("> 三个候选都没命中关键词：说明素材里的特征还不够具体。**先回去补细节**——他具体干什么活、用什么工具、常去哪儿。")
        A("")
    top = ranked[0][2] if ranked else presets["presets"][0]
    A("## 四、结论（改这里，然后 --lock）")
    A("")
    A("```yaml")
    A("# 从上面选一个配方 id；不用配方就留空，但七项仍要填")
    A("preset: %s" % top["id"])
    A("tone: %s" % top["emotion"])
    A("structure: story_spine")
    A("pov: %s" % (top.get("narration", {}).get("pov") or "晚辈第三人称旁白"))
    A("music: %s，%s，约 %s BPM" % ("/".join(top.get("music", {}).get("instruments") or ["钢琴"]),
                                   top.get("music", {}).get("feel") or "克制",
                                   top.get("music", {}).get("bpm") or 60))
    A("pace: %s" % (top.get("narration", {}).get("pace") or "慢，单镜 7-9 秒"))
    A("palette: %s" % top.get("palette", "warm_brown"))
    A("motif: %s" % "、".join(top.get("motif") or []))
    A("avoid: 不要煽情配乐，不要慢动作哭戏，不要 AI 味旁白腔")
    A("```")
    A("")
    A("填完执行：`python scripts/brief.py <项目>/project.json --lock`")
    A("")
    A("## 五、还要跟客户确认的三件事（不写进 yaml，但要问）")
    A("")
    A("1. **授权**：照片谁提供的、能不能用、涉及其他人的要不要打招呼。")
    A("2. **禁忌**：有没有不能提的人、不能提的事、不能出现的画面。")
    A("3. **放映场景**：手机竖屏看，还是仪式现场大屏？大屏要另出 16:9。")
    return "\n".join(lines) + "\n"


def parse_yaml_block(md):
    if "```yaml" not in md:
        sys.exit("brief.md 里找不到 ```yaml 结论块")
    body = md.split("```yaml", 1)[1].split("```", 1)[0]
    data = {}
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v:
            data[k.strip()] = v
    return data


def resolve_palette(presets, name):
    pal = presets["palettes"].get(name)
    if not pal:
        sys.exit("未知 palette：%s（可选：%s）" % (name, "、".join(presets["palettes"].keys())))
    return pal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--lock", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的 brief.md")
    args = ap.parse_args()

    p = Path(args.project).resolve()
    if not p.exists():
        sys.exit("找不到 project.json：%s" % p)
    pj = json.loads(p.read_text(encoding="utf-8-sig"))
    root = p.parent
    bf = root / "brief.md"
    presets = load_presets()

    if args.init:
        if bf.exists() and not args.force:
            sys.exit("brief.md 已存在（要重写加 --force）：%s" % bf)
        facts = project_facts(pj, root)
        ranked = rank_presets(facts["text"], presets)
        bf.write_text(build_md(pj, facts, presets, ranked), encoding="utf-8")
        print("已生成：%s" % bf)
        print("推荐配方：%s（命中：%s）"
              % (ranked[0][2]["id"], "、".join(ranked[0][1]) if ranked[0][1] else "无"))
        print("\n下一步：把「必须谈清楚的七件事」逐条和客户过，改末尾 yaml，再 --lock")

    if args.lock:
        if not bf.exists():
            sys.exit("还没有 brief.md，先 --init")
        data = parse_yaml_block(bf.read_text(encoding="utf-8"))
        miss = [k for k in REQUIRED if not data.get(k)]
        if miss:
            sys.exit("结论块缺项：%s\n七项必须都写，不能留空——留空等于把选择权丢给模板。" % "、".join(miss))
        if data.get("structure") and data["structure"] not in STRUCTURES:
            sys.exit("未知 structure：%s（可选：%s）" % (data["structure"], "、".join(STRUCTURES)))

        preset = None
        pid = data.get("preset", "").strip()
        if pid:
            preset = next((x for x in presets["presets"] if x["id"] == pid), None)
            if not preset:
                sys.exit("未知配方：%s" % pid)

        style = dict(pj.get("style") or {}) if isinstance(pj.get("style"), dict) else {}
        style["preset"] = pid or ""
        style["palette_name"] = data["palette"]
        style["palette"] = resolve_palette(presets, data["palette"])
        if preset:
            style.setdefault("film_look", preset["film_look"])
            style.setdefault("lens", preset.get("lens", ""))
            style.setdefault("mood", preset.get("mood", ""))
            style.setdefault("motion", preset.get("motion") or {})
        style["motif"] = [x.strip() for x in data["motif"].replace("，", "、").split("、") if x.strip()]
        if data.get("avoid"):
            style["avoid"] = data["avoid"]

        pj["style"] = style
        pj["narrative"] = {
            "structure": data["structure"],
            "tone": data["tone"],
            "pov": data["pov"],
            "pace": data["pace"],
        }
        pj.setdefault("audio", {})
        if isinstance(pj["audio"], dict):
            pj["audio"]["bgm_style"] = data["music"]
        pj["brief"] = {"file": "brief.md", "locked_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M")}

        p.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已写入 project.json：style / narrative / audio.bgm_style")
        print("  配方：%s" % (pid or "（未用配方）"))
        print("  基调：%s" % data["tone"])
        print("  结构：%s" % data["structure"])
        print("  色彩：%s" % data["palette"])
        print("  母题：%s" % data["motif"])
        print("\n下一步：checkpoint.py --pass brief，然后开始写故事线")

    if args.check:
        ok = True
        if not bf.exists():
            print("缺 brief.md：先 --init")
            ok = False
        else:
            data = parse_yaml_block(bf.read_text(encoding="utf-8"))
            miss = [k for k in REQUIRED if not data.get(k)]
            if miss:
                print("brief.md 结论块缺项：%s" % "、".join(miss))
                ok = False
        if not isinstance(pj.get("style"), dict):
            print("project.json 还没有 style（未 --lock）")
            ok = False
        if not pj.get("narrative"):
            print("project.json 还没有 narrative（未 --lock）")
            ok = False
        if ((pj.get("gates") or {}).get("brief") or {}).get("status") != "passed":
            print("闸门 brief 还没通过")
            ok = False
        if not ok:
            sys.exit(1)
        print("创作简报已锁定且闸门已通过")

    if not (args.init or args.lock or args.check):
        st = (pj.get("gates") or {}).get("brief") or {}
        print("简报文件：%s" % ("有" if bf.exists() else "**没有**（先 --init）"))
        print("是否已锁定：%s" % ("是" if isinstance(pj.get("style"), dict) else "否（--lock）"))
        print("闸门 brief：%s" % st.get("status", "pending"))
        if isinstance(pj.get("style"), dict):
            print("  配方：%s  色彩：%s" % (pj["style"].get("preset") or "-", pj["style"].get("palette_name") or "-"))
        nar = pj.get("narrative") or {}
        if nar:
            print("  结构：%s  视角：%s" % (nar.get("structure"), nar.get("pov")))


if __name__ == "__main__":
    main()

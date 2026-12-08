#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""创作简报：先谈清楚"这条片是什么味道"，再动笔。素材不同，配方必须不同。

用法：
    python brief.py <project.json> --init      # 读素材，生成 brief.md（候选 + 推荐 + 混搭建议）
    python brief.py <project.json> --list      # 列出全部配方
    # 人跟客户谈完，改 brief.md 末尾的 yaml 块
    python brief.py <project.json> --lock      # 写进 project.json 的 style / narrative
    python brief.py <project.json>             # 看当前简报状态
    python brief.py <project.json> --check     # 必填项齐不齐，未锁定退出码 1

配方是起手式，不是模具：
    preset 支持三种写法——
        preset: migrant-father            # 单配方
        preset: migrant-father+farm-mother # 混搭：取前者情绪与色彩、后者镜头与音乐，母题合并
        preset: custom                    # 不用配方，film_look 必须自己写
    yaml 里的 palette / film_look / lens / mood / music / motion_amp / motion_prefer /
    motif / avoid 都会覆盖配方默认值。配方只是把"能谈的具体词"先摆上桌。
"""
import argparse
import json
import sys
from datetime import datetime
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
     ["warm_brown 暖褐", "cool_teal 冷青", "monochrome 黑白", "film_green 米白墨绿",
      "sunset_orange 土黄", "ink_blue 灰蓝", "dust_yellow 尘黄", "night_blue 夜蓝", "warm_ivory 象牙"]),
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
        for k in ("desc", "place", "props", "action", "subtitle", "note"):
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


def music_text(p):
    m = p.get("music") or {}
    return "%s，%s，约 %s BPM" % ("/".join(m.get("instruments") or ["钢琴"]),
                                 m.get("feel") or "克制", m.get("bpm") or 60)


def build_md(pj, facts, presets, ranked):
    title = pj.get("title") or "未命名项目"
    yrs = sorted([y for y in facts["years"] if isinstance(y, int)])
    span = ("%d - %d" % (yrs[0], yrs[-1])) if yrs else "未标注"
    lines = []
    A = lines.append
    A("# 创作简报 · %s" % title)
    A("")
    A("> 这份文件是**开工前必须谈完**的东西。填完末尾 yaml 再 `--lock`，之后所有分镜、提示词、配乐都按它走。")
    A("> 配方只是起手式：可以混搭（`a+b`）、可以完全不用（`custom`）、可以逐项覆盖。")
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
        A("| `%s` %s | %s | %s |" % (p["id"], p["name"], "、".join(hits) if hits else "无直接命中", p.get("emotion") or ""))
    A("")
    if ranked and ranked[0][0] == 0:
        A("> 三个候选都没命中关键词：说明素材里的特征还不够具体。**先回去补细节**——他具体干什么活、用什么工具、常去哪儿。")
        A("")
    A("### 混搭建议")
    A("")
    if len(ranked) >= 2 and ranked[1][0] > 0:
        a, b = ranked[0][2], ranked[1][2]
        A("命中分散在两类人身上时，可以混搭：`preset: %s+%s` —— 取 `%s` 的情绪与色彩，"
          "取 `%s` 的镜头与音乐，母题两边合并再挑。混搭只允许两级，再多就散。" % (a["id"], b["id"], a["id"], b["id"]))
    else:
        A("命中分散时可用 `preset: a+b` 混搭（前者给情绪与色彩，后者给镜头与音乐）；"
          "都不像就写 `preset: custom`，自己填 `film_look`。")
    A("")
    top = ranked[0][2] if ranked else presets["presets"][0]
    zero = bool(ranked) and ranked[0][0] == 0
    A("## 四、结论（改这里，然后 --lock）")
    A("")
    if zero:
        A("> **一个关键词都没命中。** 说明素材里的特征还不够具体，或这个人的活法不在现有配方里。")
        A("> 两条路：回去补细节（他具体干什么活、用什么工具、常去哪儿）后重跑 `--init`；")
        A("> 或者就用 `custom`，自己写一句 `film_look`。**不要为了省事硬套一个不像的。**")
        A("> 确实要先用推荐配方：把 `preset` 改成 `%s`。" % top["id"])
        A("")
    A("```yaml")
    A("# preset 三种写法：单个 / a+b 混搭 / custom（不用配方，film_look 必填）")
    A("preset: %s" % ("custom" if zero else top["id"]))
    A("tone: %s" % top["emotion"])
    A("structure: story_spine")
    A("pov: %s" % (top.get("narration", {}).get("pov") or "晚辈第三人称旁白"))
    A("music: %s" % music_text(top))
    A("pace: %s" % (top.get("narration", {}).get("pace") or "慢，单镜 7-9 秒"))
    A("palette: %s" % top.get("palette", "warm_brown"))
    A("motif: %s" % "、".join(top.get("motif") or []))
    A("avoid: 不要煽情配乐，不要慢动作哭戏，不要 AI 味旁白腔")
    if zero:
        A("# custom 必填：一句能指导画面的话（介质 / 色调 / 光线 / 颗粒）")
        A("# film_look: 自然光，稻草黄与旧蓝，轻微褪色，颗粒")
    else:
        A("# 下面几项可选，写了就覆盖配方默认值：")
        A("# film_look: %s" % (top.get("film_look") or ""))
        A("# lens: %s" % (top.get("lens") or ""))
        A("# mood: %s" % (top.get("mood") or ""))
    A("# motion_amp: 0.10            # 0.04 极静 ~ 0.16 明显")
    A("# motion_prefer: zoom_in,pan_left")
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


def pick(presets, pid):
    for p in presets["presets"]:
        if p["id"] == pid:
            return p
    sys.exit("未知配方：%s（用 --list 看全部）" % pid)


def split_mix(s):
    return [x.strip() for x in s.replace("，", ",").replace("+", ",").split(",") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", nargs="?", default="")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--lock", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--force", action="store_true", help="覆盖已存在的 brief.md")
    args = ap.parse_args()

    presets = load_presets()

    if args.list:
        print("共 %d 套配方（%d 组配色）\n" % (len(presets["presets"]), len(presets["palettes"])))
        for p in presets["presets"]:
            print("%-20s %-24s %s" % (p["id"], p["name"], "/".join((p.get("tags") or [])[:4])))
        print("\n混搭：preset: a+b（前者情绪与色彩，后者镜头与音乐）")
        print("自定义：preset: custom + 必填 film_look")
        return

    if not args.project:
        sys.exit("需要 project.json 路径（或先用 --list 看配方）")

    p = Path(args.project).resolve()
    if not p.exists():
        sys.exit("找不到 project.json：%s" % p)
    pj = json.loads(p.read_text(encoding="utf-8-sig"))
    root = p.parent
    bf = root / "brief.md"

    if args.init:
        if bf.exists() and not args.force:
            sys.exit("brief.md 已存在（要重写加 --force）：%s" % bf)
        facts = project_facts(pj, root)
        ranked = rank_presets(facts["text"], presets)
        bf.write_text(build_md(pj, facts, presets, ranked), encoding="utf-8")
        print("已生成：%s" % bf)
        hits = ranked[0][1] if ranked else []
        print("推荐配方：%s（命中：%s）" % (ranked[0][2]["id"], "、".join(hits) if hits else "无"))
        if not hits:
            print("一个关键词都没命中：结论块已默认 preset: custom。先补素材细节，或自己写 film_look。")
        if len(ranked) > 1 and ranked[1][0] > 0:
            print("可混搭：%s + %s" % (ranked[0][2]["id"], ranked[1][2]["id"]))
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

        pid = (data.get("preset") or "").strip()
        ids = split_mix(pid)
        if ids == ["custom"]:
            if not data.get("film_look"):
                sys.exit("preset: custom 必须自己写 film_look（一句给图像模型的风格句），否则等于没有风格。")
            base, second = None, None
        elif not ids:
            base, second = None, None
        else:
            base = pick(presets, ids[0])
            second = pick(presets, ids[1]) if len(ids) > 1 else None
            if len(ids) > 2:
                sys.exit("混搭最多两个配方：%s。再多风格会打架。" % pid)

        style = dict(pj.get("style") or {}) if isinstance(pj.get("style"), dict) else {}
        style["preset"] = pid
        style["presets"] = ids if ids != ["custom"] else []
        style["palette_name"] = data["palette"]
        style["palette"] = resolve_palette(presets, data["palette"])

        def first(*vals):
            for v in vals:
                if v:
                    return v
            return ""

        style["film_look"] = first(data.get("film_look"), base and base.get("film_look"), "纪实摄影，自然光，浅景深")
        style["lens"] = first(data.get("lens"), base and base.get("lens"), "35mm，中景为主")
        style["mood"] = first(data.get("mood"), base and base.get("mood"), "")

        m_src = second or base
        motion = dict((m_src or {}).get("motion") or (base or {}).get("motion") or {})
        if data.get("motion_amp"):
            try:
                motion["amp"] = float(data["motion_amp"])
            except ValueError:
                sys.exit("motion_amp 要写数字，如 0.10")
        if data.get("motion_prefer"):
            motion["prefer"] = [x.strip() for x in data["motion_prefer"].replace("，", ",").split(",") if x.strip()]
        style["motion"] = motion

        motif = [x.strip() for x in data["motif"].replace("，", "、").replace(",", "、").split("、") if x.strip()]
        if second:
            for m in second.get("motif") or []:
                if m not in motif:
                    motif.append(m)
        style["motif"] = motif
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
        pj["brief"] = {"file": "brief.md", "locked_at": datetime.now().strftime("%Y-%m-%d %H:%M")}

        p.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已写入 project.json：style / narrative / audio.bgm_style")
        print("  配方：%s" % (pid or "（未用）"))
        print("  风格句：%s" % style["film_look"])
        print("  镜头：%s" % style["lens"])
        print("  运镜：amp=%s  prefer=%s" % (motion.get("amp"), ",".join(motion.get("prefer") or [])))
        print("  色彩：%s" % data["palette"])
        print("  母题：%s" % "、".join(motif))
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
            s = pj["style"]
            print("  配方：%s  色彩：%s" % (s.get("preset") or "-", s.get("palette_name") or "-"))
            print("  风格句：%s" % (s.get("film_look") or "-"))
        nar = pj.get("narrative") or {}
        if nar:
            print("  结构：%s  视角：%s" % (nar.get("structure"), nar.get("pov")))


if __name__ == "__main__":
    main()

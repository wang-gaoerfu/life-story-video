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
MODIFIERS_FILE = KEY / "data" / "modifiers.json"

REQUIRED = ["scene", "tone", "structure", "pov", "music", "pace", "motif", "persona", "palette", "region"]

SCENES = {
    "retire": {
        "name": "退休 / 荣休",
        "hint": "单位退休、荣休仪式、退休宴上放",
        "target": 210, "aspect": "9:16",
        "end": "结尾：把工牌/工具交出去，或全家人一起吃饭",
        "structure": "career_arc",
    },
    "birthday": {
        "name": "寿宴 / 生日",
        "hint": "六十、七十、八十大寿，亲友在场",
        "target": 180, "aspect": "16:9",
        "end": "结尾：全家福 + 一句祝寿的话",
        "structure": "chronological",
    },
    "wedding": {
        "name": "金婚 / 结婚纪念",
        "hint": "结婚 30/40/50 年，子女操办",
        "target": 180, "aspect": "16:9",
        "end": "结尾：两张结婚照对照 + 一句对彼此说的话",
        "structure": "then_and_now",
    },
    "memorial": {
        "name": "追思 / 纪念",
        "hint": "告别仪式、周年追思，语气必须收着",
        "target": 240, "aspect": "16:9",
        "end": "结尾：一张安静的照片 + 名字与年份，不配欢快音乐",
        "structure": "chronological",
    },
    "family": {
        "name": "家族留存 / 口述史",
        "hint": "给后代留着看，不赶时间",
        "target": 300, "aspect": "16:9",
        "end": "结尾：家谱式的一串名字，或一句家训",
        "structure": "letter",
    },
}

# 退休这一代人真正的共同记忆不是职业，是时代。命中时代词时给对应配方加权。
ERA_TAGS = {
    "知青": ["farm-mother", "teacher-chalk", "substitute-teacher", "village-cadre"],
    "下乡": ["farm-mother", "village-vet", "substitute-teacher"],
    "三线": ["railway-1970s", "coal-miner", "sugar-mill", "quiet-scholar"],
    "支边": ["herder", "forestry", "railway-1970s"],
    "参军": ["veteran-olive", "army-then-farm"],
    "当兵": ["veteran-olive", "army-then-farm"],
    "恢复高考": ["teacher-chalk", "quiet-scholar", "doctor-white"],
    "下岗": ["railway-1970s", "textile-worker", "sugar-mill", "coal-miner",
             "mechanic-garage", "breakfast-stall", "migrant-city", "city-driver"],
    "改制": ["railway-1970s", "sugar-mill", "textile-worker", "mechanic-garage", "coal-miner"],
    "买断": ["railway-1970s", "textile-worker", "migrant-city", "breakfast-stall"],
    "乡镇企业": ["sugar-mill", "textile-worker", "mechanic-garage"],
    "供销社": ["grain-station", "corner-shop"],
    "粮票": ["grain-station", "corner-shop"],
    "包产到户": ["farm-mother", "migrant-father", "orchard-tea"],
    "打工潮": ["migrant-father", "migrant-city", "textile-worker"],
    "深圳": ["migrant-city", "merchant-90s"],
    "东北": ["railway-1970s", "coal-miner", "sugar-mill"],
    "上海": ["textile-worker", "grain-station", "city-driver"],
    "新疆": ["herder", "railway-1970s"],
    "北大荒": ["farm-mother", "forestry"],
}

STRUCTURES = {
    "career_arc": "职业线（入职 → 骨干/高光 → 退休交接），退休片最常用",
    "handover": "交接式（把工具/工牌/手艺交给下一个人），适合荣休仪式",
    "story_spine": "故事脊椎（Once upon a time / Every day / Until one day / Because of that / Until finally / Ever since）",
    "chronological": "顺年纪录（童年→求学→工作→家庭→现在），靠细节密度撑住",
    "then_and_now": "今昔对照（现在的一件物 → 过去的一个人 → 回到现在）",
    "three_act": "三幕（日常 → 断裂 → 重建）",
    "letter": "一封信念白（全片是写给某个人的话）",
}

def load_modifiers():
    """性格 / 地域修饰层。文件缺了也让人能跑，只是没有这一层。"""
    if MODIFIERS_FILE.exists():
        try:
            d = json.loads(MODIFIERS_FILE.read_text(encoding="utf-8"))
            if d.get("regions") and d.get("personas"):
                return d
        except Exception:
            pass
    return {"regions": {"other": {"name": "不确定", "tags": [], "look": "", "props": [],
                                  "light": "", "palette_hint": "", "speech": ""}},
            "personas": {"other": {"name": "不确定", "tags": [], "gesture": "",
                                   "camera": "", "avoid": "", "voice": ""}}}


MODIFIERS = load_modifiers()
REGIONS = MODIFIERS["regions"]
PERSONAS = MODIFIERS["personas"]


def _clean_negation(text, tags):
    """把"不着急""没脾气""不算热闹"这类否定说法挖掉，避免把否定当肯定。

    只做最朴素的前缀判断，不做句法分析；漏判顶多退回 other，不会反向误判。
    """
    out = text
    for t in tags:
        for neg in ("从不", "从来不", "不太", "不算", "不", "没", "没有", "别"):
            out = out.replace(neg + t, "＿" * (len(neg) + len(t)))
    return out


def suggest_region(text):
    """按地名/生活场景词猜地域，猜不出就返回 other。"""
    best, best_hits = "other", []
    all_tags = [t for r in REGIONS.values() for t in (r.get("tags") or [])]
    body = _clean_negation(text, all_tags)
    for key, r in REGIONS.items():
        if key == "other":
            continue
        hits = [t for t in r.get("tags") or [] if t and t in body]
        if len(hits) > len(best_hits):
            best, best_hits = key, hits
    return best, best_hits


def suggest_persona(text):
    best, best_hits = "other", []
    all_tags = [t for p in PERSONAS.values() for t in (p.get("tags") or [])]
    body = _clean_negation(text, all_tags)
    for key, p in PERSONAS.items():
        if key == "other":
            continue
        hits = [t for t in p.get("tags") or [] if t and t in body]
        if len(hits) > len(best_hits):
            best, best_hits = key, hits
    return best, best_hits


QUESTIONS = [
    ("scene", "用途与场合", "这条片在哪儿放？（决定时长、画幅、结尾怎么收）",
     [k for k in SCENES]),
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
    ("persona", "人物气质", "他/她是个什么样的人？写看得见的行为，不写形容词（\"话少，手上有劲，跟人说话先递烟\"好过\"勤劳朴实\"）",
     ["话少，手上有劲，说话带点方言", "爱笑，嗓门大，见谁都招呼",
      "板正，衣服永远扣到最上面一颗", "急脾气，做事快，嘴上不饶人",
      "慢性子，爱琢磨，东西坏了先自己修"]),
    ("region", "地域", "他这一辈子主要在哪儿过？（决定房子长什么样、光是什么色、桌上摆什么）",
     [k for k in REGIONS]),
    ("persona_kind", "性格类型（可选）", "上面那条`persona`想选个现成的模板，就写 persona_kind（不写按 other 处理）",
     [k for k in PERSONAS]),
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
    """关键词打分：长词权重高，单字降权；命中时代词（知青/下岗/三线…）额外加权。"""
    scored = []
    for p in presets["presets"]:
        hits, score = [], 0.0
        for t in p.get("tags") or []:
            if not t or t not in text:
                continue
            w = 1.0 if len(t) >= 2 else 0.4
            hits.append(t)
            score += w
        era = [e for e in ERA_TAGS if e in text and p["id"] in ERA_TAGS[e]]
        score += 2.0 * len(era)
        scored.append((score, hits + era, p))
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
    # 时长预算：先算出"这条片大概要几镜、每镜几个字"，谈故事时就有硬约束
    scn0 = SCENES.get((pj.get("brief") or {}).get("scene") or "retire", SCENES["retire"])
    tgt = int(scn0.get("target") or 180)
    sec_per_shot = 8.0
    wps = 4.5
    shots = max(6, int(round(tgt / sec_per_shot)))
    per_shot = int(sec_per_shot * wps)
    have = len([s for s in facts["scenes"] if s.get("type") not in ("title", "endcard")])
    A("- 时长预算：按「%s」的建议 %d 分钟、单镜 %.0f 秒算 → 约 **%d 镜**，每镜旁白 %d-%d 字"
      % (scn0["name"], tgt // 60, sec_per_shot, shots, per_shot - 4, per_shot + 4))
    if have and have < shots * 0.6:
        A("  （现在只有 %d 个镜头，讲不满这个时长；要么加节点，要么把时长压短）" % have)
    elif have > shots * 1.4:
        A("  （现在有 %d 个镜头，超过预算：单镜会短到 5 秒以下，观众跟不上）" % have)
    budget_sec = facts["target"] or SCENES["retire"]["target"]
    budget_shots = max(6, int(round(budget_sec * 4.5 / 34)))
    A("- 时长预算：按 %d 秒（%d 分钟）算，约 %d 镜、每镜 30-38 字旁白（中文 4.5 字/秒）"
      % (budget_sec, max(1, budget_sec // 60), budget_shots))
    real_shots = len([s for s in facts["scenes"] if s.get("type") not in ("title", "endcard")])
    if real_shots:
        gap = real_shots - budget_shots
        if abs(gap) >= max(2, budget_shots * 0.25):
            A("- 现有分镜 %d 镜，与预算差 %+d 镜：%s"
              % (real_shots, gap,
                 "镜数偏少，单镜会被拉长，要考虑加事或加空镜" if gap < 0 else "镜数偏多，每镜只剩 4 秒左右，观众跟不上"))
    A("")
    zero = bool(ranked) and ranked[0][0] == 0
    reg_guess, reg_hits = suggest_region(facts["text"])
    pk_guess, pk_hits = suggest_persona(facts["text"])
    A("## 二、必须谈清楚的%d件事" % len(QUESTIONS))
    A("")
    A("每一条都给了候选。**推荐值在最后**，但推荐只是起点——素材里有更硬的东西时，以素材为准。")
    A("")
    A("> 脚本按素材猜了两项：地域 `%s`%s；性格 `%s`%s。猜错直接在结论块改。"
      % (reg_guess, "（命中：%s）" % "、".join(reg_hits) if reg_hits else "（无命中）",
         pk_guess, "（命中：%s）" % "、".join(pk_hits) if pk_hits else "（无命中）"))
    A("")
    for i, (key, name, q, opts) in enumerate(QUESTIONS, 1):
        A("### %d. %s" % (i, name))
        A("")
        A(q)
        A("")
        for o in opts:
            if key == "scene":
                s = SCENES[o]
                A("- `%s` %s — %s；建议 %d 分钟、%s" % (o, s["name"], s["hint"], s["target"] // 60, s["aspect"]))
            elif key == "structure":
                A("- `%s` — %s" % (o, STRUCTURES[o]))
            elif key == "region":
                r = REGIONS[o]
                if o == "other":
                    A("- `other` 不确定 / 不强调地域")
                else:
                    A("- `%s` %s — %s；画面里常见：%s" % (
                        o, r["name"], r.get("look") or "", "、".join(r.get("props") or []) or "—"))
            elif key == "persona_kind":
                p = PERSONAS[o]
                if o == "other":
                    A("- `other` 不套模板，按上面 `persona` 自己写的来")
                else:
                    A("- `%s` %s — %s" % (o, p["name"], p.get("gesture") or ""))
            else:
                A("- %s" % o)
        if not opts:
            A("- （从照片和口述里挑，必须是能被拍出来的东西）")
        A("")
    zero = bool(ranked) and ranked[0][0] == 0
    reg_guess, reg_hits = suggest_region(facts["text"])
    pk_guess, pk_hits = suggest_persona(facts["text"])
    A("## 二、必须谈清楚的%d件事" % len(QUESTIONS))
    A("")
    A("每一条都给了候选。**推荐值在最后**，但推荐只是起点——素材里有更硬的东西时，以素材为准。")
    A("")
    A("> 脚本按素材猜了两项：地域 `%s`%s；性格 `%s`%s。猜错直接在结论块改。"
      % (reg_guess, "（命中：%s）" % "、".join(reg_hits) if reg_hits else "（无命中）",
         pk_guess, "（命中：%s）" % "、".join(pk_hits) if pk_hits else "（无命中）"))
    A("")
    if zero:
        A("## 三、通用备选（素材里一个特征词都没命中）")
        A("")
        A("下面三套是退休片里最常见的三类人。**它们不是推荐**，只是给你一个参考坐标，看看像不像。")
        A("")
    else:
        A("## 三、推荐（基于素材关键词 + 时代词，只作参考）")
        A("")
    A("| 配方 | 命中关键词 | 为什么适合 |")
    A("|---|---|---|")
    for n, hits, p in ranked[:3]:
        A("| `%s` %s | %s | %s |" % (p["id"], p["name"], "、".join(hits) if hits else "无直接命中", p.get("emotion") or ""))
    A("")
    if zero:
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
    A("# scene: retire 退休/荣休 | birthday 寿宴 | wedding 金婚 | memorial 追思 | family 家族留存")
    A("scene: retire")
    A("# preset 三种写法：单个 / a+b 混搭 / custom（不用配方，film_look 必填）")
    A("preset: %s" % ("custom" if zero else top["id"]))
    if zero:
        A("# 下面每项都得自己写。抄一个不像的配方，比空着更糟。")
        A("tone: ")
        A("structure: %s" % SCENES["retire"]["structure"])
        A("pov: ")
        A("music: ")
        A("pace: 慢，单镜 7-9 秒")
        A("palette: ")
        A("motif: ")
        A("persona: ")
        A("region: ")
        A("persona_kind: other")
    else:
        A("tone: %s" % top["emotion"])
        A("structure: %s" % SCENES["retire"]["structure"])
        A("pov: %s" % (top.get("narration", {}).get("pov") or "晚辈第三人称旁白"))
        A("music: %s" % music_text(top))
        A("pace: %s" % (top.get("narration", {}).get("pace") or "慢，单镜 7-9 秒"))
        A("palette: %s" % top.get("palette", "warm_brown"))
        A("motif: %s" % "、".join(top.get("motif") or []))
        A("persona: 话少，手上有劲，说话带点方言")
        A("region: %s" % reg_guess)
        A("persona_kind: %s" % pk_guess)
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
    if p.is_dir():
        p = p / "project.json"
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
        if hits:
            print("推荐配方：%s（命中：%s）" % (ranked[0][2]["id"], "、".join(hits)))
            if len(ranked) > 1 and ranked[1][0] > 0:
                print("可混搭：%s + %s" % (ranked[0][2]["id"], ranked[1][2]["id"]))
        else:
            print("一个关键词都没命中：结论块已留空，等你自己写（或补素材细节后重跑 --init）")
        print("\n下一步：把「必须谈清楚的%d件事」逐条和客户过，改末尾 yaml，再 --lock" % len(QUESTIONS))

    if args.lock:
        if not bf.exists():
            sys.exit("还没有 brief.md，先 --init")
        data = parse_yaml_block(bf.read_text(encoding="utf-8"))
        miss = [k for k in REQUIRED if not data.get(k)]
        if miss:
            sys.exit("结论块缺项：%s\n%d 项必须都写，不能留空——留空等于把选择权丢给模板。"
                     % ("、".join(miss), len(REQUIRED)))
        if data.get("structure") and data["structure"] not in STRUCTURES:
            sys.exit("未知 structure：%s（可选：%s）" % (data["structure"], "、".join(STRUCTURES)))
        if data["scene"] not in SCENES:
            sys.exit("未知 scene：%s（可选：%s）" % (data["scene"], "、".join(SCENES)))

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

        # 地域修饰层：决定屋子长什么样、光什么色、桌上摆什么
        rid = (data.get("region") or "other").strip()
        if rid not in REGIONS:
            sys.exit("未知 region：%s（可选：%s）" % (rid, "、".join(REGIONS)))
        r = REGIONS[rid]
        style["region"] = {"id": rid, "name": r["name"], "look": r.get("look") or "",
                           "props": r.get("props") or [], "light": r.get("light") or "",
                           "speech": r.get("speech") or ""}
        if r.get("palette_hint") and not data.get("palette"):
            style["palette_name"] = r["palette_hint"]

        pj["style"] = style
        pk = (data.get("persona_kind") or "other").strip()
        if pk not in PERSONAS:
            sys.exit("未知 persona_kind：%s（可选：%s）" % (pk, "、".join(PERSONAS)))
        per = PERSONAS[pk]
        pj["narrative"] = {
            "structure": data["structure"],
            "tone": data["tone"],
            "pov": data["pov"],
            "pace": data["pace"],
            "persona": [x.strip() for x in data["persona"].replace("，", "、").replace(",", "、").split("、") if x.strip()],
            "persona_kind": pk,
            "persona_hint": {"name": per["name"], "gesture": per.get("gesture") or "",
                             "camera": per.get("camera") or "", "avoid": per.get("avoid") or "",
                             "voice": per.get("voice") or ""},
        }
        pj.setdefault("audio", {})
        if isinstance(pj["audio"], dict):
            pj["audio"]["bgm_style"] = data["music"]
        scn = SCENES[data["scene"]]
        pj["brief"] = {
            "file": "brief.md",
            "locked_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "scene": data["scene"],
            "scene_name": scn["name"],
            "suggest_seconds": scn["target"],
            "suggest_aspect": scn["aspect"],
            "suggest_end": scn["end"],
        }
        # --lock 本身就是「客户已确认简报」，顺手把第一道闸门过掉，省一次调用
        gates = pj.setdefault("gates", {})
        gates["brief"] = {"status": "passed",
                          "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                          "note": "brief.py --lock"}
        p.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已写入 project.json：style / narrative / audio.bgm_style / brief.scene_profile")
        print("  场合：%s（建议 %d 分钟、%s）" % (scn["name"], scn["target"] // 60, scn["aspect"]))
        print("  结尾建议：%s" % scn["end"])
        print("  配方：%s" % (pid or "（未用）"))
        print("  风格句：%s" % style["film_look"])
        print("  镜头：%s" % style["lens"])
        print("  运镜：amp=%s  prefer=%s" % (motion.get("amp"), ",".join(motion.get("prefer") or [])))
        print("  色彩：%s" % data["palette"])
        print("  地域：%s（%s）" % (r["name"], "、".join(r.get("props") or []) or "不加额外道具"))
        print("  性格：%s（%s）" % (per["name"], per.get("gesture") or "按 persona 自述"))
        print("  母题：%s" % "、".join(motif))
        print("\n第一道闸门 brief 已自动过。下一步：写故事线 → checkpoint.py --pass story")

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
            if nar.get("persona"):
                print("  人物气质：%s" % "、".join(nar["persona"]))
            rg = (s.get("region") or {}) if isinstance(pj.get("style"), dict) else {}
            if rg.get("name"):
                print("  地域：%s（%s）" % (rg["name"], "、".join(rg.get("props") or []) or "—"))
            ph = nar.get("persona_hint") or {}
            if ph.get("name"):
                print("  性格：%s" % ph["name"])
        br = pj.get("brief") or {}
        if br.get("scene"):
            print("  场合：%s  建议：%d 分钟 / %s" % (br.get("scene_name"), (br.get("suggest_seconds") or 180) // 60,
                                                   br.get("suggest_aspect") or "9:16"))


if __name__ == "__main__":
    main()

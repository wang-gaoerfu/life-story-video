#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 project.json 导出成剪映（JianYing Pro）草稿，交给剪辑师/客户继续改。

用法：
    python export_jianying.py <project.json>
    python export_jianying.py <project.json> --out "D:/剪映草稿"
    python export_jianying.py <project.json> --from-draft "D:/某草稿/draft_content.json"
    python export_jianying.py <project.json> --check

产出：
    <out>/<片名>/draft_content.json
    <out>/<片名>/draft_meta_info.json
    <out>/<片名>/README.txt          # 导入说明与已知限制

重要：
    剪映草稿格式没有官方文档，且随版本变化。本脚本按 5.9 / 6.x 常见结构生成，
    **不能保证每个版本都能直接打开**。如果打不开：
    1) 用 --from-draft 指一份你能正常打开的草稿，脚本会复用它的版本与平台字段；
    2) 或者按 README.txt 里写的方式做字段 diff。
"""
import argparse
import json
import re
import sys
import time
import uuid
import wave
from pathlib import Path

US = 1_000_000  # 剪映时间单位：微秒


def uid():
    return str(uuid.uuid4()).upper()


def us(sec):
    return int(round(float(sec) * US))


def wav_seconds(p):
    try:
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0


def clean_name(s):
    return re.sub(r'[\\/:*?"<>|]', "_", s or "life_story")


def find_font():
    for p in ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
              "C:/Windows/Fonts/simhei.ttf",
              "/System/Library/Fonts/PingFang.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
        if Path(p).exists():
            return p
    return None


DATA = Path(__file__).resolve().parent.parent / "data" / "style-presets.json"


def hex2rgb(s, default):
    try:
        s = (s or "").lstrip("#")
        if len(s) == 6:
            return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        pass
    return default


def resolve_palette(pj):
    """标题卡取 style.palette：先看项目里写死的 hex，再按配色名去 style-presets.json 查。"""
    st = pj.get("style") if isinstance(pj.get("style"), dict) else {}
    pal = st.get("palette") if isinstance(st.get("palette"), dict) else {}
    if not pal:
        name = st.get("palette_id") or st.get("palette")
        if isinstance(name, str) and DATA.exists():
            try:
                data = json.loads(DATA.read_text(encoding="utf-8"))
                pal = (data.get("palettes") or {}).get(name) or {}
            except Exception:
                pal = {}
    return {"bg": hex2rgb(pal.get("card_bg") or pal.get("bg"), (20, 16, 12)),
            "title": hex2rgb(pal.get("title") or pal.get("card_title"), (242, 230, 210)),
            "sub": hex2rgb(pal.get("subtitle") or pal.get("card_sub"), (227, 211, 180))}


def make_card(path, W, H, title, sub, pal=None):
    """生成一张暗色标题卡，让剪映里的视频轨不留空档。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    pal = pal or {}
    img = Image.new("RGB", (W, H), pal.get("bg", (20, 16, 12)))
    d = ImageDraw.Draw(img)
    fp = find_font()
    try:
        f1 = ImageFont.truetype(fp, int(W * 0.075)) if fp else ImageFont.load_default()
        f2 = ImageFont.truetype(fp, int(W * 0.030)) if fp else ImageFont.load_default()
    except Exception:
        f1 = f2 = ImageFont.load_default()
    cy = H // 2
    if title:
        w = d.textlength(title, font=f1)
        d.text(((W - w) / 2, cy - int(W * 0.075)), title, font=f1, fill=pal.get("title", (242, 230, 210)))
    if sub:
        for i, line in enumerate(sub.split("\n")):
            w = d.textlength(line, font=f2)
            d.text(((W - w) / 2, cy + int(W * 0.02) + i * int(W * 0.05)), line,
                   font=f2, fill=pal.get("sub", (227, 211, 180)))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


# ---------------- 基础物料 ----------------

def m_speed():
    return {"curve_speed": None, "id": uid(), "mode": 0, "speed": 1.0, "type": "speed"}


def m_placeholder():
    return {"error_reason": 0, "error_status": 0, "id": uid(), "meta_type": 0,
            "res_path": "", "type": 0}


def m_canvas():
    return {"album_image": "", "blur": 0.0, "color": "", "id": uid(), "image": "",
            "image_id": "", "image_name": "", "source_platform": 0, "team_id": "",
            "type": "canvas_color"}


def m_sound_channel():
    return {"audio_channel_mapping": 0, "id": uid(), "is_config_open": False, "type": ""}


def m_video(name, path, width, height, duration, is_photo=False):
    return {
        "aigc_type": "none", "audio_fade": None, "category_id": "", "category_name": "local",
        "check_flag": 63487,
        "crop": {"lower_left_x": 0.0, "lower_left_y": 1.0, "lower_right_x": 1.0,
                 "lower_right_y": 1.0, "upper_left_x": 0.0, "upper_left_y": 0.0,
                 "upper_right_x": 1.0, "upper_right_y": 0.0},
        "crop_ratio": "free", "crop_scale": 1.0, "duration": us(duration),
        "height": height, "width": width,
        "id": uid(), "local_material_id": "", "material_id": uid(),
        "material_name": name, "media_path": "", "path": path,
        "type": "photo" if is_photo else "video",
        "has_audio": not is_photo, "extra_type_option": 0, "formula_id": "", "freeze": None,
        "intensifies_audio_path": "", "intensifies_path": "", "is_ai_generate_content": False,
        "is_copyright": False, "is_text_edit_overdub": False, "is_unified_beauty_mode": False,
        "local_id": "",
        "matting": {"flag": 0, "has_balance": False, "has_mask": False, "path": "",
                    "picture_from": "none", "picture_set_category_id": "",
                    "picture_set_category_name": "", "request_id": "", "type": 0},
        "beauty_body_auto": {"blush": 0.0, "eye": 0.0, "face": 0.0, "height": 0.0, "lipstick": 0.0,
                             "shape": 0.0, "slim": 0.0, "smooth": 0.0, "wrinkle": 0.0},
        "beauty_body_extra": {"manually": None},
        "beauty_face_auto": {"aegyo_smile": 0.0, "blusher": 0.0, "brighten_eye": 0.0,
                             "clarity": 0.0, "contour": 0.0, "delete_wrinkle": 0.0,
                             "eye_bag": 0.0, "filter_id": "", "filter_name": "",
                             "filter_style": "", "lips": 0.0, "lipstick": 0.0,
                             "mouth": 0.0, "nasolabial": 0.0, "not_auto": 0.0,
                             "pupil": 0.0, "smart_beauty": 0.0, "smooth": 0.0,
                             "super_man": 0.0, "teeth": 0.0, "whitening": 0.0},
        "beauty_face_extra": {"beauty_preset_id": "", "beauty_preset_name": "",
                              "manually": None},
        "beauty_face_realtime": {"blush": 0.0, "brighten_eye": 0.0, "clarity": 0.0,
                                 "contour": 0.0, "delete_wrinkle": 0.0, "eye_bag": 0.0,
                                 "face_smooth": 0.0, "lips": 0.0, "mouth": 0.0,
                                 "nasolabial": 0.0, "pupil": 0.0, "smooth": 0.0,
                                 "teeth": 0.0, "whitening": 0.0},
        "multi_camera_group_id": "", "object_locked": None, "origin_material_id": "",
        "picture_from": "none", "picture_set_category_id": "",
        "picture_set_category_name": "", "request_id": "", "reverse_path": "",
        "smart_motion": None, "source_platform": 0,
        "stable": {"matrix_path": "", "time_range": None, "stable_level": 0},
        "team_id": "",
        "video_algorithm": {"algorithms": [], "complement_frame_config": None,
                            "deflicker": None, "color_enhance": None,
                            "noise_reduction": None, "quality_enhance": None,
                            "reverse": False, "smart_complement_frame": None,
                            "super_resolution": None, "video_mattings": [],
                            "ai_effect": None},
    }


def m_audio(name, path, duration):
    return {
        "app_id": 0, "category_id": "", "category_name": "", "check_flag": 1,
        "effect_id": "", "id": uid(), "intensifies_path": "", "is_ai_clone_tone": False,
        "is_text_edit_overdub": False, "is_ugc": False, "local_material_id": "",
        "music_id": "", "name": name, "path": path, "query": "", "request_id": "",
        "resource_id": "", "source_platform": 0, "team_id": "", "text_id": "",
        "tone_category_id": "", "tone_category_name": "", "tone_effect_id": "",
        "tone_effect_name": "", "tone_platform": "", "tone_second_category_id": "",
        "tone_second_category_name": "", "tone_speaker": "", "tone_type": "",
        "type": "extract", "video_id": "", "way": "", "duration": us(duration),
        "mock_tone_speaker": "", "package_id": "",
    }


def m_text(content, size=15.0, color="#FFFFFF", bold=False):
    style = {
        "fill": {"alpha": 1.0, "content": {"render_type": "solid", "solid": {"color": [1.0, 1.0, 1.0]}}},
        "range": [0, max(1, len(content))],
        "size": size,
        "bold": bold,
        "italic": False,
        "underline": False,
        "strokes": [{"content": {"render_type": "solid", "solid": {"color": [0.0, 0.0, 0.0]}},
                     "width": 0.06}],
        "font": {"id": "", "path": ""},
    }
    content_json = json.dumps({"text": content, "styles": [style]}, ensure_ascii=False)
    return {
        "add_type": 0, "alignment": 1, "background_alpha": 1.0, "background_color": "",
        "bold_width": 0.0, "border_alpha": 1.0, "border_color": color, "border_width": 0.08,
        "check_flag": 7, "combo_info": None, "content": content_json,
        "fixed_height": False, "fixed_width": False, "font_category_id": "",
        "font_category_name": "", "font_id": "", "font_name": "", "font_path": "",
        "font_resource_id": "", "font_size": size, "font_source_platform": 0,
        "font_team_id": "", "font_title": "none", "font_url": "", "fonts": [],
        "force_apply_line_max_width": False, "global_alpha": 1.0, "group_id": "",
        "has_shadow": True, "id": uid(), "initial_scale": 1.0, "inner_padding": -1.0,
        "is_rich_text": False, "italic_degree": 0, "ktv_color": "", "language": "",
        "layer_weight": 1, "letter_spacing": 0.0, "line_feed": 1, "line_max_width": 0.82,
        "line_spacing": 0.02, "multi_language_current": "none", "name": "",
        "original_size": [], "preset_category": "", "preset_category_id": "",
        "preset_has_set_alignment": False, "preset_id": "", "preset_index": 0,
        "preset_name": "", "recognize_type": 0, "relevance_segment": [],
        "shadow_alpha": 0.9, "shadow_angle": -45.0, "shadow_color": "#000000",
        "shadow_distance": 5.0, "shadow_point": {"x": 0.636, "y": -0.636},
        "shadow_smoothing": 0.45, "shape_clip_x": False, "shape_clip_y": False,
        "style_name": "", "sub_type": 0, "subtitle_keywords": None,
        "subtitle_template_original_fontsize": 0.0, "text_alpha": 1.0, "text_color": color,
        "text_curve": None, "text_preset_resource_id": "", "text_size": 30,
        "text_to_audio_ids": [], "tts_auto_update": False, "type": "subtitle",
        "typesetting": 0, "underline": False, "underline_offset": 0.22,
        "underline_width": 0.05, "use_effect_default_color": True,
        "words": {"end_time": [], "start_time": [], "text": []},
    }


def seg(material_id, start, duration, extra_refs, is_audio=False, is_text=False, volume=1.0):
    return {
        "caption_info": None, "cartoon": False,
        "clip": {"alpha": 1.0, "flip": {"horizontal": False, "vertical": False},
                 "rotation": 0.0, "scale": {"x": 1.0, "y": 1.0},
                 "transform": {"x": 0.0, "y": 0.0}},
        "common_keyframes": [], "enable_adjust": True, "enable_color_correct_adjust": False,
        "enable_color_curves": True, "enable_color_match_adjust": False,
        "enable_color_wheels": True, "enable_lut": True, "enable_smart_color_adjust": False,
        "extra_material_refs": extra_refs, "group_id": "",
        "hdr_settings": {"intensity": 1.0, "mode": 1, "nits": 1000},
        "id": uid(), "intensifies_audio": False, "is_placeholder": False,
        "is_tone_modify": False, "keyframe_refs": [], "last_nonzero_volume": volume,
        "material_id": material_id, "render_index": 0,
        "responsive_layout": {"enable": False, "horizontal_pos_layout": 0,
                              "size_layout": 0, "target_follow": 0,
                              "vertical_pos_layout": 0},
        "reverse": False,
        "source_timerange": {"duration": us(duration), "start": 0},
        "speed": 1.0,
        "target_timerange": {"duration": us(duration), "start": us(start)},
        "template_id": "", "template_scene": "default", "track_attribute": 0,
        "track_render_index": 0,
        "uniform_scale": {"on": True, "value": 1.0},
        "visible": True, "volume": volume,
    }


def track(kind, segments, name=""):
    return {"attribute": 0, "flag": 0, "id": uid(), "is_default_name": not bool(name),
            "name": name, "segments": segments, "type": kind}


# ---------------- 时间线 ----------------

def plan_scenes(pj, root):
    """按 render.py 的规则算每镜时长，返回 [(scene, start, dur, events)]。"""
    aud = pj.get("audio", {})
    narr_delay = float(aud.get("narration_delay", 0.3))
    line_gap = float(aud.get("line_gap", 0.45))
    out, cursor = [], 0.0
    for i, sc in enumerate(pj.get("scenes", []), 1):
        sid = sc.get("id") or "s%02d" % i
        events, t = [], narr_delay
        nar = sc.get("narration")
        if nar:
            p = root / nar
            if p.exists():
                d = wav_seconds(p)
                events.append(("narration", t, d, p, sc.get("subtitle") or ""))
                t += d + line_gap
        for line in sc.get("dialogue", []) or []:
            p = root / (line.get("src") or "")
            if p.exists():
                d = wav_seconds(p)
                txt = ("%s：%s" % (line.get("speaker"), line.get("text"))) if line.get("speaker") else (line.get("text") or "")
                events.append(("dialogue", t, d, p, txt))
                t += d + float(line.get("gap", line_gap))
        dur = sc.get("duration")
        dur = float(dur) if dur else (t + 0.35 if events else 4.0)
        dur = max(dur, 3.0)
        if events and t + 0.15 > dur:
            dur = t + 0.15
        out.append((sc, cursor, round(dur, 3), events))
        cursor += dur
    return out, round(cursor, 3)


# ---------------- 生成 ----------------

def build(pj, root, base=None, assets_dir=None):
    canvas = pj.get("canvas", {})
    W, H = int(canvas.get("width", 1080)), int(canvas.get("height", 1920))
    fps = float(canvas.get("fps", 25))
    plan, total = plan_scenes(pj, root)

    mats = {"videos": [], "audios": [], "texts": [], "speeds": [], "placeholders": [],
            "canvases": [], "sound_channel_mappings": []}
    v_track, a_track, t_track = [], [], []
    muted = []

    for sc, start, dur, events in plan:
        sid = sc.get("id")
        typ = sc.get("type", "photo")

        # ---- 画面 ----
        if typ in ("title", "endcard"):
            title = sc.get("card_title") or pj.get("title") or ""
            sub = sc.get("card_sub") or ""
            card = None
            if assets_dir is not None:
                card = make_card(assets_dir / ("%s_card.png" % sid), W, H, title, sub,
                                 resolve_palette(pj))
            if card and card.exists():
                mat = m_video(card.name, str(card).replace("\\", "/"), W, H, dur, is_photo=True)
                mats["videos"].append(mat)
                sp, ph, cv, scm = m_speed(), m_placeholder(), m_canvas(), m_sound_channel()
                mats["speeds"].append(sp)
                mats["placeholders"].append(ph)
                mats["canvases"].append(cv)
                mats["sound_channel_mappings"].append(scm)
                v_track.append(seg(mat["id"], start, dur,
                                   [sp["id"], ph["id"], cv["id"], scm["id"]]))
                muted.append("%s 标题卡：已生成静态卡图（%s），文字要改请在剪映里换图" % (sid, card.name))
            else:
                txt = title if not sub else "%s\n%s" % (title, sub)
                tm = m_text(txt, size=24.0, bold=True)
                mats["texts"].append(tm)
                t_track.append(seg(tm["id"], start, dur, [], is_text=True))
                muted.append("%s 标题卡：无 Pillow，降级为文字段，视频轨此处会空一镜" % sid)
        else:
            src = sc.get("src")
            p = root / (src or "")
            if not src or not p.exists():
                muted.append("%s 素材缺失（%s），已跳过画面" % (sid, src))
            else:
                is_photo = typ in ("photo", "image")
                mat = m_video(p.name, str(p).replace("\\", "/"), W, H, dur, is_photo)
                mats["videos"].append(mat)
                sp, ph, cv, scm = m_speed(), m_placeholder(), m_canvas(), m_sound_channel()
                mats["speeds"].append(sp)
                mats["placeholders"].append(ph)
                mats["canvases"].append(cv)
                mats["sound_channel_mappings"].append(scm)
                v_track.append(seg(mat["id"], start, dur,
                                   [sp["id"], ph["id"], cv["id"], scm["id"]]))

        # ---- 声音 ----
        for kind, t0, d, path, _txt in events:
            am = m_audio(path.name, str(path).replace("\\", "/"), d)
            mats["audios"].append(am)
            sp, scm = m_speed(), m_sound_channel()
            mats["speeds"].append(sp)
            mats["sound_channel_mappings"].append(scm)
            a_track.append(seg(am["id"], start + t0, d, [sp["id"], scm["id"]],
                               is_audio=True, volume=1.0))

        # ---- 字幕 ----
        for kind, t0, d, _p, txt in events:
            if not txt:
                continue
            tm = m_text(txt, size=8.0)
            mats["texts"].append(tm)
            t_track.append(seg(tm["id"], start + t0, d, [], is_text=True))

    # BGM：剪映不能循环，按总长重复片段铺满
    bgm_rel = pj.get("audio", {}).get("bgm")
    if bgm_rel:
        bp = root / bgm_rel
        if bp.exists():
            bd = wav_seconds(bp) or 30.0
            if bd <= 0.1:
                bd = 30.0
            t = 0.0
            while t < total - 0.05:
                d = min(bd, total - t)
                am = m_audio(bp.name, str(bp).replace("\\", "/"), d)
                mats["audios"].append(am)
                sp, scm = m_speed(), m_sound_channel()
                mats["speeds"].append(sp)
                mats["sound_channel_mappings"].append(scm)
                a_track.append(seg(am["id"], t, d, [sp["id"], scm["id"]],
                                   is_audio=True, volume=0.2))
                t += d
            muted.append("BGM 已按 %.1f 秒循环铺满，音量 0.2，淡入淡出需在剪映里加" % bd)
        else:
            muted.append("BGM 缺失（%s），未放入草稿" % bgm_rel)

    tracks = []
    if v_track:
        tracks.append(track("video", v_track, "画面"))
    if a_track:
        tracks.append(track("audio", a_track, "旁白与BGM"))
    if t_track:
        tracks.append(track("text", t_track, "字幕"))

    content = {
        "canvas_config": {"height": H, "width": W, "ratio": "original"},
        "color_space": 0,
        "config": {
            "adjust_max_index": 1, "attachment_info": [], "combination_max_index": 1,
            "export_range": None, "extract_audio_last_index": 1, "lyrics_recognition_id": "",
            "lyrics_sync": True, "lyrics_taskinfo": [], "maintrack_adsorb": True,
            "material_save_mode": 0, "multi_language_current": "none",
            "multi_language_list": [], "multi_language_main": "none",
            "multi_language_mode": "none", "original_sound_last_index": 1,
            "record_audio_last_index": 1, "sticker_max_index": 1,
            "subtitle_keywords_config": None, "subtitle_recognition_id": "",
            "subtitle_sync": True, "subtitle_taskinfo": [], "system_font_list": [],
            "video_mute": False, "zoom_info_params": None,
        },
        "duration": us(total),
        "fps": fps,
        "free_render_index_mode_on": False,
        "group_container": None,
        "id": uid(),
        "keyframe_graph_list": [],
        "keyframes": {"adjusts": [], "audios": [], "effects": [], "filters": [],
                      "handwrites": [], "stickers": [], "texts": [], "videos": []},
        "last_modified_platform": {
            "app_id": 359289, "app_source": "lv", "app_version": "5.9.0",
            "device_id": uid(), "hard_disk_id": uid(), "mac_address": "000000000000",
            "os": "windows", "os_version": "10.0",
        },
        "materials": {
            "audios": mats["audios"], "canvases": mats["canvases"], "drafts": [],
            "effects": [], "filters": [], "handwrites": [], "images": [], "masks": [],
            "sounds": [], "stickers": [], "texts": mats["texts"], "transitions": [],
            "video_effects": [], "video_trackings": [], "videos": mats["videos"],
            "placeholder_infos": [], "common_mask": [], "green_screens": [],
            "qr_code": [], "speeds": mats["speeds"],
            "placeholders": mats["placeholders"],
            "sound_channel_mappings": mats["sound_channel_mappings"],
            "beats": [], "drafts_list": [], "material_animations": [],
            "material_colors": [], "multi_language_refs": [],
        },
        "mutable_config": None,
        "name": pj.get("title") or "未命名",
        "new_version": "95.0.0",
        "platform": {
            "app_id": 359289, "app_source": "lv", "app_version": "5.9.0",
            "device_id": uid(), "hard_disk_id": uid(), "mac_address": "000000000000",
            "os": "windows", "os_version": "10.0",
        },
        "relationships": [],
        "render_index_track_mode_on": False,
        "retouch_cover": None,
        "source": "default",
        "static_cover_image_path": "",
        "time_marks": None,
        "tracks": tracks,
        "uneven_animation_template_info": {"composition": "none", "content": "",
                                           "order": "", "sub_template": ""},
        "update_time": int(time.time()),
        "version": 360000,
    }

    # 用一份真实草稿对齐版本相关字段
    if base:
        for k in ("config", "platform", "last_modified_platform", "version",
                  "new_version", "fps", "canvas_config", "color_space"):
            if k in base:
                content[k] = base[k]
        muted.append("已用模板草稿对齐 config/platform/version 等版本相关字段")

    meta = {
        "draft_cloud_capcut_purchase_info": "",
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": "draft_cover.jpg",
        "draft_fold_path": "",
        "draft_id": uid(),
        "draft_is_ai_shorts": False,
        "draft_is_invisible": False,
        "draft_new_version": "",
        "draft_removable_storage_device": "",
        "draft_root_path": "",
        "draft_timeline_materials_size_": 0,
        "tm_draft_create": int(time.time() * US),
        "tm_draft_modified": int(time.time() * US),
        "tm_draft_removed": 0,
        "tm_duration": us(total),
    }
    return content, meta, total, muted


def check(content):
    """结构自检：id 唯一、引用可解析、时间轴连续、时长自洽。"""
    errs = []
    mats = content["materials"]
    ids = {}
    for k, arr in mats.items():
        for m in arr:
            mid = m.get("id")
            if mid in ids:
                errs.append("id 重复：%s（%s / %s）" % (mid, ids[mid], k))
            ids[mid] = k
    total = 0
    for tr in content["tracks"]:
        last_end = 0
        for s in tr["segments"]:
            mid = s.get("material_id")
            if mid not in ids:
                errs.append("段引用不存在的物料：%s" % mid)
            for r in s.get("extra_material_refs", []):
                if r not in ids:
                    errs.append("extra_material_refs 引用无效：%s" % r)
            tgt = s.get("target_timerange", {})
            st, du = tgt.get("start", 0), tgt.get("duration", 0)
            if du <= 0:
                errs.append("段时长 <= 0：%s" % s.get("id"))
            if st > last_end + 1500 and tr["type"] == "video":
                errs.append("%s 轨在 %.2fs 处有空档" % (tr["type"], st / US))
            last_end = max(last_end, st + du)
            if tr["type"] == "video":
                total = max(total, st + du)
    if abs(total - content["duration"]) > 2 * US:
        errs.append("轨道总长 %.2fs 与 duration %.2fs 不一致"
                    % (total / US, content["duration"] / US))
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default=None, help="草稿根目录，默认 <项目>/jianying_draft")
    ap.add_argument("--from-draft", default=None,
                    help="用一份能正常打开的 draft_content.json 对齐版本字段")
    ap.add_argument("--check", action="store_true", help="只做结构自检，不写文件")
    args = ap.parse_args()

    pj_path = Path(args.project).resolve()
    root = pj_path.parent
    pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))

    base = None
    if args.from_draft:
        bp = Path(args.from_draft)
        if not bp.exists():
            sys.exit("找不到模板草稿：%s" % bp)
        base = json.loads(bp.read_text(encoding="utf-8-sig"))

    name = clean_name(pj.get("output_name") or pj.get("title") or "life_story")
    out_root = Path(args.out).resolve() if args.out else (root / "jianying_draft")
    draft_dir = out_root / name
    assets_dir = draft_dir / "assets"

    content, meta, total, notes = build(pj, root, base, assets_dir)
    errs = check(content)

    if args.check:
        print("时长：%.2f 秒" % total)
        print("轨道：%s" % ", ".join("%s(%d段)" % (t["type"], len(t["segments"]))
                                   for t in content["tracks"]))
        print("物料：视频 %d / 音频 %d / 文字 %d"
              % (len(content["materials"]["videos"]), len(content["materials"]["audios"]),
                 len(content["materials"]["texts"])))
        for e in errs:
            print("  X  " + e)
        print("结构自检：%s" % ("通过" if not errs else "%d 个问题" % len(errs)))
        sys.exit(1 if errs else 0)

    draft_dir.mkdir(parents=True, exist_ok=True)

    (draft_dir / "draft_content.json").write_text(
        json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    meta["draft_fold_path"] = str(draft_dir).replace("\\", "/")
    meta["draft_root_path"] = str(out_root).replace("\\", "/")
    (draft_dir / "draft_meta_info.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    readme = [
        "剪映草稿导入说明",
        "=" * 30,
        "",
        "1. 把整个「%s」文件夹复制到剪映的草稿目录：" % name,
        "   Windows: %%LOCALAPPDATA%%\\JianyingPro\\User Data\\Projects\\com.lveditor.draft",
        "   macOS:   ~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft",
        "2. 打开剪映专业版，在首页草稿列表里找到「%s」。" % name,
        "",
        "本草稿包含：%d 条轨道，总长 %.2f 秒。" % (len(content["tracks"]), total),
        "",
        "已知限制（生成时记录）：",
    ]
    readme += ["- " + n for n in notes] if notes else ["- 无"]
    readme += [
        "",
        "如果剪映打不开这个草稿：",
        "  剪映草稿是无官方文档的私有格式，版本间有差异。请用你能正常打开的一份草稿作为模板：",
        "  python export_jianying.py <project.json> --from-draft \"<某草稿>/draft_content.json\"",
        "  脚本会复用该草稿的 config / platform / version 等版本字段。",
        "",
        "结构自检结果：%s" % ("通过" if not errs else "；".join(errs)),
    ]
    (draft_dir / "README.txt").write_text("\n".join(readme) + "\n", encoding="utf-8")

    print("草稿已生成：%s" % draft_dir)
    print("  轨道 %d 条，总长 %.2f 秒" % (len(content["tracks"]), total))
    print("  物料：视频 %d / 音频 %d / 文字 %d"
          % (len(content["materials"]["videos"]), len(content["materials"]["audios"]),
             len(content["materials"]["texts"])))
    for n in notes:
        print("  - " + n)
    if errs:
        print("\n结构自检警告：")
        for e in errs:
            print("  X  " + e)
    print("\n把「%s」整个文件夹复制到剪映草稿目录即可（详见目录内 README.txt）。" % name)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()

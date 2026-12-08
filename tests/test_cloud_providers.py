#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""云服务适配层的离线测试：不联网，只验"请求拼得对不对"。

为什么值得测：这层一旦拼错字段，钱花了、任务跑到一半失败，人还找不到原因。
dry-run 能跑通，说明配置、占位符替换、轮询路径至少形状是对的。

    python tests/test_cloud_providers.py
    python tests/test_cloud_providers.py -v      # 打印每条的 plan
"""
import json
import math
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import cloud  # noqa: E402

VERBOSE = "-v" in sys.argv
FAILS = []


def check(name, cond, detail=""):
    if cond:
        print("ok    %s" % name)
    else:
        FAILS.append(name)
        print("FAIL  %s  %s" % (name, detail))


def make_wav(path, seconds=1.0):
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        n = int(seconds * 16000)
        w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 200 * i / 16000)))
                               for i in range(n)))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="lsv_cloud_"))
    video, audio = tmp / "a.mp4", tmp / "a.wav"
    video.write_bytes(b"0" * 4096)
    make_wav(audio)
    out = tmp / "o.mp4"

    # 1. 四套后端 dry-run 都能给出可读计划
    ssh_cfg = {"host": "1.2.3.4", "port": 22, "user": "root", "workdir": "/root/lsv",
               "run": "cd /root/wav2lip && python inference.py --face {video} --audio {audio} --outfile {out}"}
    r = cloud.run("ssh", ssh_cfg, {"video": video, "audio": audio}, out, dry=True)
    steps = " ".join(r["plan"]["steps"])
    check("ssh：上传 ×2 + 执行 + 回传齐全", steps.count("scp") == 3 and "ssh " in steps, steps[:200])
    check("ssh：占位符已替换成远端路径", "{video}" not in steps and "/root/lsv/in_video.mp4" in steps)

    comfy_cfg = {"base": "http://10.0.0.2:8188",
                 "workflow_json": {"3": {"class_type": "VHS_LoadVideo", "inputs": {"video": "{{video}}"}}},
                 "poll_interval": 1}
    r = cloud.run("comfyui", comfy_cfg, {"video": video, "audio": audio}, out, dry=True)
    check("comfyui：识别上传与轮询步骤", r["plan"]["steps"][0].startswith("POST /upload/image"))

    http_cfg = {"url": "https://api.example.com/lipsync", "token_env": "NOPE_TOKEN",
                "field_map": {"video": "video_file", "audio": "audio_file"},
                "result_path": "data.output", "id_path": "data.id",
                "poll_path": "https://api.example.com/jobs/{id}"}
    r = cloud.run("http", http_cfg, {"video": video, "audio": audio}, out, dry=True)
    check("http：字段名按 field_map 映射", set(r["plan"]["files"]) == {"video_file", "audio_file"},
          str(r["plan"]["files"]))
    body, ctype = cloud.multipart({"k": "v"}, {"f": video})
    check("http：multipart 结构正确", b"name=\"k\"" in body and b"filename=\"a.mp4\"" in body
          and ctype.startswith("multipart/form-data; boundary="))

    rep_cfg = {"version": "abc123", "input_map": {"video": "face", "audio": "audio"}}
    r = cloud.run("replicate", rep_cfg, {"video": video, "audio": audio}, out, dry=True)
    check("replicate：映射到 face/audio 并提示需公网 URL",
          set(r["plan"]["input"]) == {"face", "audio"} and "公网 URL" in r["plan"]["note"])
    try:
        cloud.run("replicate", rep_cfg, {"video": video}, out, dry=False)
        check("replicate：本地文件要拦住", False)
    except cloud.CloudError as e:
        check("replicate：本地文件要拦住", "公网 URL" in str(e))

    # 2. 一份配置四套并存，只改 provider 一行即可切换
    cfg = {"lipsync": {"provider": "ssh", "ssh": ssh_cfg, "comfyui": comfy_cfg}}
    b, prov = cloud.backend(cfg, "lipsync")
    check("配置：嵌套段自动展开", prov == "ssh" and b.get("host") == "1.2.3.4")
    cfg["lipsync"]["provider"] = "comfyui"
    b2, prov2 = cloud.backend(cfg, "lipsync")
    check("配置：改一行就换后端", prov2 == "comfyui" and b2.get("base") == "http://10.0.0.2:8188")

    # 3. lipsync 端到端 dry-run（真调脚本，不联网）
    proj = tmp / "proj"
    (proj / "clips").mkdir(parents=True)
    (proj / "audio").mkdir()
    v = proj / "clips" / "s03.mp4"
    v.write_bytes(b"0" * 4096)
    a = proj / "audio" / "l1.wav"
    make_wav(a, 1.2)
    (proj / "cloud.json").write_text(json.dumps(
        {"lipsync": {"provider": "ssh", "ssh": ssh_cfg}}, ensure_ascii=False), encoding="utf-8")
    pj = {"scenes": [{"id": "s03", "type": "clip", "src": "clips/s03.mp4", "duration": 5,
                      "dialogue": [{"src": "audio/l1.wav", "gap": 0.3}]}]}
    (proj / "project.json").write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8")

    p = subprocess.run([sys.executable, str(SCRIPTS / "lipsync.py"), str(proj / "project.json"),
                        "--provider", "ssh", "--dry-run"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = p.returncode == 0 and "dry-run 计划" in p.stdout and "scp" in p.stdout
    check("lipsync：--provider ssh 走到云适配层", ok, (p.stdout + p.stderr)[-500:])
    check("lipsync：未加 --write 不改 project.json",
          json.loads((proj / "project.json").read_text(encoding="utf-8"))["scenes"][0].get("src") == "clips/s03.mp4")

    if VERBOSE:
        print("\n--- 样例计划 ---")
        print(json.dumps(r["plan"], ensure_ascii=False, indent=2))

    print("\n%d 通过 / %d 失败" % (11 - len(FAILS), len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

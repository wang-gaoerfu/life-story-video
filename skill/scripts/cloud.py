#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""云服务适配层：把「本机跑不了」变成「租一台/调一个接口」。

四种后端，一份配置：

    ssh        仙宫云 / AutoDL / 揽睿星舟 等按小时租的 GPU 容器，已装 Wav2Lip、SadTalker、FaceFusion、ComfyUI
    comfyui    云上 ComfyUI（/prompt + /history + /view），工作流 JSON 里用 {{video}} {{audio}} 占位
    replicate  Replicate（按次计费，wav2lip / sadtalker / face swap 类模型都有）
    http       任意 REST 接口（WaveSpeed 这类聚合平台、自家服务、内网推理机）

共同约定：
    inputs   {"video": Path, "audio": Path} 或 {"image": Path, "face": Path}
    out      下载/回传的目标文件
    返回     {"ok": bool, "out": Path|None, "detail": str, "seconds": float}

设计原则：
    1. 只依赖标准库（urllib / subprocess），不逼用户装 SDK。
    2. --dry-run 打印完整请求和等价的 curl 命令，配置错了先看这一行，不要盲发。
    3. 网络失败只抛 CloudError，不吞异常——上层脚本据此给出「换后端」的建议。
    4. 密钥只从环境变量读，配置文件里写 ${ENV_NAME}，不落明文。

被 lipsync.py 与 faceswap.py 调用，也可以单独跑：

    python cloud.py plan  <cloud.json> --kind lipsync --video a.mp4 --audio b.wav
    python cloud.py run   <cloud.json> --kind lipsync --video a.mp4 --audio b.wav --out c.mp4 --dry-run
"""
import argparse
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


class CloudError(RuntimeError):
    pass


# ---------------------------------------------------------------- 配置

def load_config(path=None, project_root=None):
    """读配置：显式路径 > 项目下 cloud.json > 仓库模板。"""
    cands = []
    if path:
        cands.append(Path(path))
    if project_root:
        cands.append(Path(project_root) / "cloud.json")
    for p in cands:
        if p.exists():
            cfg = json.loads(p.read_text(encoding="utf-8-sig"))
            return cfg, p
    return {}, None


def backend(cfg, kind):
    """取某一用途的后端配置：cfg[kind] 或 cfg["backends"][kind]。

    支持「一份文件写四套、只改一行切换」：
        {"lipsync": {"provider": "ssh", "ssh": {...}, "comfyui": {...}}}
    """
    if not cfg:
        return {}, None
    b = cfg.get(kind)
    if not isinstance(b, dict):
        b = (cfg.get("backends") or {}).get(kind)
    if not isinstance(b, dict):
        return {}, None
    prov = b.get("provider")
    if prov and isinstance(b.get(prov), dict):
        merged = dict(b[prov])
        merged["provider"] = prov
        return merged, prov
    return b, prov


def expand(value):
    """${ENV} 展开；没设置的变量原样保留，方便 dry-run 时看出来缺什么。"""
    if not isinstance(value, str):
        return value
    if value.startswith("${") and value.endswith("}"):
        return os.environ.get(value[2:-1], value)
    return value


def _headers(cfg):
    h = {k: expand(v) for k, v in (cfg.get("headers") or {}).items()}
    tok_env = cfg.get("token_env")
    if tok_env:
        tok = os.environ.get(tok_env)
        if tok:
            tpl = cfg.get("auth_header", "Authorization: Bearer {token}")
            k, _, v = tpl.partition(":")
            h[k.strip()] = v.strip().replace("{token}", tok)
        else:
            h["X-Missing-Token-Env"] = tok_env
    return h


# ---------------------------------------------------------------- HTTP 小工具

def _request(url, data=None, headers=None, method=None, timeout=120, file_field=None):
    headers = dict(headers or {})
    body = data
    if isinstance(data, dict) and file_field is None:
        body = json.dumps(data).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        detail = e.read()[:800].decode("utf-8", "replace")
        raise CloudError("HTTP %s %s\n%s" % (e.code, url, detail))
    except Exception as e:
        raise CloudError("请求失败 %s：%s" % (url, e))
    if "json" in ctype or raw[:1] in (b"{", b"["):
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {"raw": raw.decode("utf-8", "replace")}
    return {"raw": raw}


def multipart(fields, files):
    """fields: dict[str,str]；files: dict[str, Path]。返回 (body, content_type)。"""
    boundary = "----lsv" + uuid.uuid4().hex
    out = []
    for k, v in (fields or {}).items():
        out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                    % (boundary, k, v)).encode("utf-8"))
    for k, p in (files or {}).items():
        p = Path(p)
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\n"
                    "Content-Type: %s\r\n\r\n" % (boundary, k, p.name, ctype)).encode("utf-8"))
        out.append(p.read_bytes())
        out.append(b"\r\n")
    out.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(out), "multipart/form-data; boundary=%s" % boundary


def download(url, out, headers=None, timeout=600):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=_headers({"headers": headers or {}}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r, open(out, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception as e:
        raise CloudError("下载失败 %s：%s" % (url, e))
    if out.stat().st_size < 1024:
        raise CloudError("下载结果过小（%d 字节），可能返回的是错误页：%s" % (out.stat().st_size, url))
    return out


def _get(dotted, data):
    cur = data
    for part in (dotted or "").split("."):
        if not part:
            continue
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
                continue
            except Exception:
                return None
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _first_url(v):
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        for x in v:
            u = _first_url(x)
            if u:
                return u
    if isinstance(v, dict):
        for k in ("url", "video", "output", "file", "path"):
            if k in v:
                u = _first_url(v[k])
                if u:
                    return u
    return None


# ---------------------------------------------------------------- 四种后端

def run_http(cfg, inputs, out, params=None, dry=False):
    """通用 REST：一次 POST 带文件，拿 URL 或 job id 再轮询。"""
    url = expand(cfg.get("url") or "")
    field_map = cfg.get("field_map") or {k: k for k in inputs}
    fields = {k: str(v) for k, v in (params or {}).items()}
    files = {field_map.get(k, k): Path(v) for k, v in inputs.items()}

    plan = {"provider": "http", "url": url,
            "fields": list(fields), "files": {k: str(v) for k, v in files.items()},
            "auth": "token_env=%s" % cfg.get("token_env") if cfg.get("token_env") else "none"}
    if dry:
        curl = "curl -X POST '%s' %s %s -o resp.json" % (
            url,
            " ".join("-H '%s: %s'" % (k, v) for k, v in _headers(cfg).items() if "token" not in k.lower()) or "",
            " ".join("-F '%s=@%s'" % (k, v) for k, v in files.items()))
        return {"ok": False, "out": None, "detail": "dry-run", "plan": plan, "curl": curl}

    body, ctype = multipart(fields, files)
    h = _headers(cfg)
    h["Content-Type"] = ctype
    resp = _request(url, body, h, method="POST")

    done = set(cfg.get("done_values") or ["succeeded", "completed", "success", "done"])
    deadline = time.time() + float(cfg.get("timeout", 1800))
    while True:
        status = _get(cfg.get("status_path", "status"), resp)
        u = _first_url(_get(cfg.get("result_path", "output"), resp))
        if u:
            return {"ok": True, "out": download(u, out, cfg.get("download_headers")), "detail": "ok"}
        if status and str(status).lower() in {d.lower() for d in done}:
            raise CloudError("任务完成但没有结果字段，检查 result_path：%s" % json.dumps(resp)[:500])
        if status and str(status).lower() in ("failed", "error", "canceled"):
            raise CloudError("远端任务失败：%s" % json.dumps(resp)[:800])
        poll_tpl = cfg.get("poll_path")
        jid = _get(cfg.get("id_path", "id"), resp)
        if not poll_tpl or not jid:
            raise CloudError("响应里没找到结果 URL，也没法轮询：%s" % json.dumps(resp)[:500])
        if time.time() > deadline:
            raise CloudError("等待超时（%ss）" % cfg.get("timeout", 1800))
        time.sleep(float(cfg.get("poll_interval", 3)))
        resp = _request(expand(poll_tpl.replace("{id}", str(jid))), headers=_headers(cfg), method="GET")


def run_replicate(cfg, inputs, out, params=None, dry=False):
    """Replicate：POST /v1/predictions，轮询 urls.get。"""
    api = cfg.get("api_base", "https://api.replicate.com/v1")
    input_map = cfg.get("input_map") or {k: k for k in inputs}
    payload = {"input": dict(params or {})}
    files = {}
    for k, v in inputs.items():
        files[input_map.get(k, k)] = Path(v)
    if cfg.get("version"):
        payload["version"] = cfg["version"]
    elif cfg.get("model"):
        payload["model"] = cfg["model"]
    else:
        raise CloudError("replicate 需要 version 或 model（形如 owner/name）")

    if dry:
        plan_input = dict(params or {})
        for k, v in files.items():
            plan_input[k] = str(v)
        plan = {"provider": "replicate", "url": api + "/predictions",
                "payload": {k: v for k, v in payload.items() if k != "input"},
                "input": plan_input,
                "note": "Replicate 的 input 只收公网 URL；本地文件需先上传（或换成 ssh/comfyui 后端）"}
        return {"ok": False, "out": None, "detail": "dry-run", "plan": plan}

    if files:
        raise CloudError("Replicate 只接受公网 URL 作为输入。本地文件请改用 --provider ssh 或 comfyui，"
                         "或先自行上传拿 URL 再在 cloud.json 里用 {\"video_url\": \"https://...\"} 传参")
    payload["input"] = {**payload["input"], **(params or {})}
    h = _headers(cfg)
    h.setdefault("Content-Type", "application/json")
    resp = _request(api + "/predictions", payload, h, method="POST")
    deadline = time.time() + float(cfg.get("timeout", 1800))
    while True:
        st = resp.get("status")
        if st == "succeeded":
            return {"ok": True, "out": download(_first_url(resp.get("output")), out), "detail": "ok"}
        if st in ("failed", "canceled"):
            raise CloudError("Replicate 任务失败：%s" % str(resp.get("error"))[:600])
        if time.time() > deadline:
            raise CloudError("等待超时（%ss）" % cfg.get("timeout", 1800))
        time.sleep(float(cfg.get("poll_interval", 5)))
        get_url = (resp.get("urls") or {}).get("get")
        if not get_url:
            raise CloudError("缺少 urls.get，无法轮询")
        resp = _request(get_url, headers=h, method="GET")


def _upload_comfy(base, path, headers):
    body, ctype = multipart({"overwrite": "true", "type": "input"},
                            {"image": Path(path)})
    h = dict(headers)
    h["Content-Type"] = ctype
    r = _request(base.rstrip("/") + "/upload/image", body, h, method="POST")
    name = r.get("name") or Path(path).name
    sub = r.get("subfolder") or ""
    return (sub + "/" + name).lstrip("/") if sub else name


def run_comfyui(cfg, inputs, out, params=None, dry=False):
    """ComfyUI：上传输入 → /prompt → 轮询 /history → /view 下载。"""
    base = expand(cfg.get("base") or "")
    if not base:
        raise CloudError("comfyui 需要 base，例如 http://127.0.0.1:8188 或云机公网地址")
    wf_path = cfg.get("workflow")
    wf = cfg.get("workflow_json")
    if not wf and wf_path:
        p = Path(wf_path)
        if not p.is_absolute():
            p = Path(cfg.get("_root", ".")) / p
        wf = json.loads(p.read_text(encoding="utf-8-sig"))
    if not wf:
        raise CloudError("comfyui 需要 workflow（工作流 JSON 文件路径）或 workflow_json")

    names = {"video": "{{video}}", "audio": "{{audio}}", "image": "{{image}}", "face": "{{face}}"}
    if dry:
        return {"ok": False, "out": None, "detail": "dry-run",
                "plan": {"provider": "comfyui", "base": base,
                         "upload": {names.get(k, k): str(v) for k, v in inputs.items()},
                         "workflow": wf_path or "<inline>",
                         "params": params or {},
                         "steps": ["POST /upload/image ×%d" % len(inputs),
                                   "POST /prompt", "GET /history/{prompt_id}", "GET /view?filename=…"]}}

    h = _headers(cfg)
    mapping = {}
    for k, v in inputs.items():
        mapping[names.get(k, "{{%s}}" % k)] = _upload_comfy(base, v, h)

    def sub(node):
        if isinstance(node, dict):
            return {k: sub(v) for k, v in node.items()}
        if isinstance(node, list):
            return [sub(v) for v in node]
        if isinstance(node, str):
            s = node
            for k, v in mapping.items():
                s = s.replace(k, v)
            for k, v in (params or {}).items():
                s = s.replace("{{%s}}" % k, str(v))
            return s
        return node

    payload = {"prompt": sub(wf), "client_id": uuid.uuid4().hex}
    hh = dict(h)
    hh.setdefault("Content-Type", "application/json")
    r = _request(base.rstrip("/") + "/prompt", payload, hh, method="POST")
    pid = r.get("prompt_id")
    if not pid:
        raise CloudError("提交失败：%s" % json.dumps(r)[:600])
    deadline = time.time() + float(cfg.get("timeout", 1800))
    while time.time() < deadline:
        time.sleep(float(cfg.get("poll_interval", 2)))
        hist = _request(base.rstrip("/") + "/history/" + pid, headers=h, method="GET")
        job = hist.get(pid) if isinstance(hist, dict) else None
        if not job:
            continue
        status = (job.get("status") or {})
        if status.get("status_str") == "error":
            raise CloudError("ComfyUI 执行报错：%s" % json.dumps(status)[:800])
        outs = (job.get("outputs") or {})
        for node in outs.values():
            for key in ("gifs", "videos", "images", "video"):
                for item in (node.get(key) or []):
                    fn = item.get("filename")
                    if not fn:
                        continue
                    q = urllib.parse.urlencode({"filename": fn,
                                                "subfolder": item.get("subfolder", ""),
                                                "type": item.get("type", "output")})
                    return {"ok": True,
                            "out": download(base.rstrip("/") + "/view?" + q, out, headers=h),
                            "detail": "ok"}
    raise CloudError("ComfyUI 等待超时（%ss）" % cfg.get("timeout", 1800))


def run_ssh(cfg, inputs, out, params=None, dry=False):
    """租来的 GPU 机（仙宫云/AutoDL/揽睿）：scp 上传 → 远程命令 → scp 回传。"""
    host = expand(cfg.get("host") or "")
    user = expand(cfg.get("user") or "root")
    port = str(cfg.get("port") or 22)
    work = cfg.get("workdir", "/root/lsv")
    tpl = cfg.get("run") or ""
    if not host or not tpl:
        raise CloudError("ssh 需要 host 与 run（远程命令模板，占位符 {video} {audio} {out}）")
    key = expand(cfg.get("key") or "")
    ssh_base = ["ssh", "-p", port, "-o", "StrictHostKeyChecking=no"]
    scp_base = ["scp", "-P", port, "-o", "StrictHostKeyChecking=no"]
    if key:
        ssh_base += ["-i", key]
        scp_base += ["-i", key]

    remote = {}
    up = []
    for k, v in inputs.items():
        rp = "%s/in_%s%s" % (work, k, Path(v).suffix)
        remote[k] = rp
        up.append((str(v), "%s@%s:%s" % (user, host, rp)))
    r_out = "%s/%s" % (work, Path(out).name)
    cmd = tpl
    for k, rp in remote.items():
        cmd = cmd.replace("{%s}" % k, rp)
    cmd = cmd.replace("{out}", r_out)
    for k, v in (params or {}).items():
        cmd = cmd.replace("{%s}" % k, str(v))

    steps = [" ".join(ssh_base + ["%s@%s" % (user, host), "mkdir -p '%s'" % work])]
    steps += [" ".join(scp_base + [src, dst]) for src, dst in up]
    steps.append(" ".join(ssh_base + ["%s@%s" % (user, host), cmd]))
    steps.append(" ".join(scp_base + ["%s@%s:%s" % (user, host, r_out), str(out)]))
    if dry:
        return {"ok": False, "out": None, "detail": "dry-run",
                "plan": {"provider": "ssh", "host": host, "steps": steps}}

    for argv in ([ssh_base + ["%s@%s" % (user, host), "mkdir -p '%s'" % work]] +
                 [scp_base + [s, d] for s, d in up] +
                 [ssh_base + ["%s@%s" % (user, host), cmd]] +
                 [scp_base + ["%s@%s:%s" % (user, host, r_out), str(out)]]):
        p = subprocess.run(argv, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise CloudError("失败：%s\n%s" % (" ".join(argv[:3]), (p.stderr or p.stdout)[-800:]))
    if not Path(out).exists() or Path(out).stat().st_size < 1024:
        raise CloudError("远程命令跑完但没有回传结果，检查 run 模板里的 {out}")
    return {"ok": True, "out": Path(out), "detail": "ok"}


RUNNERS = {"http": run_http, "replicate": run_replicate,
           "comfyui": run_comfyui, "ssh": run_ssh}


def run(provider, cfg, inputs, out, params=None, dry=False):
    fn = RUNNERS.get(provider)
    if not fn:
        raise CloudError("不认识的后端：%s（可选 %s）" % (provider, "、".join(RUNNERS)))
    t0 = time.time()
    res = fn(cfg, inputs, out, params=params, dry=dry)
    res.setdefault("seconds", round(time.time() - t0, 1))
    res["provider"] = provider
    return res


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description="云服务适配层：plan 看请求，run 真跑")
    ap.add_argument("action", choices=["plan", "run"])
    ap.add_argument("config", nargs="?", default=None)
    ap.add_argument("--kind", default="lipsync", help="cloud.json 里的用途名：lipsync / faceswap")
    ap.add_argument("--video")
    ap.add_argument("--audio")
    ap.add_argument("--image")
    ap.add_argument("--face")
    ap.add_argument("--out", default=None)
    ap.add_argument("--param", action="append", default=[], help="额外参数 k=v，可重复")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg, path = load_config(args.config)
    b, provider = backend(cfg, args.kind)
    if not provider:
        print("没找到 %s 的后端配置。复制 skill/data/cloud.example.json 到项目下改名 cloud.json，"
              "按里面四选一改。" % args.kind)
        return 1
    b = dict(b)
    b["_root"] = str(Path(path).resolve().parent) if path else "."
    inputs = {}
    for k in ("video", "audio", "image", "face"):
        v = getattr(args, k)
        if v:
            inputs[k] = Path(v)
    params = dict(x.split("=", 1) for x in args.param)
    out = Path(args.out or (Path(inputs.get("video") or inputs.get("image") or "out")).with_name("cloud_out.mp4"))

    try:
        res = run(provider, b, inputs, out, params=params, dry=args.dry_run or args.action == "plan")
    except CloudError as e:
        print("失败：%s" % e)
        return 2
    print(json.dumps({k: (str(v) if isinstance(v, Path) else v) for k, v in res.items()},
                     ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

"""Push the local repo to GitHub and create/verify a Render free web service.

Reads deploy/secrets.env (never prints tokens) and the local .env for the API key.
Usage:
    python scripts/deploy_render.py --push-only
    python scripts/deploy_render.py --all
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRETS = ROOT / "deploy" / "secrets.env"
ENV = ROOT / ".env"
SERVICE_NAME = "cpp-code-doctor"


def read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def request(method: str, url: str, token: str, payload=None, timeout=60):
    data = None
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "cpp-code-doctor"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            body = json.loads(body)
        except Exception:
            pass
        return e.code, body


def ensure_github(secrets: dict[str, str]) -> tuple[str, str]:
    token = secrets.get("GITHUB_TOKEN", "")
    user = secrets.get("GITHUB_USER", "")
    repo = secrets.get("GITHUB_REPO", "cpp-code-doctor")
    if not token or not user:
        raise SystemExit("deploy/secrets.env 缺少 GITHUB_USER 或 GITHUB_TOKEN")
    status, body = request("GET", f"https://api.github.com/repos/{user}/{repo}", token)
    if status == 404:
        status, body = request(
            "POST",
            "https://api.github.com/user/repos",
            token,
            {"name": repo, "private": False, "auto_init": False, "description": "C++ Code Doctor course project"},
        )
    if status not in (200, 201):
        raise SystemExit(f"GitHub 仓库检查/创建失败：HTTP {status} {str(body)[:300]}")
    return user, repo


def push_github(secrets: dict[str, str]) -> None:
    user, repo = ensure_github(secrets)
    token = secrets["GITHUB_TOKEN"]
    # Token is passed on the command line for this single push only; it is
    # never printed, stored in the remote, or written to the report.
    auth_url = f"https://{urllib.parse.quote(user)}:{urllib.parse.quote(token)}@github.com/{user}/{repo}.git"
    public_url = f"https://github.com/{user}/{repo}.git"
    subprocess.run(["git", "remote", "remove", "origin"], cwd=ROOT, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", public_url], cwd=ROOT, check=True)
    r = subprocess.run(["git", "push", auth_url, "main:main", "--force-with-lease"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        print("首次 push 失败，尝试普通 force push（仓库应为空或仅含本仓库内容）…")
        r = subprocess.run(["git", "push", auth_url, "main:main", "--force"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        err = (r.stderr or "").replace(token, "***")
        print(err[-1200:])
        raise SystemExit("GitHub push 失败")
    print(f"已推送到 https://github.com/{user}/{repo}")


def find_owner(token: str) -> str:
    status, body = request("GET", "https://api.render.com/v1/owners?limit=20", token)
    if status != 200 or not body:
        raise SystemExit(f"读取 Render workspace 失败：HTTP {status} {str(body)[:300]}")
    # response is a list of {owner:{id,...}, cursor:...}
    items = body if isinstance(body, list) else body.get("items", body.get("owners", []))
    for item in items:
        owner = item.get("owner", item) if isinstance(item, dict) else {}
        if owner.get("id"):
            return owner["id"]
    raise SystemExit("未在 Render 账号中找到 workspace")


def find_service(token: str, owner_id: str) -> dict | None:
    status, body = request("GET", f"https://api.render.com/v1/services?ownerId={urllib.parse.quote(owner_id)}&limit=100", token)
    if status != 200 or body is None:
        return None
    items = body if isinstance(body, list) else body.get("items", [])
    for item in items:
        svc = item.get("service", item) if isinstance(item, dict) else {}
        if svc.get("name") == SERVICE_NAME:
            return svc
    return None


def create_service(token: str, owner_id: str, repo: str) -> dict:
    env = read_env(ENV)
    api_key = env.get("DEEPSEEK_API_KEY", "")
    if not api_key:
        raise SystemExit(".env 缺少 DEEPSEEK_API_KEY")
    env_vars = [
        {"key": "DEEPSEEK_API_KEY", "value": api_key},
        {"key": "DEEPSEEK_MODEL", "value": "deepseek-chat"},
        {"key": "LLM_MOCK", "value": "0"},
        {"key": "APP_HOST", "value": "0.0.0.0"},
        {"key": "DAILY_LLM_LIMIT", "value": "120"},
        {"key": "MAX_REQUESTS_PER_MINUTE", "value": "15"},
        {"key": "REVIEW_PAGE_ENABLED", "value": "1"},
        {"key": "KB_TOP_K", "value": "5"},
    ]
    payload = {
        "type": "web_service",
        "name": SERVICE_NAME,
        "ownerId": owner_id,
        "repo": repo,
        "branch": "main",
        "autoDeploy": "yes",
        "envVars": env_vars,
        "serviceDetails": {
            "runtime": "docker",
            "envSpecificDetails": {
                "dockerCommand": "",
                "dockerContext": ".",
                "dockerfilePath": "./Dockerfile",
            },
            "plan": "free",
            "region": "singapore",
            "healthCheckPath": "/api/health",
            "numInstances": 1,
        },
    }
    status, body = request("POST", "https://api.render.com/v1/services", token, payload, timeout=120)
    if status not in (200, 201):
        raise SystemExit(f"创建 Render 服务失败：HTTP {status} {str(body)[:500]}")
    return body


def wait_deploy(token: str, service_id: str, deploy_id: str | None, url: str) -> None:
    print("Render 服务已创建；等待首次部署（通常 3–10 分钟）…")
    for i in range(80):
        if deploy_id:
            st, body = request("GET", f"https://api.render.com/v1/deploys/{deploy_id}", token)
            if st == 200 and isinstance(body, dict):
                status = body.get("status", "unknown")
                print(f"  [{i*15}s] deploy status: {status}")
                if status in ("live", "deactivated", "build_failed", "update_failed", "canceled", "pre_deploy_failed"):
                    if status != "live":
                        raise SystemExit(f"部署未成功：{status}")
                    break
        time.sleep(15)
    print(f"服务地址：{url}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--push-only", action="store_true")
    ap.add_argument("--service-only", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    secrets = read_env(SECRETS)
    if not secrets.get("GITHUB_TOKEN"):
        raise SystemExit("deploy/secrets.env 缺少 GITHUB_TOKEN")
    if not args.service_only:
        push_github(secrets)
    if args.push_only:
        return
    render_key = secrets.get("RENDER_API_KEY", "")
    if not render_key:
        print("已推送 GitHub；未填写 RENDER_API_KEY，请到 Render 页面新建 Web Service。")
        return
    user = secrets["GITHUB_USER"]
    repo = secrets.get("GITHUB_REPO", "cpp-code-doctor")
    owner_id = find_owner(render_key)
    svc = find_service(render_key, owner_id)
    repo_url = f"https://github.com/{user}/{repo}"
    if svc:
        print(f"Render 已存在同名服务：{svc.get('id')}，跳过创建")
        service_id = svc["id"]
        url = (svc.get("serviceDetails") or {}).get("url", "")
        deploy_id = None
    else:
        body = create_service(render_key, owner_id, repo_url)
        service = body.get("service", {})
        service_id = service.get("id", "")
        deploy_id = body.get("deployId")
        url = (service.get("serviceDetails") or {}).get("url") or f"https://{SERVICE_NAME}.onrender.com"
        print(f"已创建 Render 服务：{service_id}")
    if service_id:
        wait_deploy(render_key, service_id, deploy_id, url)


if __name__ == "__main__":
    main()

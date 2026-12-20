# 部署与公网访问说明

> 当前状态：本地应用、数据与界面已完成并联调；**等待作者提供 DeepSeek API Key 与公网部署环境**后执行真实实验和 1 个月公开链接验证。

## 1. 本地 Windows（已在本机验证）

- 环境：Visual Studio 18 Community / MSVC 14.51 已安装；Python 3.12。
- 步骤：

```powershell
cd cpp-code-doctor
Copy-Item .env.example .env
# 编辑 .env：DEEPSEEK_API_KEY=你的Key；LLM_MOCK=0
python app/server.py
```

- 访问：`http://127.0.0.1:8000`
- 编译器：`app/compiler.py` 自动调用 `vswhere` / `vcvars64.bat` 定位 `cl.exe`；本机已缓存 `data/msvc_env.json` 作为受限环境回退。
- 当前联调地址（演示模式）：`http://127.0.0.1:8765`（后台服务；`LLM_MOCK=1`，不产生真实实验数据）。

## 2. Docker（推荐用于公网）

```powershell
docker build -t cpp-code-doctor .
docker run -d --name cpp-code-doctor -p 8000:8000 --env-file .env cpp-code-doctor
```

- 镜像内安装 `g++` 与 `ca-certificates`；应用以非 root 用户运行；默认 `APP_HOST=0.0.0.0`。
- 健康检查：`GET /api/health`。
- 建议在容器前加 Nginx/Caddy 提供 HTTPS，并只暴露 80/443。
- 容器中 C++ 代码与 Web 服务同容器；如面向不受信任的公网用户，建议进一步把编译执行拆到独立 runner 容器/沙箱。

## 3. 公网部署选项（需要作者提供条件）

满足“可访问链接 + 至少 1 个月有效”的常见方式：

| 方式 | 需要作者提供 | 说明 |
|---|---|---|
| 云服务器（阿里云/腾讯云/华为云等）+ Docker | 服务器 IP/SSH、域名（可选） | 最稳；可运行 `docker compose` 或 `docker run`，用 Caddy/Nginx 反代 + HTTPS；链接由服务器保持 |
| 容器托管平台（如 Render/Railway/Zeabur/Hugging Face Spaces 等） | 平台账号/部署授权、环境变量 | 平台可直接给 HTTPS 链接；注意免费实例休眠、配额、地区可访问性 |
| 临时演示（仅验收前验证，不推荐用于 1 个月） | 本机 + 内网穿透/隧道 | 链接依赖本机开机与隧道进程；不能保证 1 个月稳定；仅作为过渡 |

> 需要作者确认：是否有云服务器/域名/托管平台账号？如果没有，我可以给出免费托管平台的具体部署步骤，但账号注册与授权需要作者本人完成。

## 4. 公网链接验收清单

- [ ] 使用无痕窗口访问，未登录可打开；
- [ ] 页面可加载案例、发起一次诊断（真实 DeepSeek Key，非 mock）；
- [ ] 诊断结果包含真实编译/测试结果；
- [ ] `/review` 可打开并保存人工评分；
- [ ] 链接至少保持 1 个月（记录部署日期与到期检查日期）；
- [ ] API Key 仅存在环境变量，不在页面/源码/报告中泄露；
- [ ] 配置 `DAILY_LLM_LIMIT` 与每 IP 限流，避免公开链接被刷；
- [ ] 若使用自定义域名，配置 HTTPS 与访问日志。

## 5. 已验证的本机环境

- Python 3.12.14（仅标准库依赖）；
- Visual Studio 18 Community / MSVC 14.51；
- Microsoft Edge（用于页面截图；无头模式在此受控环境需要 `danger-full-access` 权限）；
- 工作区：`C:\Users\sfh\Documents\deepseek-harness\default-workspace\cpp-code-doctor`。

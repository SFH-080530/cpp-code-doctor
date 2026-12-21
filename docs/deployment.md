# 部署与公网访问说明

> 当前状态（2026-12-21）：真实实验（80 次）与人工评分（20 条）已完成；报告 25 页；**Render 免费 Web Service 已上线并切换为只读演示**：<https://cpp-code-doctor.onrender.com>（GitHub 仓库：<https://github.com/SFH-080530/cpp-code-doctor>）。链接需保持到 2027-01-20 之后。
>
> **安全加固（2026-12-21）**：原公开执行版把访客 C++ 程序与 Web 服务放在同一容器，真实 DeepSeek Key 通过环境变量注入；即使静态扫描拦截系统/网络调用，访客程序仍可能读取进程环境变量并输出，存在密钥暴露风险。已执行：暂停 Render 服务 → 从 Render 环境移除 DeepSeek Key → 部署 `READ_ONLY_MODE=1`（`/api/analyze`、`/api/evaluate`、star 等全部 403）→ 恢复只读服务；编译子进程额外剥离含 KEY/TOKEN/SECRET/PASSWORD/CREDENTIAL 的环境变量。**Dockerfile 现在默认 `READ_ONLY_MODE=1`**，即使平台环境变量丢失也不会自动恢复公开执行；只有显式设置 `READ_ONLY_MODE=0` 才会启用执行接口（本地实验可这样设置，但不要与真实 Key 一起暴露到公网）。**旧 DeepSeek Key 必须在 DeepSeek 平台轮换**；恢复任何公开代码执行前，必须将编译运行迁移到独立沙箱/容器且不注入真实 Key。
>
> Render 实例预置 20 条 v2_full 输出与作者评分，`/review` 可只读复核。应用访问日志显示 2026-12-20 06:18 UTC 至 2026-12-21 12:02 UTC 有 8 次成功的 `POST /api/analyze`（至少 3 次为部署验证请求，其余来源无法确认；Render 不提供客户端 IP/请求体日志）。请立即轮换旧 Key，并以 DeepSeek 平台用量/账单为准。

## 1. 本地 Windows（已在本机验证）

- 环境：Python 3.12.14；便携式 GCC 16.2（w64devkit）用于最终实验；同时支持 MSVC 14.51；Microsoft Edge。
- 步骤：

```powershell
cd cpp-code-doctor
Copy-Item .env.example .env
# 编辑 .env：DEEPSEEK_API_KEY=你的Key；LLM_MOCK=0
python app/server.py
```

- 访问：`http://127.0.0.1:8000`（真实服务，当前本地预览即此地址）
- 编译器：`app/compiler.py` 自动检测 g++/MSVC；在便携式 GCC 场景下从 `tools/` 自动发现。
- 本机实验数据：SQLite `data/cpp_code_doctor.db`，含 80 条实验运行和 20 条人工评分。

## 2. Render 免费部署（已选择）

### 2.1 前置条件

- 一个 GitHub 账号（创建空的 Public 仓库 `cpp-code-doctor`，不要初始化 README）；
- 一个 Render 账号（免费 Web Service 通常无需信用卡）；
- DeepSeek API Key。

### 2.2 通过 Render 控制台部署（无需 Render API Key）

1. 将本仓库推到 GitHub 的 `main` 分支。
2. Render Dashboard → **New → Web Service**（或 **New → Blueprint**，仓库含 `render.yaml`）。
3. 选择仓库；Runtime 选 **Docker**；Plan 选 **Free**；Region 选 **Singapore**；Health Check Path 填 `/api/health`。
4. 环境变量：`DEEPSEEK_API_KEY`（Secret）、`LLM_MOCK=0`、`APP_HOST=0.0.0.0`、`DEEPSEEK_MODEL=deepseek-chat`、`DAILY_LLM_LIMIT=120`、`REVIEW_PAGE_ENABLED=1`。
   - 如果使用 Blueprint，`render.yaml` 已配置除 `DEEPSEEK_API_KEY` 外的变量，部署时会提示填写 Secret。
5. 点击 Deploy；完成后得到 `https://<service>.onrender.com`。

### 2.3 Render 免费层特性

- 15 分钟无访问会休眠，再次访问冷启动约 30–90 秒；链接保持有效；
- 750 实例小时/月，足够一个 Web 服务；
- 免费实例本地磁盘在重新部署/重建时可能重置，因此 SQLite 学习记录在公网演示中可能不持久；实验数据与人工评分保存在本地并已写入报告；
- 服务监听端口由 Render 的 `PORT` 环境变量注入；`app/config.py` 已支持 `APP_PORT` 未设置时回退到 `PORT`。

### 2.4 通过 Render API 部署（可选，需要 Render API Key）

若作者在 `deploy/secrets.env` 中提供 `RENDER_API_KEY`，主代理可通过 `https://api.render.com/v1/services` 创建服务；GitHub 仓库仍需先推送到 `main`。创建后设置环境变量、查询部署状态并验证链接。

### 2.5 关于 Render 402 / 绑卡要求

2026-12-20 实际调用 Render API 创建 Free Web Service 时返回：

> HTTP 402 Payment information is required to complete this request.

即当前 workspace 需要先添加支付方式（即使选 Free）。这不是 API Key 或代码问题。**作者随后在 Render 绑定支付方式后重试成功，服务已上线。** 处理方式：

- **A. 在 Render Billing 添加支付方式**：Free 计划仍为 $0/月（Render 可能做 1 美元预授权验证），然后重跑 `python scripts/deploy_render.py --all`；
- **B. 改用 Zeabur Free（无需绑卡）**：用 GitHub 登录 Zeabur，Settings → API Keys 创建 Key，填入 `deploy/secrets.env` 的 `ZEABUR_API_KEY`；项目中 `Dockerfile` 可直接用于 Zeabur 的 Docker 构建；
- **C. Back4App Containers Free**：无需绑卡，但仅 0.25 CPU / 256 MB，g++ 编译可能偏紧；
- **D. 国内轻量服务器**：见第 3 节。

GitHub 仓库已推送成功：https://github.com/SFH-080530/cpp-code-doctor 。

## 3. 备选：国内轻量云服务器（更稳定，约 ¥10–30/月）

- 适合要求“不冷启动、长期稳定”的场景；Docker 部署脚本见 `deploy/deploy_server.sh` 与 `deploy/README.md`；
- 需要服务器公网 IP、SSH 访问；安全组放行 8000 端口；
- 购买、实名与付款需要作者本人完成；`deploy/id_ed25519_public.txt` 是部署用公钥。

## 4. 公网链接验收清单

- [ ] 使用无痕窗口访问，未登录可打开；
- [ ] 页面可加载案例、发起一次真实诊断（非 mock）；
- [ ] 诊断结果包含真实编译/测试结果；
- [ ] `/review` 可打开并显示 20 条实验输出及人工评分；
- [ ] 链接至少保持 1 个月（记录部署日期与到期检查日期）；
- [ ] API Key 仅存在环境变量，不在页面/源码/报告中泄露；
- [ ] 配置 `DAILY_LLM_LIMIT` 与每 IP 限流，避免公开链接被刷；
- [ ] 记录公网地址到 `.env` 的 `PUBLIC_BASE_URL` 并回填报告第 5 节。

## 5. 已验证的本机环境

- Python 3.12.14（仅标准库依赖）；
- 便携式 GCC 16.2（w64devkit）与 MSVC 14.51 双支持；
- Microsoft Edge（用于页面截图；无头模式在此受控环境需要 `danger-full-access` 权限）；
- 工作区：`C:\Users\sfh\Documents\deepseek-harness\default-workspace\cpp-code-doctor`。

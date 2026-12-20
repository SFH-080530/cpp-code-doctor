# 部署说明

> 当前上线方式：**Render 免费 Web Service**，地址 <https://cpp-code-doctor.onrender.com>。
> 下文的国内轻量云服务器（方案 B）保留为备用；部署脚本和 SSH 公钥仍可用。

## 1. 推荐购买

- 阿里云 / 腾讯云 / 华为云 **轻量应用服务器**；
- 2 核 2G 或 2 核 4G；Ubuntu 22.04/24.04；磁盘 40GB 起；地域选广州/上海等国内节点；
- 新用户/学生优惠价格以官网为准；
- 安全组/防火墙放行 **TCP 8000**（以及 SSH 22）；如后续绑域名再放行 80/443。

## 2. 更安全的 SSH 方式（推荐）

本机已生成部署用密钥对：

- 私钥：`deploy/id_ed25519`（**不要提交/外传**）
- 公钥：`deploy/id_ed25519_public.txt`

公钥内容：

```text
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEFzfLzUQYTD+0IsoQHZhkd1GvrFyqQeYwWie97Yu8aL cpp-code-doctor-deploy
```

购买服务器时选择“SSH 密钥对”，把上面的公钥添加进去；或登录服务器后把公钥追加到 `~/.ssh/authorized_keys`。
然后把服务器公网 IP 告诉我，我用私钥连接并部署。**不建议把 root 密码发在聊天里。**

## 3. 部署流程（主代理执行）

1. 本机打包：

```powershell
tar -czf deploy/cpp-code-doctor-deploy.tar.gz app data/cases data/kb Dockerfile .env.example render.yaml README.md
```

2. 上传（把 `<IP>` 替换为服务器公网 IP）：

```powershell
scp -i deploy/id_ed25519 deploy/cpp-code-doctor-deploy.tar.gz deploy/deploy_server.sh deploy/README.md root@<IP>:/tmp/
scp -i deploy/id_ed25519 .env root@<IP>:/tmp/cpp-code-doctor.env
```

3. 远程执行：

```powershell
ssh -i deploy/id_ed25519 root@<IP> "bash /tmp/deploy_server.sh"
```

脚本会安装 Docker、解压项目、构建镜像、启动容器并做 `/api/health` 检查。服务监听 `0.0.0.0:8000`，容器使用 `--restart unless-stopped`。

4. 验证：
   - `http://<IP>:8000` 打开首页；
   - `/review` 可访问；
   - 无痕窗口访问、发起一次真实诊断；
   - 记录部署日期，保证链接至少 1 个月有效。

## 4. 备选：Render 免费 + GitHub

如果暂时不购买服务器，可改用 Render 免费 Web Service：

- 需要 GitHub/GitLab 账号与 Render 账号；
- Render 免费层 750 实例小时/月，15 分钟无访问会休眠，冷启动约 30–90 秒；链接保持有效；
- 仓库中已包含 `Dockerfile` 与 `render.yaml`；`DEEPSEEK_API_KEY` 在 Render 控制台设置为 Secret；
- 部署后链接为 `https://<service>.onrender.com`。

## 5. 部署后检查清单

- [ ] 首页可访问，状态显示 “DeepSeek 就绪”；
- [ ] 案例 cpp-01 能完成一次真实诊断（编译/测试/模型调用）；
- [ ] `/review` 可访问并显示 20 条实验输出；
- [ ] 安全组放行 8000；API Key 不暴露；
- [ ] 记录部署日期与到期检查日期（至少 1 个月）；
- [ ] 把公网地址回填到 `.env` 的 `PUBLIC_BASE_URL` 与报告第 5 节。

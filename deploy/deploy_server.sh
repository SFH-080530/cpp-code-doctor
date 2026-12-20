#!/usr/bin/env bash
# Deploy C++ Code Doctor on a fresh Ubuntu/Debian server (root or sudo).
# Expected files in /tmp:
#   cpp-code-doctor-deploy.tar.gz
#   cpp-code-doctor.env
set -euo pipefail

APP_DIR=/opt/cpp-code-doctor
TAR=/tmp/cpp-code-doctor-deploy.tar.gz
ENV_FILE=/tmp/cpp-code-doctor.env

if [ ! -f "$TAR" ] || [ ! -f "$ENV_FILE" ]; then
  echo "缺少 $TAR 或 $ENV_FILE" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "==> 安装 Docker"
  apt-get update
  apt-get install -y docker.io ca-certificates curl
  systemctl enable --now docker
fi

echo "==> 准备应用目录 $APP_DIR"
mkdir -p "$APP_DIR"
tar -xzf "$TAR" -C "$APP_DIR"
cp "$ENV_FILE" "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"

echo "==> 构建镜像"
cd "$APP_DIR"
docker build -t cpp-code-doctor:1.0 .

echo "==> 启动容器"
docker rm -f cpp-code-doctor >/dev/null 2>&1 || true
docker run -d \
  --name cpp-code-doctor \
  --restart unless-stopped \
  -p 8000:8000 \
  --env-file .env \
  -e APP_HOST=0.0.0.0 \
  cpp-code-doctor:1.0

echo "==> 等待健康检查"
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8000/api/health >/tmp/cpp-health.json 2>/dev/null; then
    cat /tmp/cpp-health.json
    echo
    echo "部署完成：http://<服务器公网IP>:8000"
    exit 0
  fi
  sleep 3
done

echo "健康检查失败，最近日志：" >&2
docker logs --tail 80 cpp-code-doctor >&2
exit 1

#!/usr/bin/env bash
# ============================================================
#  智愿 · 一键部署脚本
#  用法：bash deploy.sh [命令]
# ============================================================
set -euo pipefail

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

# ── 前置检查 ──────────────────────────────────────────────
check_prereqs() {
    info "检查前置条件..."
    command -v docker   &>/dev/null || error "未安装 Docker，请先安装: https://docs.docker.com/engine/install/"
    command -v docker compose &>/dev/null || command -v docker-compose &>/dev/null || error "未安装 Docker Compose"
    docker info &>/dev/null || error "Docker 服务未启动，请运行: sudo systemctl start docker"
    info "前置条件 ✓"
}

# ── 初始化 ───────────────────────────────────────────────
init() {
    if [ ! -f .env.production ]; then
        warn "未找到 .env.production，正在从模板创建..."
        cat > .env.production << 'ENVEOF'
# ============================================================
#  智愿后端 · 生产环境配置
# ============================================================

LLM_PROVIDER=zhipu
ZHIPU_API_KEY=你的智谱API_KEY

DB_TYPE=sqlite

# ⚠️ 生产环境必须改！
# 生成方法：python3 -c "import secrets; print(secrets.token_urlsafe(32))"
JWT_SECRET=替换为随机生成的密钥

STATIC_DIR=/app/static
ENVEOF
        warn "请编辑 .env.production 填入真实密钥后重新运行 deploy.sh"
        error "中止部署。请先配置 .env.production"
    fi

    # 检查 JWT_SECRET 是否还是默认值
    if grep -q "替换为随机生成的密钥" .env.production 2>/dev/null; then
        warn "JWT_SECRET 仍是默认值！请先在 .env.production 中生成并替换"
        # 自动生成一个
        NEW_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))" 2>/dev/null || openssl rand -base64 32)
        sed -i "s|替换为随机生成的密钥|$NEW_SECRET|g" .env.production
        info "已自动生成 JWT_SECRET"
    fi
}

# ── 构建 & 启动 ──────────────────────────────────────────
deploy() {
    check_prereqs
    init

    info "构建 Docker 镜像..."
    docker compose build

    info "启动服务..."
    docker compose up -d

    info "等待服务就绪..."
    sleep 5

    # 健康检查
    if curl -sf http://localhost:8000/ &>/dev/null; then
        info "🎉 部署成功！"
        info "API 地址: http://$(hostname -I | awk '{print $1}'):80"
        info "前端页面: http://$(hostname -I | awk '{print $1}'):80/ui/zhiyuan_app.html"
    else
        warn "API 未响应，检查日志: docker compose logs zhiyuan-api"
    fi
}

# ── 停止 ─────────────────────────────────────────────────
stop() {
    info "停止服务..."
    docker compose down
    info "已停止"
}

# ── 查看日志 ─────────────────────────────────────────────
logs() {
    docker compose logs -f "${@:2}"
}

# ── 重新部署 ─────────────────────────────────────────────
redeploy() {
    info "重新部署..."
    docker compose down
    docker compose build --no-cache
    docker compose up -d
    info "重新部署完成"
}

# ── 状态 ─────────────────────────────────────────────────
status() {
    docker compose ps
    echo ""
    info "API 健康检查:"
    curl -sf http://localhost:8000/ 2>/dev/null && echo " ✓" || echo " ✗"
}

# ── 帮助 ─────────────────────────────────────────────────
usage() {
    cat << EOF
智愿 部署脚本
用法: bash deploy.sh [命令]

命令:
  deploy     首次部署（构建 + 启动）    [默认]
  stop       停止服务
  restart    重启服务
  redeploy   重新部署（清缓存重建）
  logs       查看日志（可追加服务名: logs zhiyuan-api）
  status     查看服务状态
  help       显示此帮助

示例:
  bash deploy.sh              # 首次部署
  bash deploy.sh redeploy     # 更新代码后重新部署
  bash deploy.sh logs zhiyuan-api  # 查看后端日志
EOF
}

# ── 主入口 ────────────────────────────────────────────────
case "${1:-deploy}" in
    deploy)   deploy   ;;
    stop)     stop     ;;
    restart)  docker compose restart ;;
    redeploy) redeploy ;;
    logs)     logs     ;;
    status)   status   ;;
    help|-h)  usage    ;;
    *)        error "未知命令: $1\n运行 bash deploy.sh help 查看帮助" ;;
esac

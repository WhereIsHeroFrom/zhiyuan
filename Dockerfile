# ── 多阶段构建 ─────────────────────────────────────────────
# 阶段1: 安装依赖
FROM python:3.11-slim AS builder

WORKDIR /build
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# 阶段2: 运行镜像
FROM python:3.11-slim

LABEL maintainer="zhiyuan"
LABEL description="智愿 - AI志愿填报助手"

# 时区
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

WORKDIR /app

# 从 builder 阶段复制已安装的依赖
COPY --from=builder /install /usr/local

# 复制后端代码
COPY backend/ .

# 复制前端静态文件到 /app/static/
COPY zhiyuan_app.html /app/static/
COPY data.js           /app/static/

# 创建数据目录（SQLite 数据库 + 日志）
RUN mkdir -p /app/data /app/logs

# 静态文件目录环境变量
ENV STATIC_DIR=/app/static
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# 非 root 用户运行（安全）
RUN useradd -m -s /bin/bash appuser && chown -R appuser:appuser /app
USER appuser

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

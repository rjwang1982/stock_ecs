# 股票技术分析 API - Docker 配置
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-02

# 使用官方 Python 3.13 Alpine 镜像（ARM64 架构）
FROM --platform=linux/arm64 python:3.13-alpine

# 设置工作目录
WORKDIR /app

# 安装系统依赖（pandas/numpy 需要）
RUN apk add --no-cache \
    gcc \
    musl-dev \
    linux-headers \
    curl

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 5000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# 启动应用
CMD ["python", "app.py"]
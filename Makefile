# 股票分析 API - Makefile
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-02

.PHONY: help install run test build deploy clean docker-build docker-run docker-stop

# 默认目标
help:
	@echo "股票分析 API - 可用命令:"
	@echo ""
	@echo "开发环境:"
	@echo "  install     - 安装依赖到虚拟环境"
	@echo "  run         - 启动本地开发服务器"
	@echo "  test        - 运行测试"
	@echo "  test-local  - 运行本地部署测试"
	@echo "  clean       - 清理临时文件"
	@echo "  cleanup     - 完整清理（包括容器和镜像）"
	@echo ""
	@echo "Docker:"
	@echo "  docker-build - 构建 Docker 镜像"
	@echo "  docker-run   - 运行 Docker 容器"
	@echo "  docker-stop  - 停止 Docker 容器"
	@echo "  docker-logs  - 查看容器日志"
	@echo ""
	@echo "部署:"
	@echo "  build       - 构建并推送镜像到 ECR"
	@echo "  deploy      - 部署到 ECS"
	@echo "  verify      - 验证部署状态"
	@echo ""

# 安装依赖
install:
	@echo "📦 安装依赖..."
	python3 -m venv venv || true
	. venv/bin/activate && pip install --upgrade pip
	. venv/bin/activate && pip install -r requirements.txt
	@echo "✅ 依赖安装完成"

# 启动本地开发服务器
run:
	@echo "🚀 启动本地开发服务器..."
	./scripts/run-local.sh

# 运行测试
test:
	@echo "🧪 运行测试..."
	python3 -m pytest tests/ -v --tb=short

# 本地部署测试
test-local:
	@echo "🧪 运行本地部署测试..."
	@echo "🐳 启动 Docker 容器..."
	docker-compose up -d
	@echo "⏳ 等待服务启动..."
	sleep 5
	@echo "🧪 测试健康检查..."
	curl -f http://localhost:8080/health || (echo "❌ 健康检查失败" && exit 1)
	@echo "✅ 本地部署测试通过"

# 清理临时文件
clean:
	@echo "🧹 清理临时文件..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@echo "✅ 清理完成"

# 完整清理（包括容器和镜像）
cleanup:
	@echo "🧹 执行完整清理..."
	./scripts/cleanup.sh

# Docker 构建
docker-build:
	@echo "🐳 构建 Docker 镜像..."
	docker build -t stock-analysis-api:latest .
	@echo "✅ Docker 镜像构建完成"

# Docker 运行
docker-run:
	@echo "🐳 启动 Docker 容器..."
	docker-compose up -d
	@echo "✅ Docker 容器已启动"
	@echo "📍 访问地址: http://localhost:5000"

# Docker 停止
docker-stop:
	@echo "🐳 停止 Docker 容器..."
	docker-compose down
	@echo "✅ Docker 容器已停止"

# Docker 日志
docker-logs:
	@echo "📋 查看容器日志..."
	docker-compose logs -f stock-api

# 构建并推送到 ECR
build:
	@echo "🏗️ 构建并推送镜像..."
	./scripts/build.sh

# 部署到 ECS
deploy:
	@echo "🚀 部署到 ECS..."
	./scripts/deploy.sh

# 运行完整测试套件
test-full:
	@echo "🧪 运行完整测试套件..."
	python3 -m pytest tests/ -v --tb=short
	@echo "🧪 运行本地部署测试..."
	make test-local

# 验证AWS部署
verify:
	@echo "🔍 验证 AWS 部署状态..."
	./scripts/verify-aws-deployment.sh
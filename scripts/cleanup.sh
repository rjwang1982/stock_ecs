#!/bin/bash

# 股票分析 API - 清理脚本
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-03

set -e

echo "🧹 开始清理本地开发和测试资源..."

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 停止 Docker 容器
echo -e "${BLUE}🐳 停止 Docker 容器...${NC}"
if docker-compose ps | grep -q "stock-analysis-api"; then
    docker-compose down
    echo -e "${GREEN}✅ Docker 容器已停止${NC}"
else
    echo -e "${YELLOW}ℹ️ 没有运行中的容器${NC}"
fi

# 清理临时文件
echo -e "${BLUE}🗑️ 清理临时文件...${NC}"
rm -f /tmp/response.json
echo -e "${GREEN}✅ 临时文件已清理${NC}"

# 清理 Python 缓存
echo -e "${BLUE}🐍 清理 Python 缓存...${NC}"
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
echo -e "${GREEN}✅ Python 缓存已清理${NC}"

# 可选：清理 Docker 镜像
read -p "是否删除 Docker 镜像？(y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${BLUE}🗑️ 删除 Docker 镜像...${NC}"
    docker rmi stock-analysis-api:latest 2>/dev/null || echo -e "${YELLOW}⚠️ 镜像不存在或无法删除${NC}"
    echo -e "${GREEN}✅ Docker 镜像已删除${NC}"
else
    echo -e "${YELLOW}ℹ️ 保留 Docker 镜像${NC}"
fi

# 可选：清理虚拟环境
if [ -d "venv" ]; then
    read -p "是否删除虚拟环境？(y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${BLUE}🗑️ 删除虚拟环境...${NC}"
        rm -rf venv
        echo -e "${GREEN}✅ 虚拟环境已删除${NC}"
    else
        echo -e "${YELLOW}ℹ️ 保留虚拟环境${NC}"
    fi
fi

# 检查清理结果
echo -e "\n${BLUE}📋 清理结果检查:${NC}"

echo -n "  Docker 容器: "
if docker ps -a | grep -q stock; then
    echo -e "${RED}仍有相关容器${NC}"
else
    echo -e "${GREEN}已清理${NC}"
fi

echo -n "  Docker 网络: "
if docker network ls | grep -q stock; then
    echo -e "${RED}仍有相关网络${NC}"
else
    echo -e "${GREEN}已清理${NC}"
fi

echo -n "  临时文件: "
if [ -f "/tmp/response.json" ]; then
    echo -e "${RED}仍存在${NC}"
else
    echo -e "${GREEN}已清理${NC}"
fi

echo -n "  Python 缓存: "
if find . -name "*.pyc" -o -name "__pycache__" | grep -q .; then
    echo -e "${RED}仍存在${NC}"
else
    echo -e "${GREEN}已清理${NC}"
fi

echo -e "\n${GREEN}🎉 清理完成！${NC}"
echo -e "\n${BLUE}💡 提示:${NC}"
echo -e "  - Docker 镜像已保留，可用于快速重新部署"
echo -e "  - 虚拟环境已保留，可用于本地开发"
echo -e "  - 如需完全清理，请手动删除相关资源"
#!/bin/bash

# 股票分析 API - 本地运行脚本
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-03

set -e

echo "🚀 启动股票分析 API 本地开发环境..."

# 检查 Python 版本
if ! command -v python3 &> /dev/null; then
    echo "❌ 错误: 未找到 python3，请先安装 Python 3.x"
    exit 1
fi

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
echo "🔧 激活虚拟环境..."
source venv/bin/activate

# 安装依赖
echo "📦 安装依赖..."
pip install --upgrade pip
pip install -r requirements.txt

# 检查环境变量文件
if [ ! -f ".env" ]; then
    echo "⚙️ 创建环境变量文件..."
    cp .env.example .env
    echo "✅ 已创建 .env 文件，使用默认配置"
fi

# 设置环境变量
export FLASK_ENV=development
export FLASK_DEBUG=false
export FLASK_HOST=0.0.0.0
export FLASK_PORT=5000
export VALID_TOKENS=xue123,xue1234,dev_token
export LOG_LEVEL=INFO

echo ""
echo "🎯 启动配置:"
echo "   - 环境: development"
echo "   - 端口: 5000"
echo "   - 访问地址: http://localhost:5000"
echo "   - 健康检查: http://localhost:5000/health"
echo "   - 测试接口: http://localhost:5000/test-stock/600519?token=xue123"
echo ""

# 启动应用
echo "🚀 启动 Flask 应用..."
python app.py
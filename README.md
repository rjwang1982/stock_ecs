# 股票技术分析 API - ECS 极简架构

**作者：** RJ.Wang  
**邮箱：** wangrenjun@gmail.com  
**创建时间：** 2025-11-02  
**版本：** v2.0 (ECS 版本)

![项目预览](preview.png)

基于 AWS ECS 的容器化股票技术分析 API，采用极简架构设计，仅使用 3 个 AWS 服务实现完整功能。

## ✨ 核心特性

### 🏗️ 极简架构
- **仅 3 个 AWS 服务**: ECS + ALB + ECR
- **简单即稳定**: 最少依赖，最高可靠性
- **容器化部署**: Docker 容器，一键部署
- **成本优化**: 固定成本模型，可预测的运行费用

### 📊 技术分析功能
- **多市场支持**: A股、港股、美股、ETF、LOF 等多个市场
- **技术指标计算**: 
  - 移动平均线（MA5、MA20、MA60）
  - 相对强弱指数（RSI）
  - MACD 指标
  - 布林带（Bollinger Bands）
  - 平均真实波幅（ATR）
  - 成交量分析
- **智能评分系统**: 基于多维度技术指标的综合评分（0-100分）
- **投资建议**: 根据技术分析结果提供买入/卖出/持有建议

### 🔐 安全认证
- Bearer Token 认证机制
- 支持多个有效 Token 配置
- 查询参数和请求头双重认证支持

### ⚡ 性能优化
- **内存缓存**: Python 字典缓存，5分钟 TTL
- **轻量级框架**: Flask 框架，启动快速
- **容器优化**: Alpine Linux 基础镜像

## 🏗️ 架构设计

### 整体架构图

```
Internet
    ↓
┌─────────────────┐
│ Application     │  ← 公网访问，负载均衡
│ Load Balancer   │
│ (ALB)          │
└─────────────────┘
    ↓
┌─────────────────┐
│ ECS Service     │  ← 容器运行，自动扩缩容
│ (Fargate)       │
│ Flask App:5000  │
└─────────────────┘
    ↑
┌─────────────────┐
│ Elastic         │  ← 镜像存储
│ Container       │
│ Registry (ECR)  │
└─────────────────┘
```

### 服务职责

| 服务 | 职责 | 配置 |
|------|------|------|
| **ALB** | HTTP 请求路由和负载均衡 | 监听 80/443 端口，转发到容器 5000 端口 |
| **ECS** | 运行 Flask 容器应用 | Fargate 模式，单容器，512MB 内存 |
| **ECR** | 存储 Docker 镜像 | 私有仓库，存储应用镜像 |

## 🚀 快速开始

### 前置要求

- **Docker**: 用于构建容器镜像
- **AWS CLI**: 配置 AWS 凭证
- **Python 3.13**: 本地开发环境（可选）

### 一键部署

```bash
# 克隆项目
git clone <repository-url>
cd stock-ecs-api

# 使用 Makefile 部署（推荐）
make deploy

# 或者使用部署脚本
./scripts/deploy.sh
```

### 常用命令

```bash
# 查看所有可用命令
make help

# 本地开发
make dev

# 构建镜像
make build

# 部署到 AWS
make deploy

# 测试 API
make test

# 查看日志
make logs
```

## 📋 API 接口

### 1. 健康检查
```http
GET /health
```

**响应示例**:
```json
{
  "status": "healthy",
  "service": "stock-analysis-api",
  "timestamp": "2025-11-02T10:30:00Z"
}
```

### 2. 股票测试接口（浏览器友好）
```http
GET /test-stock/{stock_code}?token={your_token}&market={market_type}
```

**参数说明**:
- `stock_code`: 股票代码（如：600519、00700、AAPL）
- `token`: 认证令牌
- `market`: 市场类型（A/HK/US/ETF/LOF）

**示例**:
```bash
curl "https://your-alb-domain.com/test-stock/600519?token=xue123&market=A"
```

### 3. 股票分析主接口
```http
POST /analyze-stock
Authorization: Bearer {your_token}
Content-Type: application/json

{
  "stock_code": "600519",
  "market_type": "A",
  "start_date": "20240101",
  "end_date": "20241031"
}
```

**响应示例**:
```json
{
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*"
  },
  "body": {
    "stock_code": "600519",
    "market_type": "A",
    "analysis_date": "2025-11-02",
    "score": 85,
    "price": 1680.50,
    "recommendation": "建议买入",
    "technical_indicators": {
      "MA5": 1675.20,
      "MA20": 1650.30,
      "RSI": 65.5,
      "MACD": 12.5
    }
  }
}
```

## 🛠️ 本地开发

### 环境设置

```bash
# 创建虚拟环境
python3.13 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 设置环境变量
cp .env.example .env
# 编辑 .env 文件，设置必要的环境变量

# 启动应用
python app.py
```

### Docker 本地测试

```bash
# 构建镜像
docker build -t stock-api .

# 运行容器
docker run -p 5000:5000 --env-file .env stock-api

# 测试 API
curl http://localhost:5000/health
```

### 使用 docker-compose

```bash
# 启动完整开发环境
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

## 📊 使用示例

### 浏览器测试
```
https://your-alb-domain.com/test-stock/600519?token=xue123
```

### cURL 测试
```bash
# 分析贵州茅台
curl -X POST "https://your-alb-domain.com/analyze-stock" \
  -H "Authorization: Bearer xue123" \
  -H "Content-Type: application/json" \
  -d '{
    "stock_code": "600519",
    "market_type": "A"
  }'
```

### Python 客户端
```python
import requests

url = "https://your-alb-domain.com/analyze-stock"
headers = {
    "Authorization": "Bearer xue123",
    "Content-Type": "application/json"
}
data = {
    "stock_code": "600519",
    "market_type": "A"
}

response = requests.post(url, headers=headers, json=data)
result = response.json()
print(f"股票评分: {result['body']['score']}")
print(f"投资建议: {result['body']['recommendation']}")
```

## 🚀 部署指南

详细的部署步骤请参考：[AWS 部署指南](docs/AWS_DEPLOYMENT_GUIDE.md)

### AWS 基础设施部署

```bash
# 1. 部署 CloudFormation 基础设施
aws cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-infrastructure \
  --parameter-overrides file://infrastructure/parameters.json \
  --capabilities CAPABILITY_IAM \
  --region cn-northwest-1

# 2. 构建和推送镜像
./scripts/build.sh

# 3. 部署应用
./scripts/deploy.sh

# 4. 测试部署
./scripts/test.sh
```

### 快速部署（推荐）

```bash
# 一键部署所有组件
make deploy-all
```

## 💰 成本估算

基于中等使用量（1000次调用/天）：

| 服务 | 配置 | 月成本 (USD) |
|------|------|-------------|
| ECS Fargate | 0.25 vCPU, 0.5GB | ~$10 |
| ALB | 标准负载均衡器 | ~$20 |
| ECR | 镜像存储 | ~$1 |
| CloudWatch | 日志和指标 | ~$2 |
| **总计** | | **~$33** |

*基于容器的固定成本模型，无冷启动延迟*

## 🔧 运维管理

### 监控和日志

```bash
# 查看 ECS 服务状态
aws ecs describe-services \
  --cluster stock-analysis-cluster \
  --services stock-analysis-api

# 查看容器日志
aws logs tail "/ecs/stock-analysis-api" --follow

# 查看 ALB 访问日志
aws logs tail "/aws/applicationloadbalancer/app/stock-analysis-alb" --follow
```

### 扩缩容管理

```bash
# 手动调整服务实例数
aws ecs update-service \
  --cluster stock-analysis-cluster \
  --service stock-analysis-api \
  --desired-count 2

# 查看服务扩缩容状态
aws ecs describe-services \
  --cluster stock-analysis-cluster \
  --services stock-analysis-api \
  --query 'services[0].{desired:desiredCount,running:runningCount,pending:pendingCount}'
```

### 应用更新

```bash
# 更新应用（零停机部署）
./scripts/deploy.sh

# 回滚到上一版本
aws ecs update-service \
  --cluster stock-analysis-cluster \
  --service stock-analysis-api \
  --task-definition stock-analysis-api:previous-revision
```

## 🔒 安全考虑

### 网络安全
- ALB 仅开放 80/443 端口
- 容器仅开放 5000 端口给 ALB
- 使用 AWS 安全组限制访问

### 应用安全
- Bearer Token 认证
- 输入参数验证
- 错误信息不暴露敏感信息

### 镜像安全
- 使用官方 Python Alpine 基础镜像
- 定期更新依赖包
- ECR 漏洞扫描

## 📚 文档

- [API 使用指南](docs/API_USAGE.md) - 详细的 API 使用说明
- [本地部署指南](docs/DEPLOYMENT.md) - 本地开发环境部署
- [AWS 部署指南](docs/AWS_DEPLOYMENT_GUIDE.md) - 完整的 AWS ECS 部署方案
- [故障排除指南](MAINTENANCE.md) - 常见问题和解决方案

## 🤝 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 支持

如有问题或建议，请发送邮件至 wangrenjun@gmail.com

---

**⚡ 基于 AWS ECS 极简架构的股票技术分析 API**

*作者: RJ.Wang | 邮箱: wangrenjun@gmail.com | 版本: v2.0*
# ECS 部署指南

**作者：** RJ.Wang  
**邮箱：** wangrenjun@gmail.com  
**创建时间：** 2025-11-02  
**更新时间：** 2025-11-02

本文档详细说明如何部署股票技术分析 ECS API 到 AWS 中国区宁夏（cn-northwest-1）。

## ⚠️ 重要提醒

**部署前必读**: 请先阅读 [AWS 部署问题排查指南](AWS_DEPLOYMENT_TROUBLESHOOTING.md) 了解常见问题和解决方案，避免重复遇到已知问题。

## 目录

- [前置要求](#前置要求)
- [环境准备](#环境准备)
- [构建和部署](#构建和部署)
- [部署验证](#部署验证)
- [环境变量配置](#环境变量配置)
- [故障排除](#故障排除)

## 前置要求

### 必需工具

1. **AWS CLI v2**
   ```bash
   # macOS
   brew install awscli
   
   # Linux
   curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
   unzip awscliv2.zip
   sudo ./aws/install
   ```

2. **Docker**
   ```bash
   # macOS
   brew install --cask docker
   
   # Linux (Ubuntu)
   sudo apt-get update
   sudo apt-get install docker.io
   sudo systemctl start docker
   sudo systemctl enable docker
   ```

3. **Python 3.13** (可选，用于本地开发)
   ```bash
   # macOS
   brew install python@3.13
   
   # Linux
   sudo apt-get install python3.13 python3.13-venv
   ```

### AWS 账户要求

- AWS 中国区账户
- 具有以下权限的 IAM 用户或角色：
  - CloudFormation 完整权限
  - ECS 完整权限
  - ECR 完整权限
  - ALB 完整权限
  - IAM 角色创建和管理权限
  - CloudWatch Logs 权限

## 环境准备

### 1. 配置 AWS CLI

⚠️ **重要**: 本项目统一使用 `susermt` AWS Profile，所有 AWS CLI 命令都必须添加 `--profile susermt` 参数。

```bash
# 配置 AWS 凭证（使用 susermt 配置文件）
aws configure --profile susermt
```

输入以下信息：
- AWS Access Key ID: `你的访问密钥ID`
- AWS Secret Access Key: `你的秘密访问密钥`
- Default region name: `cn-northwest-1`
- Default output format: `json`

### 2. 验证 AWS 配置

```bash
# 验证配置
aws sts get-caller-identity --profile susermt

# 预期输出示例
{
    "UserId": "AIDACKCEVSQ6C2EXAMPLE",
    "Account": "123456789012",
    "Arn": "arn:aws-cn:iam::123456789012:user/username"
}
```

### 3. 启动 Docker

确保 Docker 服务正在运行：
```bash
# 检查 Docker 状态
docker --version
docker ps

# 登录到 ECR（如果需要推送镜像）
aws ecr get-login-password --region cn-northwest-1 --profile susermt | \
  docker login --username AWS --password-stdin <account-id>.dkr.ecr.cn-northwest-1.amazonaws.com.cn
```

## 构建和部署

### 方法一：使用自动化脚本（推荐）

```bash
# 进入项目目录
cd stock-ecs-api

# 一键部署所有组件
make deploy-all

# 或者分步部署
make build        # 构建 Docker 镜像
make push         # 推送镜像到 ECR
make deploy       # 部署 CloudFormation 堆栈
```

### 方法二：手动步骤

#### 1. 部署基础设施

⚠️ **注意**: 确保使用正确的栈名称和参数文件。

```bash
# 部署 CloudFormation 基础设施
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-api-prod \
  --parameter-overrides file://infrastructure/parameters.json \
  --capabilities CAPABILITY_NAMED_IAM \
  --region cn-northwest-1
```

#### 2. 构建 Docker 镜像

⚠️ **架构重要性**: 确保构建 ARM64 架构镜像以匹配 ECS Fargate Graviton2 处理器。

```bash
# 构建 ARM64 架构应用镜像
docker build --platform linux/arm64 -t stock-analysis-api .

# 标记镜像用于 ECR
docker tag stock-analysis-api:latest \
  856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest
```

#### 3. 推送镜像到 ECR

⚠️ **ECR 仓库**: 使用现有的 `stock-analysis-api-prod` 仓库，无需重复创建。

```bash
# 登录 ECR
aws --profile susermt ecr get-login-password --region cn-northwest-1 | \
  docker login --username AWS --password-stdin 856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn

# 推送镜像
docker push 856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest

# 验证镜像架构
docker manifest inspect 856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest
```

#### 4. 部署 ECS 服务

```bash
# 更新 ECS 服务使用新镜像
aws ecs update-service \
  --cluster stock-analysis-cluster \
  --service stock-analysis-api \
  --force-new-deployment \
  --region cn-northwest-1 \
  --profile susermt
```

## 部署验证

### 1. 检查基础设施状态

```bash
# 查看 CloudFormation 堆栈
aws cloudformation describe-stacks \
  --stack-name stock-analysis-infrastructure \
  --region cn-northwest-1 \
  --profile susermt
```

### 2. 检查 ECS 服务状态

```bash
# 查看 ECS 集群状态
aws ecs describe-clusters \
  --clusters stock-analysis-cluster \
  --region cn-northwest-1 \
  --profile susermt

# 查看 ECS 服务状态
aws ecs describe-services \
  --cluster stock-analysis-cluster \
  --services stock-analysis-api \
  --region cn-northwest-1 \
  --profile susermt
```

### 3. 获取 ALB 端点

```bash
# 获取 ALB DNS 名称
aws cloudformation describe-stacks \
  --stack-name stock-analysis-infrastructure \
  --region cn-northwest-1 \
  --profile susermt \
  --query 'Stacks[0].Outputs[?OutputKey==`LoadBalancerDNS`].OutputValue' \
  --output text
```

### 4. 测试 API 端点

```bash
# 设置 ALB URL（替换为实际 DNS 名称）
ALB_URL="http://stock-analysis-alb-123456789.cn-northwest-1.elb.amazonaws.com.cn"

# 测试健康检查
curl "$ALB_URL/health"

# 测试根路径
curl "$ALB_URL/"

# 测试股票查询（需要有效 token）
curl "$ALB_URL/test-stock/600519?token=xue123"

# 测试股票分析（POST 请求）
curl -X POST "$ALB_URL/analyze-stock" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer xue123" \
  -d '{
    "stock_code": "600519",
    "market_type": "A",
    "start_date": "20231101",
    "end_date": "20241031"
  }'
```

### 5. 查看日志

```bash
# 查看 ECS 任务日志
aws logs tail "/ecs/stock-analysis-api" \
  --region cn-northwest-1 \
  --profile susermt \
  --follow

# 查看 ALB 访问日志（如果启用）
aws logs tail "/aws/applicationloadbalancer/app/stock-analysis-alb" \
  --region cn-northwest-1 \
  --profile susermt \
  --follow
```

## 环境变量配置

### 在 CloudFormation 模板中配置

编辑 `infrastructure/cloudformation-template.yaml` 文件中的 Parameters 部分：

```yaml
Parameters:
  ValidTokens:
    Type: String
    Default: "token1,token2,token3"
    Description: Valid authentication tokens (comma separated)
    NoEcho: true
  
  LogLevel:
    Type: String
    Default: INFO
    AllowedValues: [DEBUG, INFO, WARNING, ERROR]
```

### 使用 .env 文件

创建 `.env` 文件（基于 `.env.example`）：

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑环境变量
vim .env
```

### 部署时覆盖参数

```bash
aws cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-infrastructure \
  --parameter-overrides \
    Environment=prod \
    LogLevel=DEBUG \
    ValidTokens="prod-token1,prod-token2" \
  --capabilities CAPABILITY_IAM \
  --region cn-northwest-1 \
  --profile susermt
```

### 通过 AWS Console 修改

1. 登录 AWS 控制台
2. 进入 ECS 服务
3. 找到股票分析任务定义
4. 创建新版本并修改环境变量
5. 更新 ECS 服务使用新的任务定义

## 故障排除

### 常见问题

#### 1. Docker 构建失败

**问题**: Docker 镜像构建失败
```bash
Error: Cannot connect to the Docker daemon
```

**解决方案**:
```bash
# 启动 Docker 服务
sudo systemctl start docker

# 或者在 macOS 上启动 Docker Desktop
open -a Docker

# 检查 Docker 状态
docker --version
docker ps
```

#### 2. ECR 推送失败

**问题**: 推送镜像到 ECR 失败
```bash
Error: denied: User: arn:aws-cn:iam::123456789012:user/username is not authorized to perform: ecr:BatchCheckLayerAvailability
```

**解决方案**:
```bash
# 重新登录 ECR
aws ecr get-login-password --region cn-northwest-1 --profile susermt | \
  docker login --username AWS --password-stdin <account-id>.dkr.ecr.cn-northwest-1.amazonaws.com.cn

# 确保 ECR 仓库存在
aws ecr create-repository \
  --repository-name stock-analysis-api \
  --region cn-northwest-1 \
  --profile susermt
```

#### 3. 部署权限错误

**问题**: 部署时权限不足
```bash
User: arn:aws-cn:iam::123456789012:user/username is not authorized to perform: cloudformation:CreateStack
```

**解决方案**:
确保 IAM 用户具有必要权限，或联系管理员添加以下策略：
```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "cloudformation:*",
                "ecs:*",
                "ecr:*",
                "elasticloadbalancing:*",
                "iam:CreateRole",
                "iam:AttachRolePolicy",
                "iam:PassRole",
                "logs:*",
                "ec2:*"
            ],
            "Resource": "*"
        }
    ]
}
```

#### 4. ECS 任务启动失败

**问题**: ECS 任务无法启动
```bash
Task stopped with reason: Task failed to start
```

**解决方案**:
```bash
# 查看任务详细信息
aws ecs describe-tasks \
  --cluster stock-analysis-cluster \
  --tasks <task-arn> \
  --region cn-northwest-1 \
  --profile susermt

# 检查任务定义
aws ecs describe-task-definition \
  --task-definition stock-analysis-api \
  --region cn-northwest-1 \
  --profile susermt

# 查看容器日志
aws logs get-log-events \
  --log-group-name "/ecs/stock-analysis-api" \
  --log-stream-name "ecs/stock-analysis-api/<task-id>" \
  --region cn-northwest-1 \
  --profile susermt
```

#### 5. ALB 健康检查失败

**问题**: ALB 健康检查失败，目标不健康
```bash
Target health check failed
```

**解决方案**:
```bash
# 检查目标组健康状态
aws elbv2 describe-target-health \
  --target-group-arn <target-group-arn> \
  --region cn-northwest-1 \
  --profile susermt

# 检查容器是否在正确端口监听
docker exec -it <container-id> netstat -tlnp

# 测试容器内部健康检查
docker exec -it <container-id> curl http://localhost:5000/health
```

#### 6. 应用无响应

**问题**: 应用部署成功但无响应
```bash
curl: (7) Failed to connect to ALB
```

**解决方案**:
1. 检查安全组配置，确保 ALB 可以访问容器端口
2. 检查容器是否正常运行
3. 查看应用日志排查启动问题
4. 验证环境变量配置是否正确

### 调试技巧

#### 1. 本地测试

```bash
# 使用 Docker 本地测试
docker build -t stock-api .
docker run -p 5000:5000 --env-file .env stock-api

# 在另一个终端测试
curl http://localhost:5000/health
```

#### 2. 使用 docker-compose 调试

```bash
# 启动完整开发环境
docker-compose up -d

# 查看日志
docker-compose logs -f stock-api

# 进入容器调试
docker-compose exec stock-api /bin/sh
```

#### 3. 查看详细日志

```bash
# 实时查看 ECS 日志
aws logs tail "/ecs/stock-analysis-api" \
  --region cn-northwest-1 \
  --profile susermt \
  --follow

# 查看特定时间段的日志
aws logs filter-log-events \
  --log-group-name "/ecs/stock-analysis-api" \
  --start-time 1699000000000 \
  --end-time 1699086400000 \
  --region cn-northwest-1 \
  --profile susermt
```

## 更新和回滚

### 更新部署

```bash
# 构建新镜像
docker build -t stock-analysis-api .

# 推送到 ECR
docker tag stock-analysis-api:latest \
  <account-id>.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api:latest
docker push <account-id>.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api:latest

# 强制更新 ECS 服务
aws ecs update-service \
  --cluster stock-analysis-cluster \
  --service stock-analysis-api \
  --force-new-deployment \
  --region cn-northwest-1 \
  --profile susermt
```

### 回滚到上一版本

```bash
# 查看任务定义历史
aws ecs list-task-definitions \
  --family-prefix stock-analysis-api \
  --region cn-northwest-1 \
  --profile susermt

# 回滚到上一版本
aws ecs update-service \
  --cluster stock-analysis-cluster \
  --service stock-analysis-api \
  --task-definition stock-analysis-api:previous-revision \
  --region cn-northwest-1 \
  --profile susermt
```

## 清理资源

### 删除整个堆栈

```bash
# 删除 CloudFormation 堆栈（会删除所有相关资源）
aws cloudformation delete-stack \
  --stack-name stock-analysis-infrastructure \
  --region cn-northwest-1 \
  --profile susermt

# 确认删除状态
aws cloudformation describe-stacks \
  --stack-name stock-analysis-infrastructure \
  --region cn-northwest-1 \
  --profile susermt
```

### 清理 ECR 镜像

```bash
# 删除 ECR 仓库中的所有镜像
aws ecr batch-delete-image \
  --repository-name stock-analysis-api \
  --image-ids imageTag=latest \
  --region cn-northwest-1 \
  --profile susermt

# 删除 ECR 仓库
aws ecr delete-repository \
  --repository-name stock-analysis-api \
  --force \
  --region cn-northwest-1 \
  --profile susermt
```

### 清理本地构建文件

```bash
# 清理 Docker 镜像
docker rmi stock-analysis-api
docker system prune -f

# 清理构建缓存
docker builder prune -f
```

## 本地部署测试

在部署到 AWS ECS 之前，建议先进行本地测试验证。

### 构建和启动

```bash
# 构建 Docker 镜像
make build

# 启动服务
make run

# 验证部署
make verify
```

### 部署验证

使用验证脚本检查部署状态：

```bash
./scripts/verify-deployment.sh
```

验证内容包括：
- ✅ Docker 容器运行状态
- ✅ 健康检查端点
- ✅ 股票分析 API 功能
- ✅ 缓存统计功能

### 本地访问地址

- **API 基础地址**: http://localhost:8080
- **健康检查**: http://localhost:8080/health
- **API 文档**: http://localhost:8080/
- **缓存统计**: http://localhost:8080/cache/stats?token=xue123

### 本地测试示例

```bash
# 测试健康检查
curl http://localhost:8080/health

# 测试股票分析 (GET)
curl "http://localhost:8080/test-stock/000001?token=xue123&market=A"

# 测试股票分析 (POST)
curl -X POST "http://localhost:8080/analyze-stock" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer xue123" \
  -d '{"stock_code": "000001", "market_type": "A"}'

# 测试缓存统计
curl "http://localhost:8080/cache/stats?token=xue123"
```

## 下一步

部署完成后，请参考以下文档：
- [API 使用指南](API_USAGE.md) - 了解如何使用 API
- [运维监控指南](MAINTENANCE.md) - 了解如何监控和维护系统

---

**作者：** RJ.Wang  
**邮箱：** wangrenjun@gmail.com  
**文档版本：** v2.0  
**最后更新：** 2025-11-02  
**适用于：** AWS ECS, 容器化部署, 中国区部署
# AWS ECS 部署完整指南

**作者：** RJ.Wang  
**邮箱：** wangrenjun@gmail.com  
**创建时间：** 2025-11-03  
**版本：** v2.0 - 生产就绪版本

## 🎯 概述

本指南基于实际部署经验，提供股票技术分析 API 在 AWS ECS 上的完整部署方案。采用**分步部署策略**确保部署成功，支持 ARM64 架构和中国区域特殊配置。

## 🚀 快速开始

### 一键部署（推荐）
```bash
# 完整自动化部署
./scripts/deploy-full.sh

# 验证部署状态
./scripts/verify-aws-deployment.sh
```

### 手动分步部署
```bash
# 第一步：ECR + 镜像
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/ecr-only-template.yaml \
  --stack-name stock-analysis-api-ecr \
  --parameter-overrides ProjectName=stock-analysis-api Environment=prod \
  --region cn-northwest-1

./scripts/build.sh

# 第二步：完整基础设施
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-api-prod \
  --parameter-overrides file://infrastructure/parameters.json \
  --capabilities CAPABILITY_NAMED_IAM \
  --region cn-northwest-1
```

## 🚨 核心原则：分步部署策略

### ⚠️ 为什么必须分步部署？

**问题**: ECS 服务创建时，如果任务定义引用的 ECR 镜像不存在，会触发 ECS Deployment Circuit Breaker，导致整个 CloudFormation 栈回滚失败。

**错误信息**:
```
Error occurred during operation 'ECS Deployment Circuit Breaker was triggered'
```

**解决方案**: 强制采用两步部署策略，确保镜像存在后再创建 ECS 服务。

### ✅ 分步部署流程

#### 第一步：ECR 仓库和镜像构建
1. **创建 ECR 仓库**
2. **构建 ARM64 镜像**
3. **推送镜像到 ECR**
4. **验证镜像存在**

#### 第二步：完整基础设施部署
1. **部署 CloudFormation 模板**
2. **创建 ECS 集群和服务**
3. **配置 ALB 负载均衡器**
4. **验证部署状态**

## 🏗️ ARM64 架构要求

### 🚨 重要：必须使用 ARM64 架构

AWS ECS Fargate 使用 Graviton2 处理器，**必须构建 ARM64 架构镜像**，否则容器无法运行。

### 全链路 ARM64 配置

#### 1. Dockerfile 配置
```dockerfile
# 明确指定 ARM64 平台
FROM --platform=linux/arm64 python:3.13-alpine

# 其他配置保持不变...
```

#### 2. Docker 构建命令
```bash
# 构建时指定 ARM64 平台
docker build --platform linux/arm64 -t stock-analysis-api .

# 验证镜像架构
docker inspect stock-analysis-api | jq '.[0].Architecture'
# 输出应该是: "arm64"
```

#### 3. ECS 任务定义配置
```yaml
# infrastructure/cloudformation-template.yaml
RuntimePlatform:
  CpuArchitecture: ARM64
  OperatingSystemFamily: LINUX
```

#### 4. 验证镜像架构
```bash
# 验证 ECR 镜像架构
docker manifest inspect 856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest

# 验证本地镜像
docker inspect image-name | jq '.[0].Architecture'
```

## 🔧 中国区域特殊配置

### ECR 域名配置
```bash
# 中国区域 ECR 域名格式
ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com.cn/${ECR_REPO_NAME}"

# ECR 登录命令
aws --profile susermt ecr get-login-password --region cn-northwest-1 | \
  docker login --username AWS --password-stdin \
  856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn
```

### ARN 格式
```yaml
# 中国区域使用 arn:aws-cn 前缀
ManagedPolicyArns:
  - arn:aws-cn:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
```

## 📋 部署前检查清单

### 环境准备
- [ ] AWS CLI 已安装并配置 `susermt` profile
- [ ] Docker 已安装并运行
- [ ] jq 工具已安装（用于 JSON 处理）
- [ ] 所有脚本具有执行权限

### 配置验证
```bash
# 1. 验证 AWS 认证
aws --profile susermt sts get-caller-identity

# 2. 验证 Docker 运行
docker --version && docker ps

# 3. 验证 CloudFormation 模板
aws --profile susermt cloudformation validate-template \
  --template-body file://infrastructure/cloudformation-template.yaml

# 4. 检查现有资源状态
aws --profile susermt cloudformation describe-stacks \
  --stack-name stock-analysis-api-prod --region cn-northwest-1
```

## 🛠️ 详细部署步骤

### 第一步：ECR 仓库和镜像

#### 1.1 创建 ECR 仓库
```bash
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/ecr-only-template.yaml \
  --stack-name stock-analysis-api-ecr \
  --parameter-overrides \
    ProjectName=stock-analysis-api \
    Environment=prod \
  --region cn-northwest-1
```

#### 1.2 构建并推送 ARM64 镜像
```bash
# 使用构建脚本（推荐）
./scripts/build.sh

# 或手动构建
docker build --platform linux/arm64 -t stock-analysis-api-prod:latest .
docker tag stock-analysis-api-prod:latest \
  856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest

# 登录 ECR
aws --profile susermt ecr get-login-password --region cn-northwest-1 | \
  docker login --username AWS --password-stdin \
  856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn

# 推送镜像
docker push 856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest
```

#### 1.3 验证镜像存在
```bash
aws --profile susermt ecr describe-images \
  --repository-name stock-analysis-api-prod \
  --region cn-northwest-1 \
  --image-ids imageTag=latest \
  --query 'imageDetails[0].{Size:imageSizeInBytes,PushedAt:imagePushedAt,Architecture:imageManifest}'
```

### 第二步：完整基础设施部署

#### 2.1 部署 CloudFormation 模板
```bash
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-api-prod \
  --parameter-overrides file://infrastructure/parameters.json \
  --capabilities CAPABILITY_NAMED_IAM \
  --region cn-northwest-1
```

#### 2.2 等待部署完成
```bash
# 监控部署状态
aws --profile susermt cloudformation describe-stacks \
  --stack-name stock-analysis-api-prod \
  --region cn-northwest-1 \
  --query 'Stacks[0].StackStatus'

# 查看部署事件
aws --profile susermt cloudformation describe-stack-events \
  --stack-name stock-analysis-api-prod \
  --region cn-northwest-1 \
  --query 'StackEvents[0:5].{Time:Timestamp,Status:ResourceStatus,Type:ResourceType}'
```

#### 2.3 验证 ECS 服务状态
```bash
aws --profile susermt ecs describe-services \
  --cluster stock-analysis-api-prod-cluster \
  --services stock-analysis-api-prod-service \
  --region cn-northwest-1 \
  --query 'services[0].{Status:status,DesiredCount:desiredCount,RunningCount:runningCount}'
```

## ✅ 部署验证

### 自动验证
```bash
# 使用验证脚本
./scripts/verify-aws-deployment.sh
```

### 手动验证

#### 1. 获取 ALB DNS 名称
```bash
ALB_DNS=$(aws --profile susermt cloudformation describe-stacks \
  --stack-name stock-analysis-api-prod \
  --region cn-northwest-1 \
  --query 'Stacks[0].Outputs[?OutputKey==`ALBDNSName`].OutputValue' \
  --output text)

echo "ALB DNS: $ALB_DNS"
```

#### 2. 测试 API 端点
```bash
# 健康检查
curl -s "http://$ALB_DNS/health" | jq .

# 股票分析测试
curl -s "http://$ALB_DNS/test-stock/000001?token=xue123" | jq .
```

#### 3. 浏览器测试
```
# 健康检查
http://your-alb-dns/health

# 股票分析
http://your-alb-dns/test-stock/600519?token=xue123
```

## 🚨 常见问题排查

### 1. ECS Deployment Circuit Breaker
**症状**: ECS 服务创建失败，栈回滚
```
Error occurred during operation 'ECS Deployment Circuit Breaker was triggered'
```
**原因**: 镜像不存在或架构不匹配
**解决**: 
1. 确保先执行第一步创建镜像
2. 验证镜像为 ARM64 架构

### 2. CloudFormation 导出名称冲突
**症状**: 栈部署失败
```
Export with name stock-analysis-api-prod-ecr-uri is already exported by stack stock-analysis-api-ecr
```
**原因**: ECR 栈和主栈有重复导出
**解决**: 删除主栈中的重复导出配置

### 3. ECR 登录失败
**症状**: `docker login` 失败
```
Error response from daemon: Get "https://856773105611.dkr.ecr.cn-northwest-1.amazonaws.com/v2/": EOF
```
**原因**: 中国区域域名错误
**解决**: 使用 `.amazonaws.com.cn` 域名

### 4. 镜像架构不匹配
**症状**: 容器启动失败
**原因**: 使用了 x86_64 镜像
**解决**: 
1. 确保 Dockerfile 指定 ARM64 平台
2. 构建时使用 `--platform linux/arm64`
3. 验证镜像架构

### 5. 权限问题
**症状**: AWS CLI 操作失败
**原因**: IAM 权限不足或 Profile 配置错误
**解决**:
```bash
# 验证当前用户
aws --profile susermt sts get-caller-identity

# 检查权限
aws --profile susermt iam get-user
```

## 🔍 调试命令

### CloudFormation 调试
```bash
# 查看栈事件
aws --profile susermt cloudformation describe-stack-events \
  --stack-name stock-analysis-api-prod --region cn-northwest-1

# 查看栈资源
aws --profile susermt cloudformation describe-stack-resources \
  --stack-name stock-analysis-api-prod --region cn-northwest-1
```

### ECS 调试
```bash
# 查看服务详情
aws --profile susermt ecs describe-services \
  --cluster stock-analysis-api-prod-cluster \
  --services stock-analysis-api-prod-service --region cn-northwest-1

# 查看任务详情
aws --profile susermt ecs list-tasks \
  --cluster stock-analysis-api-prod-cluster --region cn-northwest-1

# 查看容器日志
aws --profile susermt logs tail /ecs/stock-analysis-api-prod --follow
```

### 镜像调试
```bash
# 验证镜像存在
aws --profile susermt ecr describe-images \
  --repository-name stock-analysis-api-prod --region cn-northwest-1

# 验证镜像架构
docker manifest inspect ecr-image-uri
```

## 🔄 更新和回滚

### 应用更新
```bash
# 构建新镜像
./scripts/build.sh

# 更新 ECS 服务
./scripts/deploy.sh

# 验证更新
./scripts/verify-aws-deployment.sh
```

### 回滚操作
```bash
# 回滚到前一个版本
./scripts/deploy.sh --rollback

# 手动回滚
aws --profile susermt ecs update-service \
  --cluster stock-analysis-api-prod-cluster \
  --service stock-analysis-api-prod-service \
  --task-definition stock-analysis-api-prod:previous-revision \
  --region cn-northwest-1
```

## 📊 监控和维护

### 性能监控
```bash
# 查看 ECS 服务指标
aws --profile susermt cloudwatch get-metric-statistics \
  --namespace AWS/ECS \
  --metric-name CPUUtilization \
  --dimensions Name=ServiceName,Value=stock-analysis-api-prod-service \
  --start-time 2025-11-03T00:00:00Z \
  --end-time 2025-11-03T23:59:59Z \
  --period 3600 \
  --statistics Average \
  --region cn-northwest-1
```

### 日志管理
```bash
# 查看应用日志
aws --profile susermt logs tail /ecs/stock-analysis-api-prod --follow

# 查看 ALB 访问日志
aws --profile susermt logs tail /aws/applicationloadbalancer/app/stock-analysis-api-prod-alb --follow
```

### 扩缩容管理
```bash
# 手动调整服务实例数
aws --profile susermt ecs update-service \
  --cluster stock-analysis-api-prod-cluster \
  --service stock-analysis-api-prod-service \
  --desired-count 2 \
  --region cn-northwest-1
```

## 💰 成本优化

### Graviton2 优势
- **ARM64 架构**: 相比 x86_64 节省约 20% 计算成本
- **固定成本**: 容器常驻运行，成本可预测
- **无冷启动**: 消除 Lambda 冷启动延迟

### 成本估算（月度）
| 服务 | 配置 | 成本 (USD) |
|------|------|-----------|
| ECS Fargate | 0.25 vCPU, 0.5GB | ~$10 |
| ALB | 标准负载均衡器 | ~$20 |
| ECR | 镜像存储 | ~$1 |
| CloudWatch | 日志和指标 | ~$2 |
| **总计** | | **~$33** |

## 🎯 最佳实践总结

### 部署策略
1. **强制分步部署** - 避免 Circuit Breaker 错误
2. **ARM64 架构** - 匹配 Graviton2 处理器
3. **中国区域配置** - 使用正确的域名和 ARN 格式
4. **自动化脚本** - 使用 `deploy-full.sh` 确保一致性

### 安全考虑
1. **最小权限** - IAM 角色仅包含必要权限
2. **网络隔离** - 使用 VPC 和安全组
3. **镜像安全** - 定期更新基础镜像
4. **密钥管理** - 使用环境变量管理敏感信息

### 运维建议
1. **监控告警** - 配置 CloudWatch 告警
2. **日志管理** - 结构化日志记录
3. **备份策略** - 定期备份配置和数据
4. **文档维护** - 保持部署文档更新

---

**部署成功标志**: 
- ✅ CloudFormation 栈状态: `CREATE_COMPLETE`
- ✅ ECS 服务状态: `ACTIVE` (1/1 任务运行)
- ✅ 健康检查: `http://alb-dns/health` 返回 200
- ✅ API 测试: `http://alb-dns/test-stock/000001?token=xue123` 正常响应

**技术支持**: wangrenjun@gmail.com
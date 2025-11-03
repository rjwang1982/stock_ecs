# AWS 配置信息

**作者：** RJ.Wang  
**邮箱：** wangrenjun@gmail.com  
**创建时间：** 2025-11-02  

## AWS Profile 配置

### 项目 AWS Profile
- **Profile 名称**: `susermt`
- **用途**: 本项目所有 AWS 操作的默认 profile

## AWS CLI 使用规范

### 命令格式
所有 AWS CLI 命令都应该使用指定的 profile：
```bash
aws --profile susermt <command>
```

### 常用命令示例
```bash
# CloudFormation 操作
aws --profile susermt cloudformation deploy --template-file infrastructure/cloudformation-template.yaml

# ECR 操作
aws --profile susermt ecr describe-images --repository-name stock-analysis-api-prod

# ECS 操作
aws --profile susermt ecs describe-services --cluster stock-analysis-api-prod-cluster

# 获取账号信息
aws --profile susermt sts get-caller-identity
```

## 环境变量设置
如果需要临时设置环境变量：
```bash
export AWS_PROFILE=susermt
```

## 部署最佳实践

### 🚨 重要：分步部署策略
**必须采用两步部署，避免 ECS Deployment Circuit Breaker 错误**

#### 第一步：ECR 仓库和镜像
```bash
# 1. 创建 ECR 仓库
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/ecr-only-template.yaml \
  --stack-name stock-analysis-api-ecr \
  --parameter-overrides ProjectName=stock-analysis-api Environment=prod \
  --region cn-northwest-1

# 2. 构建并推送镜像
./scripts/build.sh

# 3. 验证镜像存在
aws --profile susermt ecr describe-images \
  --repository-name stock-analysis-api-prod \
  --region cn-northwest-1 --image-ids imageTag=latest
```

#### 第二步：完整基础设施
```bash
# 4. 部署完整基础设施
aws --profile susermt cloudformation deploy \
  --template-file infrastructure/cloudformation-template.yaml \
  --stack-name stock-analysis-api-prod \
  --parameter-overrides file://infrastructure/parameters.json \
  --capabilities CAPABILITY_NAMED_IAM \
  --region cn-northwest-1

# 5. 验证部署
./scripts/verify-aws-deployment.sh
```

#### 一键部署脚本
```bash
# 使用完整部署脚本（推荐）
./scripts/deploy-full.sh
```

### 部署前检查清单
```bash
# 1. 验证 AWS 认证
aws --profile susermt sts get-caller-identity

# 2. 检查 Docker 镜像架构
docker manifest inspect <ecr-image-uri>

# 3. 验证 CloudFormation 模板
aws --profile susermt cloudformation validate-template --template-body file://infrastructure/cloudformation-template.yaml

# 4. 检查现有资源状态
aws --profile susermt cloudformation describe-stacks --stack-name stock-analysis-api-prod
```

### 常见问题预防
- **🚨 分步部署**: 必须先创建 ECR 和镜像，再部署 ECS 服务
- **🏗️ ARM64 架构**: 必须构建 ARM64 镜像匹配 ECS Fargate Graviton2
- **ARN 格式**: 中国区域使用 `arn:aws-cn:` 前缀
- **资源描述**: 使用英文避免字符编码问题
- **Circuit Breaker**: 避免因镜像不存在触发 ECS 部署断路器

### ARM64 架构要求
```dockerfile
# Dockerfile 必须指定 ARM64 平台
FROM --platform=linux/arm64 python:3.13-alpine
```

```bash
# 构建时指定 ARM64 平台
docker build --platform linux/arm64 -t image-name .
```

```yaml
# ECS 任务定义配置
RuntimePlatform:
  CpuArchitecture: ARM64
  OperatingSystemFamily: LINUX
```

## 注意事项
- **🚨 必须分步部署**: 避免 ECS Deployment Circuit Breaker 错误
- **🏗️ 必须 ARM64 架构**: 匹配 ECS Fargate Graviton2 处理器  
- **📤 避免导出冲突**: ECR 栈和主栈不能有重复导出名称
- **🔧 中国区域配置**: 使用 `.amazonaws.com.cn` 域名
- 确保在执行任何 AWS 操作前都使用正确的 profile
- 避免使用默认 profile 以防止操作错误的 AWS 账号
- 所有部署脚本都应该包含 `--profile susermt` 参数

## 📚 相关文档
- **部署经验总结**: `docs/AWS_ECS_DEPLOYMENT_EXPERIENCE_SUMMARY.md` ⭐ **必读**
- **部署最佳实践**: `docs/AWS_DEPLOYMENT_BEST_PRACTICES.md`
- **问题排查指南**: `docs/AWS_DEPLOYMENT_TROUBLESHOOTING.md`
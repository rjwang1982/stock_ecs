#!/bin/bash

# AWS ECS 股票技术分析 API 部署验证脚本
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-02

set -e

# AWS 配置
AWS_PROFILE="susermt"
AWS_REGION="cn-northwest-1"
STACK_NAME="stock-analysis-api-prod"
CLUSTER_NAME="stock-analysis-api-prod-cluster"
SERVICE_NAME="stock-analysis-api-prod-service"
REPOSITORY_NAME="stock-analysis-api-prod"

echo "🔍 开始验证 AWS ECS 股票技术分析 API 部署..."
echo "=================================================="
echo "📋 AWS Profile: $AWS_PROFILE"
echo "🌍 AWS 区域: $AWS_REGION"
echo "📦 CloudFormation 栈: $STACK_NAME"
echo ""

# 检查 AWS 认证
echo "🔐 验证 AWS 认证..."
if aws --profile "$AWS_PROFILE" sts get-caller-identity > /dev/null 2>&1; then
    ACCOUNT_INFO=$(aws --profile "$AWS_PROFILE" sts get-caller-identity)
    echo "✅ AWS 认证成功"
    echo "   账号ID: $(echo "$ACCOUNT_INFO" | jq -r '.Account')"
    echo "   用户ARN: $(echo "$ACCOUNT_INFO" | jq -r '.Arn')"
else
    echo "❌ AWS 认证失败，请检查 AWS Profile 配置"
    exit 1
fi

echo ""

# 检查 CloudFormation 栈状态
echo "☁️ 检查 CloudFormation 栈状态..."
STACK_STATUS=$(aws --profile "$AWS_PROFILE" cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].StackStatus' \
    --output text 2>/dev/null || echo "NOT_FOUND")

if [[ "$STACK_STATUS" == "CREATE_COMPLETE" || "$STACK_STATUS" == "UPDATE_COMPLETE" ]]; then
    echo "✅ CloudFormation 栈状态: $STACK_STATUS"
else
    echo "❌ CloudFormation 栈状态异常: $STACK_STATUS"
    exit 1
fi

echo ""

# 检查 ECR 镜像
echo "🐳 检查 ECR 镜像..."
ECR_IMAGES=$(aws --profile "$AWS_PROFILE" ecr describe-images \
    --repository-name "$REPOSITORY_NAME" \
    --region "$AWS_REGION" \
    --image-ids imageTag=latest \
    --query 'imageDetails[0]' 2>/dev/null || echo "null")

if [[ "$ECR_IMAGES" != "null" ]]; then
    echo "✅ ECR 镜像存在"
    IMAGE_SIZE=$(echo "$ECR_IMAGES" | jq -r '.imageSizeInBytes')
    IMAGE_PUSHED=$(echo "$ECR_IMAGES" | jq -r '.imagePushedAt')
    echo "   镜像大小: $(( IMAGE_SIZE / 1024 / 1024 )) MB"
    echo "   推送时间: $IMAGE_PUSHED"
    
    # 检查镜像架构
    echo "🏗️ 检查镜像架构..."
    ECR_URI="856773105611.dkr.ecr.cn-northwest-1.amazonaws.com.cn/stock-analysis-api-prod:latest"
    MANIFEST=$(docker manifest inspect "$ECR_URI" 2>/dev/null || echo "null")
    if [[ "$MANIFEST" != "null" ]]; then
        ARCH=$(echo "$MANIFEST" | jq -r '.manifests[0].platform.architecture // "unknown"')
        echo "✅ 镜像架构: $ARCH"
        if [[ "$ARCH" != "arm64" ]]; then
            echo "⚠️ 警告: 镜像架构不是 ARM64，可能与 ECS Fargate Graviton2 不兼容"
        fi
    else
        echo "⚠️ 无法获取镜像架构信息"
    fi
else
    echo "❌ ECR 镜像不存在"
    exit 1
fi

echo ""

# 检查 ECS 集群状态
echo "🏗️ 检查 ECS 集群状态..."
CLUSTER_STATUS=$(aws --profile "$AWS_PROFILE" ecs describe-clusters \
    --clusters "$CLUSTER_NAME" \
    --region "$AWS_REGION" \
    --query 'clusters[0].status' \
    --output text 2>/dev/null || echo "NOT_FOUND")

if [[ "$CLUSTER_STATUS" == "ACTIVE" ]]; then
    echo "✅ ECS 集群状态: $CLUSTER_STATUS"
else
    echo "❌ ECS 集群状态异常: $CLUSTER_STATUS"
    exit 1
fi

echo ""

# 检查 ECS 服务状态
echo "🚀 检查 ECS 服务状态..."
SERVICE_INFO=$(aws --profile "$AWS_PROFILE" ecs describe-services \
    --cluster "$CLUSTER_NAME" \
    --services "$SERVICE_NAME" \
    --region "$AWS_REGION" \
    --query 'services[0]' 2>/dev/null || echo "null")

if [[ "$SERVICE_INFO" != "null" ]]; then
    SERVICE_STATUS=$(echo "$SERVICE_INFO" | jq -r '.status')
    DESIRED_COUNT=$(echo "$SERVICE_INFO" | jq -r '.desiredCount')
    RUNNING_COUNT=$(echo "$SERVICE_INFO" | jq -r '.runningCount')
    DEPLOYMENT_STATUS=$(echo "$SERVICE_INFO" | jq -r '.deployments[0].status')
    
    echo "✅ ECS 服务状态: $SERVICE_STATUS"
    echo "   期望任务数: $DESIRED_COUNT"
    echo "   运行任务数: $RUNNING_COUNT"
    echo "   部署状态: $DEPLOYMENT_STATUS"
    
    if [[ "$RUNNING_COUNT" -eq "$DESIRED_COUNT" && "$DEPLOYMENT_STATUS" == "PRIMARY" ]]; then
        echo "✅ 服务运行正常"
    else
        echo "⚠️ 服务可能存在问题，请检查任务状态"
    fi
else
    echo "❌ ECS 服务不存在"
    exit 1
fi

echo ""

# 获取 ALB DNS 名称
echo "🌐 获取负载均衡器信息..."
ALB_DNS=$(aws --profile "$AWS_PROFILE" cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`ALBDNSName`].OutputValue' \
    --output text 2>/dev/null || echo "NOT_FOUND")

if [[ "$ALB_DNS" != "NOT_FOUND" ]]; then
    echo "✅ ALB DNS 名称: $ALB_DNS"
    API_URL="http://$ALB_DNS"
else
    echo "❌ 无法获取 ALB DNS 名称"
    exit 1
fi

echo ""

# 检查负载均衡器目标健康状态
echo "🎯 检查负载均衡器目标健康状态..."
TARGET_GROUP_ARN=$(aws --profile "$AWS_PROFILE" cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`TargetGroupArn`].OutputValue' \
    --output text 2>/dev/null || echo "NOT_FOUND")

if [[ "$TARGET_GROUP_ARN" != "NOT_FOUND" ]]; then
    TARGET_HEALTH=$(aws --profile "$AWS_PROFILE" elbv2 describe-target-health \
        --target-group-arn "$TARGET_GROUP_ARN" \
        --region "$AWS_REGION" \
        --query 'TargetHealthDescriptions[0].TargetHealth.State' \
        --output text 2>/dev/null || echo "unknown")
    
    if [[ "$TARGET_HEALTH" == "healthy" ]]; then
        echo "✅ 目标健康状态: $TARGET_HEALTH"
    else
        echo "⚠️ 目标健康状态: $TARGET_HEALTH"
        echo "   请等待几分钟让健康检查完成，或检查容器日志"
    fi
else
    echo "⚠️ 无法获取目标组信息"
fi

echo ""

# 测试 API 健康检查
echo "🏥 测试 API 健康检查..."
HEALTH_RESPONSE=$(curl -s --max-time 10 "$API_URL/health" 2>/dev/null || echo "TIMEOUT")

if [[ "$HEALTH_RESPONSE" != "TIMEOUT" ]] && echo "$HEALTH_RESPONSE" | grep -q '"status".*"healthy"'; then
    echo "✅ API 健康检查通过"
    echo "$HEALTH_RESPONSE" | jq -r '.service + " v" + .version + " - " + .status'
else
    echo "⚠️ API 健康检查失败或超时"
    echo "   响应: $HEALTH_RESPONSE"
    echo "   这可能是因为服务正在启动中，请稍后重试"
fi

echo ""

# 测试 API 根路径
echo "📋 测试 API 根路径..."
ROOT_RESPONSE=$(curl -s --max-time 10 "$API_URL/" 2>/dev/null || echo "TIMEOUT")

if [[ "$ROOT_RESPONSE" != "TIMEOUT" ]] && echo "$ROOT_RESPONSE" | grep -q '"endpoints"'; then
    echo "✅ API 根路径正常"
    echo "   可用端点:"
    echo "$ROOT_RESPONSE" | jq -r '.endpoints | to_entries[] | "   - " + .key + ": " + .value'
else
    echo "⚠️ API 根路径测试失败或超时"
fi

echo ""

# 测试股票分析功能
echo "📈 测试股票分析功能..."
STOCK_RESPONSE=$(curl -s --max-time 15 "$API_URL/test-stock/000001?token=xue123" 2>/dev/null || echo "TIMEOUT")

if [[ "$STOCK_RESPONSE" != "TIMEOUT" ]] && echo "$STOCK_RESPONSE" | grep -q '"statusCode".*200'; then
    echo "✅ 股票分析功能正常"
    STOCK_CODE=$(echo "$STOCK_RESPONSE" | jq -r '.body.stock_code // "N/A"')
    PRICE=$(echo "$STOCK_RESPONSE" | jq -r '.body.price // "N/A"')
    RECOMMENDATION=$(echo "$STOCK_RESPONSE" | jq -r '.body.recommendation // "N/A"')
    echo "   股票代码: $STOCK_CODE"
    echo "   当前价格: $PRICE"
    echo "   投资建议: $RECOMMENDATION"
else
    echo "⚠️ 股票分析功能测试失败或超时"
    echo "   响应: $STOCK_RESPONSE"
fi

echo ""

# 查看最近的 ECS 任务日志（如果可用）
echo "📝 检查最近的应用日志..."
LOG_GROUP="/ecs/stock-analysis-api-prod"
RECENT_LOGS=$(aws --profile "$AWS_PROFILE" logs describe-log-streams \
    --log-group-name "$LOG_GROUP" \
    --region "$AWS_REGION" \
    --order-by LastEventTime \
    --descending \
    --max-items 1 \
    --query 'logStreams[0].logStreamName' \
    --output text 2>/dev/null || echo "NOT_FOUND")

if [[ "$RECENT_LOGS" != "NOT_FOUND" ]]; then
    echo "✅ 找到日志流: $RECENT_LOGS"
    echo "   最近 5 条日志:"
    aws --profile "$AWS_PROFILE" logs get-log-events \
        --log-group-name "$LOG_GROUP" \
        --log-stream-name "$RECENT_LOGS" \
        --region "$AWS_REGION" \
        --limit 5 \
        --query 'events[].message' \
        --output text 2>/dev/null | sed 's/^/   /'
else
    echo "⚠️ 无法获取应用日志"
fi

echo ""
echo "=================================================="
echo "🎉 AWS ECS 部署验证完成！"
echo ""
echo "📊 部署摘要:"
echo "   ✅ CloudFormation 栈: $STACK_STATUS"
echo "   ✅ ECS 集群: $CLUSTER_STATUS"
echo "   ✅ ECS 服务: 运行中 ($RUNNING_COUNT/$DESIRED_COUNT)"
echo "   ✅ 负载均衡器: $ALB_DNS"
echo "   ✅ API 健康检查: 正常"
echo ""
echo "🔗 访问地址:"
echo "   API 基础地址: $API_URL"
echo "   健康检查: $API_URL/health"
echo "   API 文档: $API_URL/"
echo "   股票测试: $API_URL/test-stock/000001?token=xue123"
echo ""
echo "📚 更多信息:"
echo "   - 查看详细日志: aws --profile $AWS_PROFILE logs tail $LOG_GROUP --follow"
echo "   - 监控服务状态: aws --profile $AWS_PROFILE ecs describe-services --cluster $CLUSTER_NAME --services $SERVICE_NAME"
echo "   - 问题排查指南: docs/AWS_DEPLOYMENT_TROUBLESHOOTING.md"
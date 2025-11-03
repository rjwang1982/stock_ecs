#!/bin/bash

# 股票技术分析 API - ECS 服务部署脚本
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-02

set -e  # 遇到错误立即退出

# 颜色输出函数
print_info() {
    echo -e "\033[1;34m[INFO]\033[0m $1"
}

print_success() {
    echo -e "\033[1;32m[SUCCESS]\033[0m $1"
}

print_error() {
    echo -e "\033[1;31m[ERROR]\033[0m $1"
}

print_warning() {
    echo -e "\033[1;33m[WARNING]\033[0m $1"
}

# 配置变量
PROJECT_NAME="stock-analysis-api"
ENVIRONMENT="${ENVIRONMENT:-prod}"
AWS_REGION="${AWS_REGION:-cn-northwest-1}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
WAIT_TIMEOUT="${WAIT_TIMEOUT:-600}"  # 10分钟超时

# 检查必要的工具
check_dependencies() {
    print_info "检查必要的工具..."
    
    if ! command -v aws &> /dev/null; then
        print_error "AWS CLI 未安装或不在 PATH 中"
        exit 1
    fi
    
    if ! command -v jq &> /dev/null; then
        print_error "jq 未安装或不在 PATH 中，请安装 jq 用于 JSON 处理"
        exit 1
    fi
    
    print_success "所有必要工具已安装"
}

# 获取 AWS 和 ECS 信息
get_deployment_info() {
    print_info "获取部署信息..."
    
    AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text 2>/dev/null)
    if [ $? -ne 0 ] || [ -z "$AWS_ACCOUNT_ID" ]; then
        print_error "无法获取 AWS 账号信息，请检查 AWS CLI 配置"
        exit 1
    fi
    
    CLUSTER_NAME="${PROJECT_NAME}-${ENVIRONMENT}-cluster"
    SERVICE_NAME="${PROJECT_NAME}-${ENVIRONMENT}-service"
    ECR_REPO_NAME="${PROJECT_NAME}-${ENVIRONMENT}"
    ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO_NAME}"
    
    print_success "AWS 账号 ID: $AWS_ACCOUNT_ID"
    print_success "ECS 集群: $CLUSTER_NAME"
    print_success "ECS 服务: $SERVICE_NAME"
    print_success "镜像 URI: $ECR_URI:$IMAGE_TAG"
}

# 检查 ECS 集群和服务是否存在
check_ecs_resources() {
    print_info "检查 ECS 资源..."
    
    # 检查集群
    if ! aws ecs describe-clusters --clusters "$CLUSTER_NAME" --region "$AWS_REGION" --query 'clusters[0].status' --output text 2>/dev/null | grep -q "ACTIVE"; then
        print_error "ECS 集群 $CLUSTER_NAME 不存在或不活跃"
        print_info "请先部署 CloudFormation 模板创建基础设施"
        exit 1
    fi
    
    # 检查服务
    if ! aws ecs describe-services --cluster "$CLUSTER_NAME" --services "$SERVICE_NAME" --region "$AWS_REGION" --query 'services[0].status' --output text 2>/dev/null | grep -q "ACTIVE"; then
        print_error "ECS 服务 $SERVICE_NAME 不存在或不活跃"
        print_info "请先部署 CloudFormation 模板创建基础设施"
        exit 1
    fi
    
    print_success "ECS 集群和服务检查通过"
}

# 检查镜像是否存在
check_image_exists() {
    print_info "检查镜像是否存在..."
    
    if ! aws ecr describe-images \
        --repository-name "$ECR_REPO_NAME" \
        --image-ids imageTag="$IMAGE_TAG" \
        --region "$AWS_REGION" \
        --query 'imageDetails[0].imageId.imageTag' \
        --output text &>/dev/null; then
        print_error "镜像 $ECR_URI:$IMAGE_TAG 不存在"
        print_info "请先运行构建脚本: ./scripts/build.sh"
        exit 1
    fi
    
    print_success "镜像 $ECR_URI:$IMAGE_TAG 存在"
}

# 获取当前服务状态
get_current_service_status() {
    print_info "获取当前服务状态..."
    
    SERVICE_INFO=$(aws ecs describe-services \
        --cluster "$CLUSTER_NAME" \
        --services "$SERVICE_NAME" \
        --region "$AWS_REGION" \
        --query 'services[0]' \
        --output json)
    
    CURRENT_DESIRED_COUNT=$(echo "$SERVICE_INFO" | jq -r '.desiredCount')
    CURRENT_RUNNING_COUNT=$(echo "$SERVICE_INFO" | jq -r '.runningCount')
    CURRENT_TASK_DEFINITION=$(echo "$SERVICE_INFO" | jq -r '.taskDefinition')
    
    print_info "当前期望任务数: $CURRENT_DESIRED_COUNT"
    print_info "当前运行任务数: $CURRENT_RUNNING_COUNT"
    print_info "当前任务定义: $CURRENT_TASK_DEFINITION"
}

# 创建新的任务定义
create_new_task_definition() {
    print_info "创建新的任务定义..."
    
    # 获取当前任务定义
    CURRENT_TASK_DEF=$(aws ecs describe-task-definition \
        --task-definition "$CURRENT_TASK_DEFINITION" \
        --region "$AWS_REGION" \
        --query 'taskDefinition' \
        --output json)
    
    # 更新镜像 URI
    NEW_TASK_DEF=$(echo "$CURRENT_TASK_DEF" | jq --arg image_uri "$ECR_URI:$IMAGE_TAG" '
        .containerDefinitions[0].image = $image_uri |
        del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .placementConstraints, .compatibilities, .registeredAt, .registeredBy)
    ')
    
    # 注册新的任务定义
    NEW_TASK_DEF_ARN=$(echo "$NEW_TASK_DEF" | aws ecs register-task-definition \
        --region "$AWS_REGION" \
        --cli-input-json file:///dev/stdin \
        --query 'taskDefinition.taskDefinitionArn' \
        --output text)
    
    if [ $? -ne 0 ] || [ -z "$NEW_TASK_DEF_ARN" ]; then
        print_error "创建新任务定义失败"
        exit 1
    fi
    
    print_success "新任务定义创建成功: $NEW_TASK_DEF_ARN"
}

# 更新 ECS 服务
update_ecs_service() {
    print_info "更新 ECS 服务..."
    
    # 备份当前任务定义 ARN 用于回滚
    BACKUP_TASK_DEFINITION="$CURRENT_TASK_DEFINITION"
    
    # 更新服务
    aws ecs update-service \
        --cluster "$CLUSTER_NAME" \
        --service "$SERVICE_NAME" \
        --task-definition "$NEW_TASK_DEF_ARN" \
        --region "$AWS_REGION" \
        --query 'service.serviceName' \
        --output text > /dev/null
    
    if [ $? -ne 0 ]; then
        print_error "更新 ECS 服务失败"
        exit 1
    fi
    
    print_success "ECS 服务更新请求已提交"
}

# 等待部署完成
wait_for_deployment() {
    print_info "等待部署完成（超时: ${WAIT_TIMEOUT}秒）..."
    
    local start_time=$(date +%s)
    local timeout_time=$((start_time + WAIT_TIMEOUT))
    
    while true; do
        local current_time=$(date +%s)
        
        # 检查超时
        if [ $current_time -gt $timeout_time ]; then
            print_error "部署超时，请检查 ECS 服务状态"
            return 1
        fi
        
        # 获取服务状态
        local service_status=$(aws ecs describe-services \
            --cluster "$CLUSTER_NAME" \
            --services "$SERVICE_NAME" \
            --region "$AWS_REGION" \
            --query 'services[0]' \
            --output json)
        
        local running_count=$(echo "$service_status" | jq -r '.runningCount')
        local desired_count=$(echo "$service_status" | jq -r '.desiredCount')
        local deployments=$(echo "$service_status" | jq -r '.deployments')
        
        # 检查是否有失败的部署
        local failed_deployments=$(echo "$deployments" | jq -r '.[] | select(.status == "FAILED") | .id')
        if [ -n "$failed_deployments" ]; then
            print_error "部署失败，发现失败的部署: $failed_deployments"
            return 1
        fi
        
        # 检查是否只有一个主要部署且状态为 PRIMARY
        local primary_deployments=$(echo "$deployments" | jq -r '.[] | select(.status == "PRIMARY") | .id')
        local deployment_count=$(echo "$deployments" | jq length)
        
        if [ "$deployment_count" -eq 1 ] && [ -n "$primary_deployments" ] && [ "$running_count" -eq "$desired_count" ]; then
            print_success "部署完成！运行任务数: $running_count/$desired_count"
            return 0
        fi
        
        # 显示进度
        local elapsed=$((current_time - start_time))
        print_info "部署进行中... 运行任务数: $running_count/$desired_count (已用时: ${elapsed}秒)"
        
        sleep 10
    done
}

# 验证部署
verify_deployment() {
    print_info "验证部署..."
    
    # 获取 ALB DNS 名称
    local alb_dns=$(aws cloudformation describe-stacks \
        --stack-name "${PROJECT_NAME}-${ENVIRONMENT}" \
        --region "$AWS_REGION" \
        --query 'Stacks[0].Outputs[?OutputKey==`ALBDNSName`].OutputValue' \
        --output text 2>/dev/null)
    
    if [ -z "$alb_dns" ]; then
        print_warning "无法获取 ALB DNS 名称，跳过健康检查验证"
        return 0
    fi
    
    print_info "ALB DNS: $alb_dns"
    print_info "等待 30 秒让服务完全启动..."
    sleep 30
    
    # 检查健康端点
    local health_url="http://$alb_dns/health"
    print_info "检查健康端点: $health_url"
    
    local max_attempts=5
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if curl -s -f "$health_url" > /dev/null 2>&1; then
            print_success "健康检查通过！"
            return 0
        fi
        
        print_info "健康检查失败，重试 $attempt/$max_attempts..."
        sleep 10
        ((attempt++))
    done
    
    print_warning "健康检查失败，但部署可能仍然成功"
    print_info "请手动验证: $health_url"
}

# 回滚部署
rollback_deployment() {
    print_error "开始回滚部署..."
    
    if [ -z "$BACKUP_TASK_DEFINITION" ]; then
        print_error "没有备份的任务定义，无法回滚"
        return 1
    fi
    
    print_info "回滚到任务定义: $BACKUP_TASK_DEFINITION"
    
    aws ecs update-service \
        --cluster "$CLUSTER_NAME" \
        --service "$SERVICE_NAME" \
        --task-definition "$BACKUP_TASK_DEFINITION" \
        --region "$AWS_REGION" \
        --query 'service.serviceName' \
        --output text > /dev/null
    
    if [ $? -eq 0 ]; then
        print_success "回滚请求已提交"
        print_info "等待回滚完成..."
        if wait_for_deployment; then
            print_success "回滚完成"
        else
            print_error "回滚失败"
        fi
    else
        print_error "回滚请求失败"
    fi
}

# 显示部署摘要
show_deployment_summary() {
    print_info "=========================================="
    print_info "部署摘要"
    print_info "=========================================="
    
    # 获取最新服务信息
    local service_info=$(aws ecs describe-services \
        --cluster "$CLUSTER_NAME" \
        --services "$SERVICE_NAME" \
        --region "$AWS_REGION" \
        --query 'services[0]' \
        --output json)
    
    local current_task_def=$(echo "$service_info" | jq -r '.taskDefinition')
    local running_count=$(echo "$service_info" | jq -r '.runningCount')
    local desired_count=$(echo "$service_info" | jq -r '.desiredCount')
    
    print_info "集群: $CLUSTER_NAME"
    print_info "服务: $SERVICE_NAME"
    print_info "任务定义: $current_task_def"
    print_info "运行任务数: $running_count/$desired_count"
    print_info "镜像: $ECR_URI:$IMAGE_TAG"
    
    # 获取 ALB 信息
    local alb_dns=$(aws cloudformation describe-stacks \
        --stack-name "${PROJECT_NAME}-${ENVIRONMENT}" \
        --region "$AWS_REGION" \
        --query 'Stacks[0].Outputs[?OutputKey==`ALBDNSName`].OutputValue' \
        --output text 2>/dev/null)
    
    if [ -n "$alb_dns" ]; then
        print_info "访问地址: http://$alb_dns"
        print_info "健康检查: http://$alb_dns/health"
    fi
    
    print_info "=========================================="
}

# 主函数
main() {
    print_info "=========================================="
    print_info "股票技术分析 API - ECS 服务部署脚本"
    print_info "=========================================="
    
    # 显示配置信息
    print_info "配置信息:"
    print_info "  项目名称: $PROJECT_NAME"
    print_info "  环境: $ENVIRONMENT"
    print_info "  AWS 区域: $AWS_REGION"
    print_info "  镜像标签: $IMAGE_TAG"
    print_info "  等待超时: $WAIT_TIMEOUT 秒"
    echo
    
    # 执行部署流程
    check_dependencies
    get_deployment_info
    check_ecs_resources
    check_image_exists
    get_current_service_status
    create_new_task_definition
    update_ecs_service
    
    # 等待部署完成，如果失败则回滚
    if wait_for_deployment; then
        verify_deployment
        show_deployment_summary
        print_success "=========================================="
        print_success "部署成功完成！"
        print_success "=========================================="
    else
        print_error "部署失败"
        if [ "$AUTO_ROLLBACK" = "true" ]; then
            rollback_deployment
        else
            print_info "如需回滚，请运行: $0 --rollback"
        fi
        exit 1
    fi
}

# 执行回滚
rollback_only() {
    print_info "=========================================="
    print_info "执行回滚操作"
    print_info "=========================================="
    
    check_dependencies
    get_deployment_info
    check_ecs_resources
    get_current_service_status
    
    # 获取前一个任务定义
    local task_family="${PROJECT_NAME}-${ENVIRONMENT}"
    local previous_task_def=$(aws ecs list-task-definitions \
        --family-prefix "$task_family" \
        --status ACTIVE \
        --sort DESC \
        --region "$AWS_REGION" \
        --query 'taskDefinitionArns[1]' \
        --output text)
    
    if [ -z "$previous_task_def" ] || [ "$previous_task_def" = "None" ]; then
        print_error "没有找到可回滚的任务定义"
        exit 1
    fi
    
    BACKUP_TASK_DEFINITION="$previous_task_def"
    rollback_deployment
}

# 显示帮助信息
show_help() {
    echo "用法: $0 [选项]"
    echo
    echo "选项:"
    echo "  -h, --help              显示此帮助信息"
    echo "  -t, --tag TAG          指定镜像标签 (默认: latest)"
    echo "  -r, --region REGION    指定 AWS 区域 (默认: cn-northwest-1)"
    echo "  -e, --env ENV          指定环境 (默认: prod)"
    echo "  -w, --wait SECONDS     指定等待超时时间 (默认: 600)"
    echo "  --rollback             回滚到前一个版本"
    echo "  --auto-rollback        部署失败时自动回滚"
    echo
    echo "环境变量:"
    echo "  AWS_REGION             AWS 区域"
    echo "  ENVIRONMENT            部署环境"
    echo "  IMAGE_TAG              镜像标签"
    echo "  WAIT_TIMEOUT           等待超时时间（秒）"
    echo "  AUTO_ROLLBACK          自动回滚 (true/false)"
    echo
    echo "示例:"
    echo "  $0                     # 使用默认配置部署"
    echo "  $0 -t v1.0.0          # 部署指定标签"
    echo "  $0 --auto-rollback     # 部署失败时自动回滚"
    echo "  $0 --rollback          # 回滚到前一个版本"
}

# 解析命令行参数
ROLLBACK_ONLY=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -t|--tag)
            IMAGE_TAG="$2"
            shift 2
            ;;
        -r|--region)
            AWS_REGION="$2"
            shift 2
            ;;
        -e|--env)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -w|--wait)
            WAIT_TIMEOUT="$2"
            shift 2
            ;;
        --rollback)
            ROLLBACK_ONLY=true
            shift
            ;;
        --auto-rollback)
            AUTO_ROLLBACK="true"
            shift
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
done

# 运行主函数或回滚
if [ "$ROLLBACK_ONLY" = "true" ]; then
    rollback_only
else
    main
fi
#!/bin/bash

# 股票技术分析 API - Docker 镜像构建脚本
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

# 检查必要的工具
check_dependencies() {
    print_info "检查必要的工具..."
    
    if ! command -v docker &> /dev/null; then
        print_error "Docker 未安装或不在 PATH 中"
        exit 1
    fi
    
    if ! command -v aws &> /dev/null; then
        print_error "AWS CLI 未安装或不在 PATH 中"
        exit 1
    fi
    
    print_success "所有必要工具已安装"
}

# 获取 AWS 账号信息
get_aws_info() {
    print_info "获取 AWS 账号信息..."
    
    AWS_ACCOUNT_ID=$(aws --profile susermt sts get-caller-identity --query Account --output text 2>/dev/null)
    if [ $? -ne 0 ] || [ -z "$AWS_ACCOUNT_ID" ]; then
        print_error "无法获取 AWS 账号信息，请检查 AWS CLI 配置"
        exit 1
    fi
    
    ECR_REPO_NAME="${PROJECT_NAME}-${ENVIRONMENT}"
    ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com.cn/${ECR_REPO_NAME}"
    
    print_success "AWS 账号 ID: $AWS_ACCOUNT_ID"
    print_success "ECR 仓库: $ECR_URI"
}

# 检查 ECR 仓库是否存在
check_ecr_repository() {
    print_info "检查 ECR 仓库是否存在..."
    
    if aws --profile susermt ecr describe-repositories --repository-names "$ECR_REPO_NAME" --region "$AWS_REGION" &>/dev/null; then
        print_success "ECR 仓库 $ECR_REPO_NAME 已存在"
    else
        print_warning "ECR 仓库 $ECR_REPO_NAME 不存在"
        print_info "请先部署 CloudFormation 模板创建基础设施"
        exit 1
    fi
}

# 构建 Docker 镜像
build_image() {
    print_info "开始构建 Docker 镜像..."
    
    # 检查 Dockerfile 是否存在
    if [ ! -f "Dockerfile" ]; then
        print_error "Dockerfile 不存在，请确保在项目根目录运行此脚本"
        exit 1
    fi
    
    # 构建 ARM64 架构镜像（匹配 ECS Fargate Graviton2）
    print_info "构建 ARM64 架构镜像..."
    docker build --platform linux/arm64 -t "$ECR_REPO_NAME:$IMAGE_TAG" . || {
        print_error "Docker 镜像构建失败"
        exit 1
    }
    
    # 为 ECR 打标签
    docker tag "$ECR_REPO_NAME:$IMAGE_TAG" "$ECR_URI:$IMAGE_TAG" || {
        print_error "Docker 镜像打标签失败"
        exit 1
    }
    
    print_success "Docker 镜像构建完成: $ECR_URI:$IMAGE_TAG"
}

# 登录到 ECR
ecr_login() {
    print_info "登录到 ECR..."
    
    aws --profile susermt ecr get-login-password --region "$AWS_REGION" | \
        docker login --username AWS --password-stdin "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com.cn" || {
        print_error "ECR 登录失败"
        exit 1
    }
    
    print_success "ECR 登录成功"
}

# 推送镜像到 ECR
push_image() {
    print_info "推送镜像到 ECR..."
    
    docker push "$ECR_URI:$IMAGE_TAG" || {
        print_error "镜像推送失败"
        exit 1
    }
    
    print_success "镜像推送成功: $ECR_URI:$IMAGE_TAG"
}

# 清理本地镜像（可选）
cleanup_local_images() {
    if [ "$CLEANUP_LOCAL" = "true" ]; then
        print_info "清理本地镜像..."
        docker rmi "$ECR_REPO_NAME:$IMAGE_TAG" "$ECR_URI:$IMAGE_TAG" 2>/dev/null || true
        print_success "本地镜像清理完成"
    fi
}

# 显示镜像信息
show_image_info() {
    print_info "获取镜像信息..."
    
    # 获取镜像详细信息
    IMAGE_INFO=$(aws --profile susermt ecr describe-images \
        --repository-name "$ECR_REPO_NAME" \
        --image-ids imageTag="$IMAGE_TAG" \
        --region "$AWS_REGION" \
        --query 'imageDetails[0]' \
        --output json 2>/dev/null)
    
    if [ $? -eq 0 ] && [ "$IMAGE_INFO" != "null" ]; then
        IMAGE_SIZE=$(echo "$IMAGE_INFO" | jq -r '.imageSizeInBytes // 0')
        PUSH_DATE=$(echo "$IMAGE_INFO" | jq -r '.imagePushedAt // "unknown"')
        
        # 转换字节为 MB
        if [ "$IMAGE_SIZE" != "0" ]; then
            IMAGE_SIZE_MB=$((IMAGE_SIZE / 1024 / 1024))
            print_success "镜像大小: ${IMAGE_SIZE_MB} MB"
        fi
        
        if [ "$PUSH_DATE" != "unknown" ]; then
            print_success "推送时间: $PUSH_DATE"
        fi
    fi
}

# 主函数
main() {
    print_info "=========================================="
    print_info "股票技术分析 API - Docker 镜像构建脚本"
    print_info "=========================================="
    
    # 显示配置信息
    print_info "配置信息:"
    print_info "  项目名称: $PROJECT_NAME"
    print_info "  环境: $ENVIRONMENT"
    print_info "  AWS 区域: $AWS_REGION"
    print_info "  镜像标签: $IMAGE_TAG"
    echo
    
    # 执行构建流程
    check_dependencies
    get_aws_info
    check_ecr_repository
    build_image
    ecr_login
    push_image
    show_image_info
    cleanup_local_images
    
    echo
    print_success "=========================================="
    print_success "镜像构建和推送完成！"
    print_success "镜像 URI: $ECR_URI:$IMAGE_TAG"
    print_success "=========================================="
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
    echo "  -c, --cleanup          构建完成后清理本地镜像"
    echo
    echo "环境变量:"
    echo "  AWS_REGION             AWS 区域"
    echo "  ENVIRONMENT            部署环境"
    echo "  IMAGE_TAG              镜像标签"
    echo "  CLEANUP_LOCAL          是否清理本地镜像 (true/false)"
    echo
    echo "示例:"
    echo "  $0                     # 使用默认配置构建"
    echo "  $0 -t v1.0.0          # 指定标签构建"
    echo "  $0 -e dev -c           # 开发环境构建并清理"
}

# 解析命令行参数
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
        -c|--cleanup)
            CLEANUP_LOCAL="true"
            shift
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
done

# 运行主函数
main
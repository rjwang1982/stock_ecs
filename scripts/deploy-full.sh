#!/bin/bash

# 股票技术分析 API - 完整部署流程脚本
# 作者: RJ.Wang
# 邮箱: wangrenjun@gmail.com
# 创建时间: 2025-11-03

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

print_step() {
    echo -e "\033[1;35m[STEP]\033[0m $1"
}

# 配置变量
PROJECT_NAME="stock-analysis-api"
ENVIRONMENT="${ENVIRONMENT:-prod}"
AWS_REGION="${AWS_REGION:-cn-northwest-1}"
AWS_PROFILE="${AWS_PROFILE:-susermt}"

# 检查必要的工具和文件
check_prerequisites() {
    print_info "检查部署前置条件..."
    
    # 检查工具
    local tools=("aws" "docker" "jq")
    for tool in "${tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            print_error "$tool 未安装或不在 PATH 中"
            exit 1
        fi
    done
    
    # 检查文件
    local files=(
        "infrastructure/ecr-only-template.yaml"
        "infrastructure/cloudformation-template.yaml"
        "infrastructure/parameters.json"
        "scripts/build.sh"
        "scripts/verify-aws-deployment.sh"
        "Dockerfile"
    )
    
    for file in "${files[@]}"; do
        if [ ! -f "$file" ]; then
            print_error "必需文件不存在: $file"
            exit 1
        fi
    done
    
    # 检查 AWS 认证
    if ! aws --profile "$AWS_PROFILE" sts get-caller-identity &>/dev/null; then
        print_error "AWS 认证失败，请检查 AWS Profile: $AWS_PROFILE"
        exit 1
    fi
    
    print_success "前置条件检查通过"
}

# 第一步：创建 ECR 仓库
deploy_ecr_repository() {
    print_step "第一步：创建 ECR 仓库"
    
    local ecr_stack_name="${PROJECT_NAME}-ecr"
    
    print_info "部署 ECR CloudFormation 栈: $ecr_stack_name"
    
    aws --profile "$AWS_PROFILE" cloudformation deploy \
        --template-file infrastructure/ecr-only-template.yaml \
        --stack-name "$ecr_stack_name" \
        --parameter-overrides \
            ProjectName="$PROJECT_NAME" \
            Environment="$ENVIRONMENT" \
        --region "$AWS_REGION" || {
        print_error "ECR 仓库部署失败"
        exit 1
    }
    
    print_success "ECR 仓库创建完成"
    
    # 验证 ECR 仓库
    local repo_name="${PROJECT_NAME}-${ENVIRONMENT}"
    if aws --profile "$AWS_PROFILE" ecr describe-repositories \
        --repository-names "$repo_name" \
        --region "$AWS_REGION" &>/dev/null; then
        print_success "ECR 仓库验证通过: $repo_name"
    else
        print_error "ECR 仓库验证失败"
        exit 1
    fi
}

# 第二步：构建并推送镜像
build_and_push_image() {
    print_step "第二步：构建并推送 Docker 镜像"
    
    print_info "执行镜像构建脚本..."
    
    # 设置环境变量并执行构建脚本
    export AWS_REGION="$AWS_REGION"
    export ENVIRONMENT="$ENVIRONMENT"
    
    chmod +x scripts/build.sh
    ./scripts/build.sh || {
        print_error "镜像构建失败"
        exit 1
    }
    
    print_success "镜像构建和推送完成"
    
    # 验证镜像存在
    local repo_name="${PROJECT_NAME}-${ENVIRONMENT}"
    if aws --profile "$AWS_PROFILE" ecr describe-images \
        --repository-name "$repo_name" \
        --image-ids imageTag=latest \
        --region "$AWS_REGION" &>/dev/null; then
        print_success "镜像验证通过: $repo_name:latest"
    else
        print_error "镜像验证失败"
        exit 1
    fi
}

# 第三步：部署完整基础设施
deploy_infrastructure() {
    print_step "第三步：部署完整基础设施"
    
    local main_stack_name="${PROJECT_NAME}-${ENVIRONMENT}"
    
    print_info "部署主 CloudFormation 栈: $main_stack_name"
    
    # 先验证模板
    aws --profile "$AWS_PROFILE" cloudformation validate-template \
        --template-body file://infrastructure/cloudformation-template.yaml \
        --region "$AWS_REGION" || {
        print_error "CloudFormation 模板验证失败"
        exit 1
    }
    
    # 部署栈
    aws --profile "$AWS_PROFILE" cloudformation deploy \
        --template-file infrastructure/cloudformation-template.yaml \
        --stack-name "$main_stack_name" \
        --parameter-overrides file://infrastructure/parameters.json \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$AWS_REGION" || {
        print_error "基础设施部署失败"
        exit 1
    }
    
    print_success "基础设施部署完成"
}

# 第四步：验证部署
verify_deployment() {
    print_step "第四步：验证部署结果"
    
    print_info "执行部署验证脚本..."
    
    chmod +x scripts/verify-aws-deployment.sh
    ./scripts/verify-aws-deployment.sh || {
        print_warning "部署验证脚本执行失败，但基础设施可能已正常部署"
        print_info "请手动检查服务状态"
        return 1
    }
    
    print_success "部署验证通过"
}

# 显示部署摘要
show_deployment_summary() {
    print_info "=========================================="
    print_info "部署摘要"
    print_info "=========================================="
    
    # 获取账号信息
    local account_info
    account_info=$(aws --profile "$AWS_PROFILE" sts get-caller-identity 2>/dev/null)
    if [ $? -eq 0 ]; then
        local account_id
        account_id=$(echo "$account_info" | jq -r '.Account // "unknown"')
        print_info "AWS 账号: $account_id"
    fi
    
    print_info "项目名称: $PROJECT_NAME"
    print_info "环境: $ENVIRONMENT"
    print_info "AWS 区域: $AWS_REGION"
    print_info "AWS Profile: $AWS_PROFILE"
    
    # 获取 ALB DNS
    local main_stack_name="${PROJECT_NAME}-${ENVIRONMENT}"
    local alb_dns
    alb_dns=$(aws --profile "$AWS_PROFILE" cloudformation describe-stacks \
        --stack-name "$main_stack_name" \
        --region "$AWS_REGION" \
        --query 'Stacks[0].Outputs[?OutputKey==`ALBDNSName`].OutputValue' \
        --output text 2>/dev/null)
    
    if [ -n "$alb_dns" ] && [ "$alb_dns" != "None" ]; then
        print_info "访问地址: http://$alb_dns"
        print_info "健康检查: http://$alb_dns/health"
        print_info "API 文档: http://$alb_dns/"
    fi
    
    print_info "=========================================="
}

# 清理失败的部署
cleanup_failed_deployment() {
    print_error "部署失败，开始清理资源..."
    
    local main_stack_name="${PROJECT_NAME}-${ENVIRONMENT}"
    local ecr_stack_name="${PROJECT_NAME}-ecr"
    
    # 删除主栈（如果存在）
    if aws --profile "$AWS_PROFILE" cloudformation describe-stacks \
        --stack-name "$main_stack_name" \
        --region "$AWS_REGION" &>/dev/null; then
        print_info "删除主 CloudFormation 栈..."
        aws --profile "$AWS_PROFILE" cloudformation delete-stack \
            --stack-name "$main_stack_name" \
            --region "$AWS_REGION" || true
    fi
    
    # 保留 ECR 栈和镜像，因为它们可以重用
    print_info "保留 ECR 仓库和镜像用于下次部署"
    
    print_info "清理完成"
}

# 显示帮助信息
show_help() {
    echo "用法: $0 [选项]"
    echo
    echo "完整部署流程脚本 - 分步部署 AWS ECS 股票分析 API"
    echo
    echo "选项:"
    echo "  -h, --help              显示此帮助信息"
    echo "  -e, --env ENV          指定环境 (默认: prod)"
    echo "  -r, --region REGION    指定 AWS 区域 (默认: cn-northwest-1)"
    echo "  -p, --profile PROFILE  指定 AWS Profile (默认: susermt)"
    echo "  --skip-ecr             跳过 ECR 仓库创建步骤"
    echo "  --skip-build           跳过镜像构建步骤"
    echo "  --skip-verify          跳过部署验证步骤"
    echo "  --cleanup-on-failure   部署失败时自动清理资源"
    echo
    echo "环境变量:"
    echo "  ENVIRONMENT            部署环境"
    echo "  AWS_REGION             AWS 区域"
    echo "  AWS_PROFILE            AWS Profile"
    echo
    echo "部署步骤:"
    echo "  1. 创建 ECR 仓库"
    echo "  2. 构建并推送 Docker 镜像"
    echo "  3. 部署完整基础设施"
    echo "  4. 验证部署结果"
    echo
    echo "示例:"
    echo "  $0                     # 完整部署流程"
    echo "  $0 -e dev              # 部署到开发环境"
    echo "  $0 --skip-ecr          # 跳过 ECR 创建"
}

# 主函数
main() {
    print_info "=========================================="
    print_info "股票技术分析 API - 完整部署流程"
    print_info "=========================================="
    
    # 显示配置
    print_info "部署配置:"
    print_info "  项目名称: $PROJECT_NAME"
    print_info "  环境: $ENVIRONMENT"
    print_info "  AWS 区域: $AWS_REGION"
    print_info "  AWS Profile: $AWS_PROFILE"
    echo
    
    # 执行部署流程
    check_prerequisites
    
    if [ "$SKIP_ECR" != "true" ]; then
        deploy_ecr_repository
    else
        print_info "跳过 ECR 仓库创建步骤"
    fi
    
    if [ "$SKIP_BUILD" != "true" ]; then
        build_and_push_image
    else
        print_info "跳过镜像构建步骤"
    fi
    
    deploy_infrastructure
    
    if [ "$SKIP_VERIFY" != "true" ]; then
        if ! verify_deployment; then
            print_warning "验证步骤失败，但部署可能已成功"
        fi
    else
        print_info "跳过部署验证步骤"
    fi
    
    show_deployment_summary
    
    print_success "=========================================="
    print_success "完整部署流程执行完成！"
    print_success "=========================================="
}

# 解析命令行参数
SKIP_ECR=false
SKIP_BUILD=false
SKIP_VERIFY=false
CLEANUP_ON_FAILURE=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -e|--env)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -r|--region)
            AWS_REGION="$2"
            shift 2
            ;;
        -p|--profile)
            AWS_PROFILE="$2"
            shift 2
            ;;
        --skip-ecr)
            SKIP_ECR=true
            shift
            ;;
        --skip-build)
            SKIP_BUILD=true
            shift
            ;;
        --skip-verify)
            SKIP_VERIFY=true
            shift
            ;;
        --cleanup-on-failure)
            CLEANUP_ON_FAILURE=true
            shift
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
done

# 设置错误处理
if [ "$CLEANUP_ON_FAILURE" = "true" ]; then
    trap 'cleanup_failed_deployment' ERR
fi

# 运行主函数
main
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票技术分析 Flask Web 应用

基于 Flask 框架的股票技术分析 Web 应用，提供 RESTful API 接口。
实现健康检查、CORS 支持和基础路由。

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import os
import logging
import traceback
import json
from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime

# 导入自定义模块
from stock_analyzer import StockAnalyzer, create_analyzer
from auth import authenticate_request, AuthenticationError as AuthError
from cache import get_cache_stats, clear_global_cache

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class APIError(Exception):
    """API 基础异常类"""
    def __init__(self, message: str, status_code: int = 500, error_code: str = None):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(self.message)


class ValidationError(APIError):
    """参数验证错误"""
    def __init__(self, message: str):
        super().__init__(message, 400, "VALIDATION_ERROR")


class AuthenticationError(APIError):
    """认证错误"""
    def __init__(self, message: str):
        super().__init__(message, 401, "AUTHENTICATION_ERROR")


class AuthorizationError(APIError):
    """授权错误"""
    def __init__(self, message: str):
        super().__init__(message, 403, "AUTHORIZATION_ERROR")


class StockDataError(APIError):
    """股票数据错误"""
    def __init__(self, message: str):
        super().__init__(message, 422, "STOCK_DATA_ERROR")

# 创建 Flask 应用
app = Flask(__name__)

# 配置 CORS
CORS(app, 
     origins="*",
     methods=["GET", "POST", "OPTIONS"],
     allow_headers=["Content-Type", "Authorization", "X-Amz-Date", "X-Api-Key", "X-Amz-Security-Token"])

# 应用配置
app.config['JSON_AS_ASCII'] = False  # 支持中文 JSON 响应

# 全局股票分析器实例
stock_analyzer = None


def get_stock_analyzer() -> StockAnalyzer:
    """获取股票分析器实例（单例模式）"""
    global stock_analyzer
    if stock_analyzer is None:
        stock_analyzer = create_analyzer()
        logger.info("股票分析器初始化完成")
    return stock_analyzer


def validate_stock_code(stock_code: str, market_type: str = 'A') -> bool:
    """
    验证股票代码格式
    
    Args:
        stock_code: 股票代码
        market_type: 市场类型
        
    Returns:
        是否有效
    """
    if not stock_code or not isinstance(stock_code, str):
        return False
    
    # A股代码验证
    if market_type == 'A':
        valid_prefixes = ['0', '3', '6', '688', '8']
        return any(stock_code.startswith(prefix) for prefix in valid_prefixes) and len(stock_code) == 6
    
    # 其他市场类型的基本验证
    return len(stock_code) >= 3


def create_api_response(data: dict, status_code: int = 200) -> tuple:
    """
    创建标准化的 API 响应格式
    
    Args:
        data: 响应数据
        status_code: HTTP 状态码
        
    Returns:
        Flask 响应元组
    """
    # 构建标准化的 API 响应格式
    response_body = {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Authorization'
        },
        'body': data
    }
    
    return jsonify(response_body), status_code


@app.route('/health', methods=['GET'])
def health_check():
    """
    健康检查端点
    
    Returns:
        健康状态响应
    """
    logger.info("处理健康检查请求")
    
    # 获取缓存统计信息
    cache_stats = get_cache_stats()
    
    response_data = {
        'status': 'healthy',
        'service': '股票技术分析 Flask API',
        'version': '1.0.0',
        'timestamp': datetime.now().isoformat(),
        'environment': os.environ.get('FLASK_ENV', 'production'),
        'cache_stats': cache_stats
    }
    
    return jsonify(response_data), 200


@app.route('/', methods=['GET'])
def root():
    """
    根路径端点
    
    Returns:
        API 信息响应
    """
    logger.info("处理根路径请求")
    
    response_data = {
        'status': 'ok',
        'message': '股票分析API正在运行',
        'service': '股票技术分析 Flask API',
        'version': '1.0.0',
        'endpoints': {
            'health': 'GET /health',
            'test': 'GET /test-stock/{stock_code}?token=your_token',
            'analyze': 'POST /analyze-stock (需要 Authorization 头)',
            'cache_stats': 'GET /cache/stats?token=your_token',
            'cache_clear': 'DELETE /cache?token=your_token'
        },
        'timestamp': datetime.now().isoformat()
    }
    
    return jsonify(response_data), 200


@app.route('/cache/stats', methods=['GET'])
def cache_stats():
    """
    缓存统计信息端点
    
    Returns:
        缓存统计响应
    """
    logger.info("处理缓存统计请求")
    
    try:
        # 认证（允许查询参数 token）
        token = authenticate_request(allow_query_token=True)
        logger.info(f"Token 验证成功: {token[:10]}...")
        
        # 获取缓存统计信息
        stats = get_cache_stats()
        
        response_data = {
            'status': 'success',
            'cache_statistics': stats,
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify(response_data), 200
        
    except AuthError as e:
        logger.warning(f"认证失败: {e.message}")
        return jsonify({
            'error': e.message,
            'error_code': 'AUTHENTICATION_ERROR'
        }), e.status_code
        
    except Exception as e:
        logger.error(f"获取缓存统计失败: {str(e)}")
        return jsonify({
            'error': '获取缓存统计失败',
            'error_code': 'CACHE_ERROR',
            'details': str(e)
        }), 500


@app.route('/cache', methods=['DELETE'])
def clear_cache():
    """
    清空缓存端点
    
    Returns:
        清空缓存响应
    """
    logger.info("处理清空缓存请求")
    
    try:
        # 认证（允许查询参数 token）
        token = authenticate_request(allow_query_token=True)
        logger.info(f"Token 验证成功: {token[:10]}...")
        
        # 清空缓存
        clear_global_cache()
        
        response_data = {
            'status': 'success',
            'message': '缓存已清空',
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify(response_data), 200
        
    except AuthError as e:
        logger.warning(f"认证失败: {e.message}")
        return jsonify({
            'error': e.message,
            'error_code': 'AUTHENTICATION_ERROR'
        }), e.status_code
        
    except Exception as e:
        logger.error(f"清空缓存失败: {str(e)}")
        return jsonify({
            'error': '清空缓存失败',
            'error_code': 'CACHE_ERROR',
            'details': str(e)
        }), 500


@app.route('/test-stock/<stock_code>', methods=['GET'])
def test_stock(stock_code):
    """
    股票测试端点 GET /test-stock/{stock_code}
    
    Args:
        stock_code: 股票代码
        
    Returns:
        股票分析响应
    """
    logger.info(f"处理股票测试请求: {stock_code}")
    
    try:
        # 认证（允许查询参数 token）
        token = authenticate_request(allow_query_token=True)
        logger.info(f"Token 验证成功: {token[:10]}...")
        
        # 获取查询参数
        market_type = request.args.get('market', request.args.get('market_type', 'A')).upper()
        
        # 验证股票代码
        if not validate_stock_code(stock_code, market_type):
            raise ValidationError(f"无效的股票代码格式: {stock_code}")
        
        # 执行股票分析
        analyzer = get_stock_analyzer()
        result = analyzer.generate_analysis_report(
            stock_code=stock_code,
            market_type=market_type
        )
        
        logger.info(f"股票分析完成: {stock_code}, 评分: {result['report']['score']}")
        
        # 返回标准化的 API 响应格式
        return create_api_response(result['report'])
        
    except AuthError as e:
        logger.warning(f"认证失败: {e.message}")
        return create_api_response({
            'error': e.message,
            'error_code': 'AUTHENTICATION_ERROR'
        }, e.status_code)
        
    except ValidationError as e:
        logger.warning(f"参数验证失败: {e.message}")
        return create_api_response({
            'error': e.message,
            'error_code': 'VALIDATION_ERROR'
        }, 400)
        
    except Exception as e:
        logger.error(f"股票分析失败: {str(e)}")
        return create_api_response({
            'error': '股票分析失败',
            'error_code': 'ANALYSIS_ERROR',
            'details': str(e)
        }, 500)


@app.route('/analyze-stock', methods=['POST'])
def analyze_stock():
    """
    股票分析端点 POST /analyze-stock
    
    Returns:
        股票分析响应
    """
    logger.info("处理股票分析POST请求")
    
    try:
        # 认证（仅支持 Bearer Token）
        token = authenticate_request(allow_query_token=False)
        logger.info(f"Token 验证成功: {token[:10]}...")
        
        # 解析请求体
        if not request.is_json:
            raise ValidationError("请求体必须是 JSON 格式")
        
        request_data = request.get_json()
        if not request_data:
            raise ValidationError("请求体不能为空")
        
        # 提取和验证参数
        stock_code = request_data.get('stock_code')
        if not stock_code:
            raise ValidationError("缺少必需参数: stock_code")
        
        market_type = request_data.get('market_type', 'A')
        start_date = request_data.get('start_date')
        end_date = request_data.get('end_date')
        
        # 验证股票代码
        if not validate_stock_code(stock_code, market_type):
            raise ValidationError(f"无效的股票代码格式: {stock_code}")
        
        # 验证日期格式（如果提供）
        def validate_date_format(date_str):
            if not date_str:
                return True
            try:
                datetime.strptime(date_str, '%Y%m%d')
                return True
            except ValueError:
                return False
        
        if start_date and not validate_date_format(start_date):
            raise ValidationError(f"无效的开始日期格式: {start_date}，应为 YYYYMMDD")
        
        if end_date and not validate_date_format(end_date):
            raise ValidationError(f"无效的结束日期格式: {end_date}，应为 YYYYMMDD")
        
        # 执行股票分析
        analyzer = get_stock_analyzer()
        result = analyzer.generate_analysis_report(
            stock_code=stock_code,
            market_type=market_type,
            start_date=start_date,
            end_date=end_date
        )
        
        logger.info(f"股票分析完成: {stock_code}, 评分: {result['report']['score']}")
        
        # 返回标准化的 API 响应格式
        return create_api_response(result)
        
    except AuthError as e:
        logger.warning(f"认证失败: {e.message}")
        return create_api_response({
            'error': e.message,
            'error_code': 'AUTHENTICATION_ERROR'
        }, e.status_code)
        
    except ValidationError as e:
        logger.warning(f"参数验证失败: {e.message}")
        return create_api_response({
            'error': e.message,
            'error_code': 'VALIDATION_ERROR'
        }, 400)
        
    except Exception as e:
        logger.error(f"股票分析失败: {str(e)}")
        return create_api_response({
            'error': '股票分析失败',
            'error_code': 'ANALYSIS_ERROR',
            'details': str(e)
        }, 500)


@app.errorhandler(404)
def not_found(error):
    """
    404 错误处理器
    
    Args:
        error: 错误对象
        
    Returns:
        404 错误响应
    """
    logger.warning(f"404 错误: {request.url}")
    
    response_data = {
        'error': 'Not Found',
        'message': 'API 端点未找到',
        'path': request.path,
        'timestamp': datetime.now().isoformat()
    }
    
    return jsonify(response_data), 404


@app.errorhandler(405)
def method_not_allowed(error):
    """
    405 错误处理器
    
    Args:
        error: 错误对象
        
    Returns:
        405 错误响应
    """
    logger.warning(f"405 错误: {request.method} {request.url}")
    
    response_data = {
        'error': 'Method Not Allowed',
        'message': f'HTTP 方法 {request.method} 不被允许',
        'allowed_methods': ['GET', 'POST', 'OPTIONS'],
        'timestamp': datetime.now().isoformat()
    }
    
    return jsonify(response_data), 405


@app.errorhandler(APIError)
def handle_api_error(error):
    """
    API 异常处理器
    
    Args:
        error: APIError 异常
        
    Returns:
        标准错误响应
    """
    logger.error(f"API 错误: {error.status_code} - {error.message}")
    
    response_data = {
        'success': False,
        'error': error.message,
        'error_code': error.error_code,
        'status_code': error.status_code,
        'timestamp': datetime.now().isoformat()
    }
    
    return jsonify(response_data), error.status_code


@app.errorhandler(AuthError)
def handle_auth_error(error):
    """
    认证异常处理器
    
    Args:
        error: AuthenticationError 异常
        
    Returns:
        认证错误响应
    """
    logger.warning(f"认证错误: {error.status_code} - {error.message}")
    
    return create_api_response({
        'error': error.message,
        'error_code': 'AUTHENTICATION_ERROR'
    }, error.status_code)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    """
    全局异常处理器
    
    Args:
        error: 未预期的异常
        
    Returns:
        500 错误响应
    """
    # 记录完整的错误信息
    logger.error(f"未预期的错误: {str(error)}")
    logger.error(f"错误堆栈: {traceback.format_exc()}")
    
    # 生产环境不暴露详细错误信息
    is_debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    
    response_data = {
        'success': False,
        'error': '服务器内部错误',
        'error_code': 'INTERNAL_SERVER_ERROR',
        'status_code': 500,
        'timestamp': datetime.now().isoformat()
    }
    
    # 调试模式下包含详细错误信息
    if is_debug:
        response_data['debug_info'] = {
            'error_type': type(error).__name__,
            'error_message': str(error),
            'traceback': traceback.format_exc()
        }
    
    return jsonify(response_data), 500


@app.before_request
def log_request_info():
    """
    请求前日志记录
    """
    logger.info(f"收到请求: {request.method} {request.url}")
    
    # 记录请求体（仅 POST 请求且非敏感信息）
    if request.method == 'POST' and request.is_json:
        try:
            body = request.get_json()
            # 过滤敏感信息
            if isinstance(body, dict):
                safe_body = {k: v for k, v in body.items() if 'token' not in k.lower() and 'password' not in k.lower()}
                logger.info(f"请求体: {safe_body}")
        except Exception:
            pass


@app.after_request
def log_response_info(response):
    """
    请求后日志记录
    
    Args:
        response: Flask 响应对象
        
    Returns:
        响应对象
    """
    logger.info(f"响应状态: {response.status_code}")
    
    # 记录错误响应的详细信息
    if response.status_code >= 400:
        logger.warning(f"错误响应: {response.status_code} - {request.method} {request.url}")
    
    return response


if __name__ == '__main__':
    # 从环境变量获取配置
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    
    logger.info(f"启动 Flask 应用: {host}:{port}, debug={debug}")
    
    app.run(
        host=host,
        port=port,
        debug=debug
    )
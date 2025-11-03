#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pytest 配置文件

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import os
import sys
import pytest
from unittest.mock import patch

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """设置测试环境变量"""
    test_env = {
        'FLASK_ENV': 'testing',
        'FLASK_DEBUG': 'false',
        'VALID_TOKENS': 'test_token,xue123,xue1234',
        'LOG_LEVEL': 'ERROR',  # 减少测试时的日志输出
        'CACHE_TTL': '60',
        'CACHE_MAX_SIZE': '10'
    }
    
    with patch.dict(os.environ, test_env):
        yield

@pytest.fixture
def app():
    """创建 Flask 应用实例用于测试"""
    from app import app as flask_app
    
    # 配置测试模式
    flask_app.config['TESTING'] = True
    flask_app.config['WTF_CSRF_ENABLED'] = False
    
    return flask_app

@pytest.fixture
def client(app):
    """创建测试客户端"""
    return app.test_client()

@pytest.fixture
def auth_headers():
    """提供认证头"""
    return {
        'Authorization': 'Bearer test_token',
        'Content-Type': 'application/json'
    }

@pytest.fixture
def sample_stock_data():
    """提供示例股票数据"""
    return {
        'stock_code': '600519',
        'market_type': 'A',
        'start_date': '20241001',
        'end_date': '20241101'
    }
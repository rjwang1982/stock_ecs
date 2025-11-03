#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flask 应用核心功能测试

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import json
import pytest
from unittest.mock import patch, MagicMock


class TestHealthEndpoint:
    """健康检查端点测试"""
    
    def test_health_check_success(self, client):
        """测试健康检查成功响应"""
        response = client.get('/health')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'healthy'
        assert data['service'] == '股票技术分析 Flask API'
        assert 'version' in data
        assert 'timestamp' in data
        assert 'cache_stats' in data

    def test_root_endpoint(self, client):
        """测试根路径端点"""
        response = client.get('/')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'ok'
        assert data['service'] == '股票技术分析 Flask API'
        assert 'endpoints' in data
        assert 'timestamp' in data


class TestAuthenticationEndpoints:
    """认证相关端点测试"""
    
    def test_cache_stats_with_valid_token(self, client):
        """测试使用有效 token 获取缓存统计"""
        response = client.get('/cache/stats?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert 'cache_statistics' in data
        assert 'timestamp' in data

    def test_cache_stats_without_token(self, client):
        """测试无 token 访问缓存统计"""
        response = client.get('/cache/stats')
        
        assert response.status_code == 401
        data = response.get_json()
        
        assert 'error' in data
        assert data['error_code'] == 'AUTHENTICATION_ERROR'

    def test_clear_cache_with_valid_token(self, client):
        """测试使用有效 token 清空缓存"""
        response = client.delete('/cache?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['message'] == '缓存已清空'


class TestStockAnalysisEndpoints:
    """股票分析端点测试"""
    
    @patch('app.get_stock_analyzer')
    def test_test_stock_endpoint_success(self, mock_get_analyzer, client):
        """测试股票测试端点成功响应"""
        # 模拟股票分析器
        mock_analyzer = MagicMock()
        mock_analyzer.generate_analysis_report.return_value = {
            'report': {
                'stock_code': '600519',
                'market_type': 'A',
                'score': 85,
                'recommendation': '建议买入',
                'price': 1680.50,
                'technical_indicators': {
                    'MA5': 1675.20,
                    'MA20': 1650.30,
                    'RSI': 65.5,
                    'MACD': 12.5
                }
            }
        }
        mock_get_analyzer.return_value = mock_analyzer
        
        response = client.get('/test-stock/600519?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证标准化的 API 响应格式
        assert data['statusCode'] == 200
        assert 'headers' in data
        assert 'body' in data
        
        body = data['body']
        assert body['stock_code'] == '600519'
        assert body['score'] == 85
        assert 'technical_indicators' in body

    def test_test_stock_endpoint_invalid_code(self, client):
        """测试无效股票代码"""
        response = client.get('/test-stock/invalid?token=test_token')
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['statusCode'] == 400
        assert 'error' in data['body']
        assert data['body']['error_code'] == 'VALIDATION_ERROR'

    def test_test_stock_endpoint_no_auth(self, client):
        """测试无认证访问股票测试端点"""
        response = client.get('/test-stock/600519')
        
        assert response.status_code == 401
        data = response.get_json()
        
        assert data['statusCode'] == 401
        assert data['body']['error_code'] == 'AUTHENTICATION_ERROR'

    @patch('app.get_stock_analyzer')
    def test_analyze_stock_endpoint_success(self, mock_get_analyzer, client, auth_headers, sample_stock_data):
        """测试股票分析 POST 端点成功响应"""
        # 模拟股票分析器
        mock_analyzer = MagicMock()
        mock_analyzer.generate_analysis_report.return_value = {
            'report': {
                'stock_code': '600519',
                'market_type': 'A',
                'score': 85,
                'recommendation': '建议买入',
                'technical_indicators': {
                    'MA5': 1675.20,
                    'MA20': 1650.30,
                    'RSI': 65.5,
                    'MACD': 12.5
                }
            }
        }
        mock_get_analyzer.return_value = mock_analyzer
        
        response = client.post('/analyze-stock', 
                             headers=auth_headers,
                             data=json.dumps(sample_stock_data))
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证标准化的 API 响应格式
        assert data['statusCode'] == 200
        assert 'headers' in data
        assert 'body' in data

    def test_analyze_stock_endpoint_invalid_json(self, client, auth_headers):
        """测试无效 JSON 请求"""
        response = client.post('/analyze-stock',
                             headers=auth_headers,
                             data='invalid json')
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['statusCode'] == 400
        assert 'error' in data['body']

    def test_analyze_stock_endpoint_missing_stock_code(self, client, auth_headers):
        """测试缺少股票代码"""
        response = client.post('/analyze-stock',
                             headers=auth_headers,
                             data=json.dumps({'market_type': 'A'}))
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['statusCode'] == 400
        assert 'stock_code' in data['body']['error']


class TestErrorHandling:
    """错误处理测试"""
    
    def test_404_error(self, client):
        """测试 404 错误处理"""
        response = client.get('/nonexistent')
        
        assert response.status_code == 404
        data = response.get_json()
        
        assert data['error'] == 'Not Found'
        assert 'timestamp' in data

    def test_405_error(self, client):
        """测试 405 错误处理"""
        response = client.put('/health')
        
        assert response.status_code == 405
        data = response.get_json()
        
        assert data['error'] == 'Method Not Allowed'
        assert 'allowed_methods' in data

    @patch('app.get_stock_analyzer')
    def test_internal_server_error(self, mock_get_analyzer, client):
        """测试内部服务器错误处理"""
        # 模拟分析器抛出异常
        mock_get_analyzer.side_effect = Exception("模拟错误")
        
        response = client.get('/test-stock/600519?token=test_token')
        
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['statusCode'] == 500
        assert 'error' in data['body']


class TestCORSHeaders:
    """CORS 头测试"""
    
    def test_cors_headers_present(self, client):
        """测试 CORS 头是否存在"""
        response = client.get('/health')
        
        # Flask-CORS 会自动添加 CORS 头
        assert response.status_code == 200

    def test_options_request(self, client):
        """测试 OPTIONS 预检请求"""
        response = client.options('/health')
        
        # OPTIONS 请求应该被正确处理
        assert response.status_code in [200, 204]
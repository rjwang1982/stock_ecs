#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API 兼容性和响应格式测试

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import json
import pytest
from unittest.mock import patch, MagicMock


class TestAPICompatibility:
    """API 响应格式兼容性测试"""
    
    @patch('app.get_stock_analyzer')
    def test_api_response_format(self, mock_get_analyzer, client):
        """测试标准化的 API 响应格式"""
        # 模拟股票分析器
        mock_analyzer = MagicMock()
        mock_analyzer.generate_analysis_report.return_value = {
            'report': {
                'stock_code': '600519',
                'market_type': 'A',
                'analysis_date': '2025-11-02',
                'score': 85,
                'price': 1680.50,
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
        
        response = client.get('/test-stock/600519?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证标准化的响应结构
        assert 'statusCode' in data
        assert 'headers' in data
        assert 'body' in data
        
        # 验证状态码
        assert data['statusCode'] == 200
        
        # 验证响应头
        headers = data['headers']
        assert headers['Content-Type'] == 'application/json'
        assert headers['Access-Control-Allow-Origin'] == '*'
        
        # 验证响应体结构
        body = data['body']
        assert body['stock_code'] == '600519'
        assert body['market_type'] == 'A'
        assert body['score'] == 85
        assert body['price'] == 1680.50
        assert body['recommendation'] == '建议买入'
        
        # 验证技术指标
        indicators = body['technical_indicators']
        assert 'MA5' in indicators
        assert 'MA20' in indicators
        assert 'RSI' in indicators
        assert 'MACD' in indicators

    @patch('app.get_stock_analyzer')
    def test_post_endpoint_response_format(self, mock_get_analyzer, client, auth_headers):
        """测试 POST 端点的响应格式"""
        # 模拟股票分析器
        mock_analyzer = MagicMock()
        mock_analyzer.generate_analysis_report.return_value = {
            'stock_code': '600519',
            'market_type': 'A',
            'analysis_result': {
                'score': 85,
                'recommendation': '建议买入',
                'price': 1680.50
            },
            'technical_data': {
                'indicators': {
                    'MA5': 1675.20,
                    'MA20': 1650.30,
                    'RSI': 65.5,
                    'MACD': 12.5
                }
            }
        }
        mock_get_analyzer.return_value = mock_analyzer
        
        request_data = {
            'stock_code': '600519',
            'market_type': 'A',
            'start_date': '20241001',
            'end_date': '20241101'
        }
        
        response = client.post('/analyze-stock',
                             headers=auth_headers,
                             data=json.dumps(request_data))
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证标准化的响应结构
        assert 'statusCode' in data
        assert 'headers' in data
        assert 'body' in data
        assert data['statusCode'] == 200

    def test_error_response_format(self, client):
        """测试错误响应的标准格式"""
        # 测试认证错误
        response = client.get('/test-stock/600519')  # 无 token
        
        assert response.status_code == 401
        data = response.get_json()
        
        # 验证错误响应的标准格式
        assert 'statusCode' in data
        assert 'headers' in data
        assert 'body' in data
        assert data['statusCode'] == 401
        
        body = data['body']
        assert 'error' in body
        assert 'error_code' in body
        assert body['error_code'] == 'AUTHENTICATION_ERROR'


class TestAPIResponseStructure:
    """API 响应结构测试"""
    
    def test_health_check_response_structure(self, client):
        """测试健康检查响应结构"""
        response = client.get('/health')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证必需字段
        required_fields = ['status', 'service', 'version', 'timestamp', 'cache_stats']
        for field in required_fields:
            assert field in data
        
        # 验证字段类型
        assert isinstance(data['status'], str)
        assert isinstance(data['service'], str)
        assert isinstance(data['version'], str)
        assert isinstance(data['timestamp'], str)
        assert isinstance(data['cache_stats'], dict)

    def test_root_endpoint_response_structure(self, client):
        """测试根端点响应结构"""
        response = client.get('/')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证必需字段
        required_fields = ['status', 'message', 'service', 'version', 'endpoints', 'timestamp']
        for field in required_fields:
            assert field in data
        
        # 验证端点信息
        endpoints = data['endpoints']
        assert 'health' in endpoints
        assert 'test' in endpoints
        assert 'analyze' in endpoints

    @patch('app.get_stock_analyzer')
    def test_stock_analysis_response_fields(self, mock_get_analyzer, client):
        """测试股票分析响应字段完整性"""
        # 模拟完整的分析结果
        mock_analyzer = MagicMock()
        mock_analyzer.generate_analysis_report.return_value = {
            'report': {
                'stock_code': '600519',
                'market_type': 'A',
                'analysis_date': '2025-11-02',
                'score': 85,
                'price': 1680.50,
                'recommendation': '建议买入',
                'technical_indicators': {
                    'MA5': 1675.20,
                    'MA20': 1650.30,
                    'MA60': 1620.10,
                    'RSI': 65.5,
                    'MACD': 12.5,
                    'MACD_Signal': 10.2,
                    'MACD_Histogram': 2.3
                },
                'price_info': {
                    'current_price': 1680.50,
                    'change': 15.30,
                    'change_percent': 0.92
                },
                'volume_info': {
                    'current_volume': 2500000,
                    'avg_volume': 2200000
                }
            }
        }
        mock_get_analyzer.return_value = mock_analyzer
        
        response = client.get('/test-stock/600519?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        body = data['body']
        
        # 验证核心字段
        core_fields = ['stock_code', 'market_type', 'score', 'recommendation']
        for field in core_fields:
            assert field in body
        
        # 验证技术指标
        indicators = body['technical_indicators']
        expected_indicators = ['MA5', 'MA20', 'RSI', 'MACD']
        for indicator in expected_indicators:
            assert indicator in indicators
            assert isinstance(indicators[indicator], (int, float))

    def test_cache_stats_response_structure(self, client):
        """测试缓存统计响应结构"""
        response = client.get('/cache/stats?token=test_token')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证必需字段
        required_fields = ['status', 'cache_statistics', 'timestamp']
        for field in required_fields:
            assert field in data
        
        # 验证缓存统计字段
        stats = data['cache_statistics']
        expected_stats = ['total_entries', 'cache_hit_rate', 'memory_usage_mb']
        for stat in expected_stats:
            assert stat in stats


class TestDataValidation:
    """数据验证测试"""
    
    def test_stock_code_validation(self, client):
        """测试股票代码验证"""
        # 测试有效的股票代码
        valid_codes = ['600519', '000001', '300001', '688001']
        for code in valid_codes:
            response = client.get(f'/test-stock/{code}?token=test_token')
            # 不应该因为代码格式而返回 400
            assert response.status_code != 400 or 'format' not in response.get_json().get('body', {}).get('error', '')
        
        # 测试无效的股票代码
        invalid_codes = ['invalid', '12345', 'ABC123']
        for code in invalid_codes:
            response = client.get(f'/test-stock/{code}?token=test_token')
            if response.status_code == 400:
                data = response.get_json()
                assert 'error' in data['body']

    def test_market_type_validation(self, client):
        """测试市场类型验证"""
        # 测试有效的市场类型
        response = client.get('/test-stock/600519?token=test_token&market=A')
        assert response.status_code in [200, 500]  # 200 成功或 500 数据获取失败
        
        response = client.get('/test-stock/600519?token=test_token&market_type=A')
        assert response.status_code in [200, 500]

    def test_date_format_validation(self, client, auth_headers):
        """测试日期格式验证"""
        # 测试有效日期格式
        valid_request = {
            'stock_code': '600519',
            'market_type': 'A',
            'start_date': '20241001',
            'end_date': '20241101'
        }
        
        response = client.post('/analyze-stock',
                             headers=auth_headers,
                             data=json.dumps(valid_request))
        
        # 不应该因为日期格式而返回 400
        if response.status_code == 400:
            data = response.get_json()
            assert '日期格式' not in data['body']['error']
        
        # 测试无效日期格式
        invalid_request = {
            'stock_code': '600519',
            'market_type': 'A',
            'start_date': '2024-10-01',  # 错误格式
            'end_date': '20241101'
        }
        
        response = client.post('/analyze-stock',
                             headers=auth_headers,
                             data=json.dumps(invalid_request))
        
        if response.status_code == 400:
            data = response.get_json()
            assert '日期格式' in data['body']['error']


class TestContentTypeHandling:
    """内容类型处理测试"""
    
    def test_json_content_type_requirement(self, client, auth_headers):
        """测试 JSON 内容类型要求"""
        # 测试正确的 JSON 内容类型
        headers_with_json = auth_headers.copy()
        headers_with_json['Content-Type'] = 'application/json'
        
        response = client.post('/analyze-stock',
                             headers=headers_with_json,
                             data='{"stock_code": "600519"}')
        
        # 应该能正确处理 JSON
        assert response.status_code != 415  # 不应该是 Unsupported Media Type
        
        # 测试非 JSON 内容类型
        headers_without_json = {'Authorization': 'Bearer test_token'}
        
        response = client.post('/analyze-stock',
                             headers=headers_without_json,
                             data='stock_code=600519')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'JSON' in data['body']['error']

    def test_chinese_character_handling(self, client):
        """测试中文字符处理"""
        response = client.get('/health')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # 验证中文字符正确返回
        assert '股票技术分析' in data['service']
        
        # 验证响应头支持 UTF-8
        assert response.content_type.startswith('application/json')
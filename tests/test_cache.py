#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓存机制测试

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import time
import pytest
from unittest.mock import patch
from cache import SimpleCache, get_cache_stats, clear_global_cache, get_cache


class TestSimpleCache:
    """SimpleCache 类测试"""
    
    def test_cache_initialization(self):
        """测试缓存初始化"""
        cache = SimpleCache(ttl=300)
        
        assert cache._ttl == 300
        assert len(cache._cache) == 0

    def test_cache_set_and_get(self):
        """测试缓存设置和获取"""
        cache = SimpleCache(ttl=300)
        
        # 设置缓存
        cache.set('test_key', {'data': 'test_value'})
        
        # 获取缓存
        result = cache.get('test_key')
        
        assert result is not None
        assert result['data'] == 'test_value'

    def test_cache_expiration(self):
        """测试缓存过期"""
        cache = SimpleCache(ttl=1)  # 1秒过期
        
        # 设置缓存
        cache.set('test_key', {'data': 'test_value'})
        
        # 立即获取应该成功
        result = cache.get('test_key')
        assert result is not None
        
        # 等待过期
        time.sleep(1.1)
        
        # 过期后获取应该返回 None
        result = cache.get('test_key')
        assert result is None

    def test_cache_size_limit(self):
        """测试缓存大小限制"""
        cache = SimpleCache(ttl=300)
        
        # 模拟超过限制的缓存条目
        for i in range(105):  # 超过默认的 100 个限制
            cache.set(f'key_{i}', f'value_{i}')
        
        # 验证缓存大小被限制
        assert len(cache._cache) <= 100

    def test_cache_nonexistent_key(self):
        """测试获取不存在的键"""
        cache = SimpleCache(ttl=300)
        
        result = cache.get('nonexistent_key')
        assert result is None


class TestGlobalCacheOperations:
    """全局缓存操作测试"""
    
    def test_get_cache_stats(self):
        """测试获取缓存统计"""
        # 清空缓存
        clear_global_cache()
        
        # 添加一些缓存数据
        set_cached_data('test_key_1', {'data': 'value1'})
        set_cached_data('test_key_2', {'data': 'value2'})
        
        stats = get_cache_stats()
        
        assert 'total_entries' in stats
        assert 'cache_hit_rate' in stats
        assert 'memory_usage_mb' in stats
        assert stats['total_entries'] >= 2

    def test_clear_global_cache(self):
        """测试清空全局缓存"""
        # 添加缓存数据
        set_cached_data('test_key', {'data': 'value'})
        
        # 验证数据存在
        result = get_cached_data('test_key')
        assert result is not None
        
        # 清空缓存
        clear_global_cache()
        
        # 验证数据被清空
        result = get_cached_data('test_key')
        assert result is None
        
        # 验证统计信息
        stats = get_cache_stats()
        assert stats['total_entries'] == 0

    def test_cached_data_operations(self):
        """测试缓存数据操作"""
        # 清空缓存
        clear_global_cache()
        
        # 测试设置和获取
        test_data = {
            'stock_code': '600519',
            'price': 1680.50,
            'indicators': {'MA5': 1675.20}
        }
        
        set_cached_data('stock:600519', test_data)
        result = get_cached_data('stock:600519')
        
        assert result is not None
        assert result['stock_code'] == '600519'
        assert result['price'] == 1680.50

    def test_cache_key_generation(self):
        """测试缓存键生成策略"""
        from cache import generate_cache_key
        
        # 测试股票数据缓存键
        key1 = generate_cache_key('600519', 'A', '20241001', '20241101')
        key2 = generate_cache_key('600519', 'A', '20241001', '20241101')
        key3 = generate_cache_key('000001', 'A', '20241001', '20241101')
        
        # 相同参数应该生成相同的键
        assert key1 == key2
        
        # 不同参数应该生成不同的键
        assert key1 != key3
        
        # 键应该包含关键信息
        assert '600519' in key1
        assert 'A' in key1

    @patch('cache.time.time')
    def test_cache_ttl_behavior(self, mock_time):
        """测试缓存 TTL 行为"""
        # 模拟时间
        mock_time.return_value = 1000
        
        cache = SimpleCache(ttl=300)  # 5分钟 TTL
        
        # 设置缓存
        cache.set('test_key', {'data': 'test_value'})
        
        # 模拟时间推进但未过期
        mock_time.return_value = 1200  # 3分钟后
        result = cache.get('test_key')
        assert result is not None
        
        # 模拟时间推进过期
        mock_time.return_value = 1400  # 6分钟后
        result = cache.get('test_key')
        assert result is None


class TestCacheIntegration:
    """缓存集成测试"""
    
    def test_stock_data_caching_workflow(self):
        """测试股票数据缓存工作流"""
        from cache import generate_cache_key, get_cached_data, set_cached_data
        
        # 清空缓存
        clear_global_cache()
        
        # 模拟股票数据
        stock_code = '600519'
        market_type = 'A'
        stock_data = {
            'stock_code': stock_code,
            'market_type': market_type,
            'price': 1680.50,
            'analysis_result': {
                'score': 85,
                'recommendation': '建议买入'
            }
        }
        
        # 生成缓存键
        cache_key = generate_cache_key(stock_code, market_type)
        
        # 第一次获取（缓存未命中）
        cached_result = get_cached_data(cache_key)
        assert cached_result is None
        
        # 设置缓存
        set_cached_data(cache_key, stock_data)
        
        # 第二次获取（缓存命中）
        cached_result = get_cached_data(cache_key)
        assert cached_result is not None
        assert cached_result['stock_code'] == stock_code
        assert cached_result['price'] == 1680.50

    def test_cache_performance_metrics(self):
        """测试缓存性能指标"""
        # 清空缓存
        clear_global_cache()
        
        # 模拟一些缓存操作
        for i in range(10):
            set_cached_data(f'key_{i}', {'value': i})
        
        # 模拟一些缓存命中
        for i in range(5):
            get_cached_data(f'key_{i}')
        
        # 模拟一些缓存未命中
        for i in range(10, 15):
            get_cached_data(f'key_{i}')
        
        stats = get_cache_stats()
        
        # 验证统计信息
        assert stats['total_entries'] == 10
        assert 'cache_hit_rate' in stats
        assert 'memory_usage_mb' in stats
        assert stats['memory_usage_mb'] > 0
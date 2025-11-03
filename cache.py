#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
股票分析 API 内存缓存模块

实现简单的 Python 字典缓存，支持 TTL 过期机制和 LRU 清理。
用于缓存股票数据和分析结果，减少外部 API 调用。

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import time
import threading
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SimpleCache:
    """
    简单的内存缓存实现
    
    特性:
    - 基于 Python 字典的内存存储
    - TTL (Time To Live) 过期机制
    - LRU (Least Recently Used) 清理策略
    - 线程安全
    - 内存使用限制
    """
    
    def __init__(self, ttl: int = 300, max_size: int = 100):
        """
        初始化缓存
        
        Args:
            ttl: 缓存过期时间（秒），默认 5 分钟
            max_size: 最大缓存条目数，默认 100 个
        """
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._ttl = ttl
        self._max_size = max_size
        self._lock = threading.RLock()  # 可重入锁，支持线程安全
        
        logger.info(f"缓存初始化完成: TTL={ttl}秒, 最大条目数={max_size}")
    
    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在或已过期则返回 None
        """
        with self._lock:
            if key not in self._cache:
                return None
            
            entry = self._cache[key]
            current_time = time.time()
            
            # 检查是否过期
            if current_time - entry['timestamp'] > self._ttl:
                del self._cache[key]
                return None
            
            # 更新访问时间（用于 LRU）
            entry['access_time'] = current_time
            
            return entry['data']
    
    def set(self, key: str, value: Any) -> None:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
        """
        with self._lock:
            current_time = time.time()
            
            # 如果缓存已满，清理最旧的条目
            if len(self._cache) >= self._max_size and key not in self._cache:
                self._evict_lru()
            
            # 设置缓存条目
            self._cache[key] = {
                'data': value,
                'timestamp': current_time,
                'access_time': current_time
            }
            

    
    def delete(self, key: str) -> bool:
        """
        删除缓存条目
        
        Args:
            key: 缓存键
            
        Returns:
            是否成功删除
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def clear(self) -> None:
        """清空所有缓存"""
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            logger.info(f"缓存已清空，删除了 {count} 个条目")
    
    def size(self) -> int:
        """获取当前缓存条目数"""
        with self._lock:
            return len(self._cache)
    
    def cleanup_expired(self) -> int:
        """
        清理所有过期的缓存条目
        
        Returns:
            清理的条目数
        """
        with self._lock:
            current_time = time.time()
            expired_keys = []
            
            for key, entry in self._cache.items():
                if current_time - entry['timestamp'] > self._ttl:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._cache[key]
            
            if expired_keys:
                logger.info(f"清理了 {len(expired_keys)} 个过期缓存条目")
            
            return len(expired_keys)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息
        
        Returns:
            包含缓存统计的字典
        """
        with self._lock:
            current_time = time.time()
            expired_count = 0
            
            for entry in self._cache.values():
                if current_time - entry['timestamp'] > self._ttl:
                    expired_count += 1
            
            return {
                'total_entries': len(self._cache),
                'expired_entries': expired_count,
                'active_entries': len(self._cache) - expired_count,
                'max_size': self._max_size,
                'ttl_seconds': self._ttl,
                'memory_usage_estimate': self._estimate_memory_usage()
            }
    
    def _evict_lru(self) -> None:
        """清理最近最少使用的缓存条目"""
        if not self._cache:
            return
        
        # 找到访问时间最早的条目
        def get_access_time(key):
            return self._cache[key]['access_time']
        
        oldest_key = min(self._cache.keys(), key=get_access_time)
        
        del self._cache[oldest_key]

    
    def _estimate_memory_usage(self) -> str:
        """
        估算内存使用量
        
        Returns:
            内存使用量的字符串表示
        """
        try:
            import sys
            total_size = sys.getsizeof(self._cache)
            
            for key, entry in self._cache.items():
                total_size += sys.getsizeof(key)
                total_size += sys.getsizeof(entry)
                total_size += sys.getsizeof(entry.get('data', ''))
            
            # 转换为可读格式
            if total_size < 1024:
                return f"{total_size} B"
            elif total_size < 1024 * 1024:
                return f"{total_size / 1024:.1f} KB"
            else:
                return f"{total_size / (1024 * 1024):.1f} MB"
        
        except Exception:
            return "未知"


class StockDataCache:
    """
    股票数据专用缓存
    
    提供针对股票数据的缓存键生成和管理功能
    """
    
    def __init__(self, ttl: int = 300, max_size: int = 100):
        """
        初始化股票数据缓存
        
        Args:
            ttl: 缓存过期时间（秒）
            max_size: 最大缓存条目数
        """
        self._cache = SimpleCache(ttl=ttl, max_size=max_size)
        logger.info("股票数据缓存初始化完成")
    
    def generate_cache_key(self, stock_code: str, market_type: str = 'A',
                          start_date: Optional[str] = None,
                          end_date: Optional[str] = None,
                          cache_type: str = 'data') -> str:
        """
        生成缓存键
        
        Args:
            stock_code: 股票代码
            market_type: 市场类型
            start_date: 开始日期
            end_date: 结束日期
            cache_type: 缓存类型 ('data', 'analysis', 'report')
            
        Returns:
            缓存键字符串
        """
        # 标准化日期格式
        if start_date:
            start_date = start_date.replace('-', '').replace('/', '')
        if end_date:
            end_date = end_date.replace('-', '').replace('/', '')
        
        # 构建缓存键
        key_parts = [
            cache_type,
            stock_code.upper(),
            market_type.upper()
        ]
        
        if start_date:
            key_parts.append(f"start_{start_date}")
        if end_date:
            key_parts.append(f"end_{end_date}")
        
        cache_key = ":".join(key_parts)
        return cache_key
    
    def get_stock_data(self, stock_code: str, market_type: str = 'A',
                      start_date: Optional[str] = None,
                      end_date: Optional[str] = None) -> Optional[Any]:
        """
        获取股票数据缓存
        
        Args:
            stock_code: 股票代码
            market_type: 市场类型
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            缓存的股票数据，如果不存在则返回 None
        """
        cache_key = self.generate_cache_key(
            stock_code, market_type, start_date, end_date, 'data'
        )
        return self._cache.get(cache_key)
    
    def set_stock_data(self, stock_code: str, data: Any, market_type: str = 'A',
                      start_date: Optional[str] = None,
                      end_date: Optional[str] = None) -> None:
        """
        设置股票数据缓存
        
        Args:
            stock_code: 股票代码
            data: 股票数据
            market_type: 市场类型
            start_date: 开始日期
            end_date: 结束日期
        """
        cache_key = self.generate_cache_key(
            stock_code, market_type, start_date, end_date, 'data'
        )
        self._cache.set(cache_key, data)
    
    def get_analysis_result(self, stock_code: str, market_type: str = 'A',
                           start_date: Optional[str] = None,
                           end_date: Optional[str] = None) -> Optional[Any]:
        """
        获取分析结果缓存
        
        Args:
            stock_code: 股票代码
            market_type: 市场类型
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            缓存的分析结果，如果不存在则返回 None
        """
        cache_key = self.generate_cache_key(
            stock_code, market_type, start_date, end_date, 'analysis'
        )
        return self._cache.get(cache_key)
    
    def set_analysis_result(self, stock_code: str, result: Any, market_type: str = 'A',
                           start_date: Optional[str] = None,
                           end_date: Optional[str] = None) -> None:
        """
        设置分析结果缓存
        
        Args:
            stock_code: 股票代码
            result: 分析结果
            market_type: 市场类型
            start_date: 开始日期
            end_date: 结束日期
        """
        cache_key = self.generate_cache_key(
            stock_code, market_type, start_date, end_date, 'analysis'
        )
        self._cache.set(cache_key, result)
    
    def clear_stock_cache(self, stock_code: str) -> int:
        """
        清理特定股票的所有缓存
        
        Args:
            stock_code: 股票代码
            
        Returns:
            清理的条目数
        """
        with self._cache._lock:
            keys_to_delete = []
            stock_code_upper = stock_code.upper()
            
            for key in self._cache._cache.keys():
                if stock_code_upper in key:
                    keys_to_delete.append(key)
            
            for key in keys_to_delete:
                self._cache.delete(key)
            
            logger.info(f"清理股票 {stock_code} 的 {len(keys_to_delete)} 个缓存条目")
            return len(keys_to_delete)
    
    def cleanup_expired(self) -> int:
        """清理过期缓存"""
        return self._cache.cleanup_expired()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        return self._cache.get_stats()
    
    def clear(self) -> None:
        """清空所有缓存"""
        self._cache.clear()


# 全局缓存实例
_global_cache: Optional[StockDataCache] = None


def get_cache() -> StockDataCache:
    """
    获取全局缓存实例（单例模式）
    
    Returns:
        股票数据缓存实例
    """
    global _global_cache
    if _global_cache is None:
        _global_cache = StockDataCache(ttl=300, max_size=100)  # 5分钟TTL，最多100个条目
        logger.info("全局股票数据缓存实例创建完成")
    return _global_cache


def clear_global_cache() -> None:
    """清空全局缓存"""
    global _global_cache
    if _global_cache is not None:
        _global_cache.clear()
        logger.info("全局缓存已清空")


def get_cache_stats() -> Dict[str, Any]:
    """
    获取全局缓存统计信息
    
    Returns:
        缓存统计信息
    """
    cache = get_cache()
    return cache.get_stats()
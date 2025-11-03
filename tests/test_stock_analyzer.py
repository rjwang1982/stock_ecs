#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票分析算法测试

作者: RJ.Wang
邮箱: wangrenjun@gmail.com
创建时间: 2025-11-02
版本: 1.0
许可证: MIT
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from stock_analyzer import StockAnalyzer, create_analyzer


class TestStockAnalyzer:
    """股票分析器测试"""
    
    def test_analyzer_initialization(self):
        """测试分析器初始化"""
        analyzer = create_analyzer()
        
        assert analyzer is not None
        assert hasattr(analyzer, 'generate_analysis_report')

    def test_create_analyzer_singleton(self):
        """测试分析器单例模式"""
        analyzer1 = create_analyzer()
        analyzer2 = create_analyzer()
        
        # 应该返回同一个实例
        assert analyzer1 is analyzer2

    @patch('stock_analyzer.ak.stock_zh_a_hist')
    def test_stock_data_fetching(self, mock_ak_hist):
        """测试股票数据获取"""
        # 模拟 akshare 返回的数据
        mock_data = pd.DataFrame({
            '日期': pd.date_range('2024-10-01', periods=30),
            '开盘': np.random.uniform(1600, 1700, 30),
            '收盘': np.random.uniform(1600, 1700, 30),
            '最高': np.random.uniform(1650, 1750, 30),
            '最低': np.random.uniform(1550, 1650, 30),
            '成交量': np.random.uniform(1000000, 5000000, 30)
        })
        mock_ak_hist.return_value = mock_data
        
        analyzer = create_analyzer()
        
        # 测试数据获取
        result = analyzer.get_stock_data('600519', 'A')
        
        assert result is not None
        assert len(result) == 30
        assert '日期' in result.columns
        assert '收盘' in result.columns

    def test_technical_indicators_calculation(self):
        """测试技术指标计算"""
        # 创建模拟股票数据
        dates = pd.date_range('2024-10-01', periods=30)
        mock_data = pd.DataFrame({
            '日期': dates,
            '开盘': np.random.uniform(1600, 1700, 30),
            '收盘': np.linspace(1600, 1700, 30),  # 上升趋势
            '最高': np.random.uniform(1650, 1750, 30),
            '最低': np.random.uniform(1550, 1650, 30),
            '成交量': np.random.uniform(1000000, 5000000, 30)
        })
        
        analyzer = create_analyzer()
        
        # 测试移动平均线计算
        ma5 = analyzer.calculate_ma(mock_data['收盘'], 5)
        ma20 = analyzer.calculate_ma(mock_data['收盘'], 20)
        
        assert len(ma5) == len(mock_data)
        assert len(ma20) == len(mock_data)
        assert not np.isnan(ma5.iloc[-1])  # 最后一个值不应该是 NaN

    def test_rsi_calculation(self):
        """测试 RSI 指标计算"""
        # 创建有明确趋势的价格数据
        prices = pd.Series([100, 102, 104, 103, 105, 107, 106, 108, 110, 109])
        
        analyzer = create_analyzer()
        rsi = analyzer.calculate_rsi(prices, period=5)
        
        assert len(rsi) == len(prices)
        # RSI 应该在 0-100 之间
        valid_rsi = rsi.dropna()
        assert all(0 <= val <= 100 for val in valid_rsi)

    def test_macd_calculation(self):
        """测试 MACD 指标计算"""
        # 创建价格数据
        prices = pd.Series(np.linspace(100, 120, 50))  # 上升趋势
        
        analyzer = create_analyzer()
        macd_line, signal_line, histogram = analyzer.calculate_macd(prices)
        
        assert len(macd_line) == len(prices)
        assert len(signal_line) == len(prices)
        assert len(histogram) == len(prices)

    @patch('stock_analyzer.ak.stock_zh_a_hist')
    def test_analysis_report_generation(self, mock_ak_hist):
        """测试分析报告生成"""
        # 模拟股票数据
        mock_data = pd.DataFrame({
            '日期': pd.date_range('2024-10-01', periods=30),
            '开盘': np.random.uniform(1600, 1700, 30),
            '收盘': np.linspace(1600, 1700, 30),  # 上升趋势
            '最高': np.random.uniform(1650, 1750, 30),
            '最低': np.random.uniform(1550, 1650, 30),
            '成交量': np.random.uniform(1000000, 5000000, 30)
        })
        mock_ak_hist.return_value = mock_data
        
        analyzer = create_analyzer()
        
        # 生成分析报告
        result = analyzer.generate_analysis_report('600519', 'A')
        
        assert 'report' in result
        report = result['report']
        
        # 验证报告结构
        assert 'stock_code' in report
        assert 'market_type' in report
        assert 'score' in report
        assert 'recommendation' in report
        assert 'technical_indicators' in report
        
        # 验证评分范围
        assert 0 <= report['score'] <= 100
        
        # 验证技术指标
        indicators = report['technical_indicators']
        assert 'MA5' in indicators
        assert 'MA20' in indicators
        assert 'RSI' in indicators
        assert 'MACD' in indicators

    def test_score_calculation_logic(self):
        """测试评分计算逻辑"""
        analyzer = create_analyzer()
        
        # 测试不同的技术指标组合
        test_cases = [
            # 强烈看涨信号
            {
                'ma_signal': 1,    # MA5 > MA20
                'rsi': 65,         # 适中 RSI
                'macd_signal': 1,  # MACD 看涨
                'expected_range': (70, 100)
            },
            # 强烈看跌信号
            {
                'ma_signal': -1,   # MA5 < MA20
                'rsi': 35,         # 低 RSI
                'macd_signal': -1, # MACD 看跌
                'expected_range': (0, 30)
            },
            # 中性信号
            {
                'ma_signal': 0,    # MA5 ≈ MA20
                'rsi': 50,         # 中性 RSI
                'macd_signal': 0,  # MACD 中性
                'expected_range': (40, 60)
            }
        ]
        
        for case in test_cases:
            score = analyzer.calculate_comprehensive_score(
                case['ma_signal'],
                case['rsi'],
                case['macd_signal']
            )
            
            min_score, max_score = case['expected_range']
            assert min_score <= score <= max_score, f"Score {score} not in expected range {case['expected_range']}"

    def test_recommendation_generation(self):
        """测试投资建议生成"""
        analyzer = create_analyzer()
        
        # 测试不同评分的建议
        test_scores = [
            (85, '建议买入'),
            (65, '谨慎买入'),
            (45, '持有观望'),
            (25, '建议卖出')
        ]
        
        for score, expected_recommendation in test_scores:
            recommendation = analyzer.generate_recommendation(score)
            assert recommendation == expected_recommendation

    @patch('stock_analyzer.ak.stock_zh_a_hist')
    def test_error_handling_invalid_stock_code(self, mock_ak_hist):
        """测试无效股票代码的错误处理"""
        # 模拟 akshare 抛出异常
        mock_ak_hist.side_effect = Exception("股票代码不存在")
        
        analyzer = create_analyzer()
        
        with pytest.raises(Exception):
            analyzer.generate_analysis_report('INVALID', 'A')

    @patch('stock_analyzer.ak.stock_zh_a_hist')
    def test_empty_data_handling(self, mock_ak_hist):
        """测试空数据处理"""
        # 模拟返回空数据
        mock_ak_hist.return_value = pd.DataFrame()
        
        analyzer = create_analyzer()
        
        with pytest.raises(Exception):
            analyzer.generate_analysis_report('600519', 'A')

    def test_date_range_validation(self):
        """测试日期范围验证"""
        analyzer = create_analyzer()
        
        # 测试有效日期格式
        valid_dates = ['20241001', '20241101']
        for date in valid_dates:
            assert analyzer.validate_date_format(date)
        
        # 测试无效日期格式
        invalid_dates = ['2024-10-01', '20241301', 'invalid']
        for date in invalid_dates:
            assert not analyzer.validate_date_format(date)


class TestTechnicalIndicators:
    """技术指标计算测试"""
    
    def test_moving_average_accuracy(self):
        """测试移动平均线计算准确性"""
        # 使用已知数据验证计算结果
        prices = pd.Series([10, 12, 14, 16, 18, 20, 22, 24, 26, 28])
        
        analyzer = create_analyzer()
        ma5 = analyzer.calculate_ma(prices, 5)
        
        # 手动计算第5个数据点的5日均线
        expected_ma5_at_index_4 = (10 + 12 + 14 + 16 + 18) / 5
        assert abs(ma5.iloc[4] - expected_ma5_at_index_4) < 0.001

    def test_rsi_boundary_conditions(self):
        """测试 RSI 边界条件"""
        analyzer = create_analyzer()
        
        # 测试连续上涨的情况
        rising_prices = pd.Series(range(1, 21))  # 1 到 20
        rsi_rising = analyzer.calculate_rsi(rising_prices, period=14)
        
        # RSI 应该接近 100
        final_rsi = rsi_rising.dropna().iloc[-1]
        assert final_rsi > 80
        
        # 测试连续下跌的情况
        falling_prices = pd.Series(range(20, 0, -1))  # 20 到 1
        rsi_falling = analyzer.calculate_rsi(falling_prices, period=14)
        
        # RSI 应该接近 0
        final_rsi = rsi_falling.dropna().iloc[-1]
        assert final_rsi < 20

    def test_macd_signal_detection(self):
        """测试 MACD 信号检测"""
        analyzer = create_analyzer()
        
        # 创建明确的趋势数据
        uptrend_prices = pd.Series(np.linspace(100, 150, 100))
        macd_line, signal_line, histogram = analyzer.calculate_macd(uptrend_prices)
        
        # 在上升趋势中，MACD 线应该在信号线上方
        valid_data = histogram.dropna()
        if len(valid_data) > 10:
            # 检查最后几个数据点
            recent_histogram = valid_data.tail(5)
            assert recent_histogram.mean() > 0  # 平均值应该为正
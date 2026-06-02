"""
条件选股模块
根据技术面、基本面条件筛选股票
"""
import pandas as pd
import numpy as np
from config.config import Config


class ConditionSelector:
    """条件选股器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
    
    def select_by_ma(self, data: pd.DataFrame, short_window: int = 5, long_window: int = 20) -> list:
        """
        均线选股：多头排列的股票
        :param data: 包含多只股票数据的字典 {stock_code: DataFrame}
        :param short_window: 短期均线周期
        :param long_window: 长期均线周期
        :return: 符合条件的股票列表
        """
        selected_stocks = []
        
        for stock_code, df in data.items():
            if len(df) < long_window:
                continue
            
            # 计算均线
            ma_short = df['close'].rolling(window=short_window).mean()
            ma_long = df['close'].rolling(window=long_window).mean()
            
            # 检查多头排列（短期均线 > 长期均线）
            if ma_short.iloc[-1] > ma_long.iloc[-1]:
                selected_stocks.append({
                    'stock_code': stock_code,
                    'ma_short': ma_short.iloc[-1],
                    'ma_long': ma_long.iloc[-1],
                    'reason': '均线多头排列'
                })
        
        return selected_stocks
    
    def select_by_volume(self, data: pd.DataFrame, volume_ratio: float = 2.0) -> list:
        """
        放量选股：成交量突然放大的股票
        :param data: 包含多只股票数据的字典 {stock_code: DataFrame}
        :param volume_ratio: 放量倍数
        :return: 符合条件的股票列表
        """
        selected_stocks = []
        
        for stock_code, df in data.items():
            if len(df) < 11:  # 需要至少11天的数据
                continue
            
            # 计算成交量均线
            volume_ma = df['volume'].rolling(window=10).mean()
            
            # 检查是否放量（成交量 > 均量 * volume_ratio）
            if df['volume'].iloc[-1] > volume_ma.iloc[-1] * volume_ratio:
                selected_stocks.append({
                    'stock_code': stock_code,
                    'volume': df['volume'].iloc[-1],
                    'volume_ma': volume_ma.iloc[-1],
                    'reason': f'放量{volume_ratio}倍以上'
                })
        
        return selected_stocks
    
    def select_by_rsi(self, data: pd.DataFrame, rsi_period: int = 14, oversold: float = 30, overbought: float = 70) -> list:
        """
        RSI选股：超卖/超买的股票
        :param data: 包含多只股票数据的字典 {stock_code: DataFrame}
        :param rsi_period: RSI周期
        :param oversold: 超卖阈值
        :param overbought: 超买阈值
        :return: 符合条件的股票列表
        """
        selected_stocks = []
        
        for stock_code, df in data.items():
            if len(df) < rsi_period:
                continue
            
            # 计算RSI
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=rsi_period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_period).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            current_rsi = rsi.iloc[-1]
            
            # 超卖或超买
            if current_rsi < oversold:
                selected_stocks.append({
                    'stock_code': stock_code,
                    'rsi': current_rsi,
                    'reason': f'RSI超卖 ({current_rsi:.2f})'
                })
            elif current_rsi > overbought:
                selected_stocks.append({
                    'stock_code': stock_code,
                    'rsi': current_rsi,
                    'reason': f'RSI超买 ({current_rsi:.2f})'
                })
        
        return selected_stocks
    
    def run_selection(self, data: dict) -> dict:
        """
        运行选股
        :param data: 包含多只股票数据的字典 {stock_code: DataFrame}
        :return: 选股结果
        """
        result = {
            'ma_selection': self.select_by_ma(data),
            'volume_selection': self.select_by_volume(data),
            'rsi_selection': self.select_by_rsi(data)
        }
        
        # 合并选股结果
        all_selected = set()
        for key, stocks in result.items():
            for stock in stocks:
                all_selected.add(stock['stock_code'])
        
        result['selected_stocks'] = list(all_selected)
        return result

"""
布林带策略
基于布林带突破信号
"""
import pandas as pd
import numpy as np
from .base_strategy import StrategyBase


class BollStrategy(StrategyBase):
    """
    布林带突破策略
    参数:
        period: 布林带周期 (默认20)
        std_dev: 标准差倍数 (默认2.0)
    """
    
    def __init__(self, config: dict = None):
        config = config or {}
        self.period = config.get('period', 20)
        self.std_dev = config.get('std_dev', 2.0)
        super().__init__(config)
    
    def on_bar(self, data: pd.DataFrame, index: str = None) -> list:
        """
        处理数据，生成布林带交易信号
        :param data: OHLCV DataFrame
        :param index: 当前日期标识
        :return: 信号列表
        """
        signals = []
        if len(data) < self.period + 1:
            return signals
        
        close = data['close']
        date = str(data.index[-1]) if not index else index
        price = close.iloc[-1]
        volume = data['volume'].iloc[-1] if 'volume' in data.columns else 0
        
        # 计算布林带
        sma = close.rolling(window=self.period).mean()
        std = close.rolling(window=self.period).std()
        upper = sma + self.std_dev * std
        lower = sma - self.std_dev * std
        
        cur_upper = upper.iloc[-1]
        cur_lower = lower.iloc[-1]
        cur_sma = sma.iloc[-1]
        
        # 前一天布林带
        prev_upper = upper.iloc[-2]
        prev_lower = lower.iloc[-2]
        prev_price = close.iloc[-2]
        
        # 上轨突破 → 买入（强势）
        if prev_price <= prev_upper and price > cur_upper:
            signals.append({
                'action': 'BUY',
                'stock_code': index if index else '',
                'price': price,
                'date': date,
                'volume': volume,
                'reason': f'布林带上轨突破 {price:.2f} > {cur_upper:.2f}',
                'indicators': {'upper': cur_upper, 'sma': cur_sma, 'lower': cur_lower}
            })
        # 下轨跌破 → 卖出（弱势）
        elif prev_price >= prev_lower and price < cur_lower:
            signals.append({
                'action': 'SELL',
                'stock_code': index if index else '',
                'price': price,
                'date': date,
                'volume': volume,
                'reason': f'布林带下轨跌破 {price:.2f} < {cur_lower:.2f}',
                'indicators': {'upper': cur_upper, 'sma': cur_sma, 'lower': cur_lower}
            })
        # 回到中轨 → 中性
        elif prev_price > cur_sma and price < cur_sma:
            signals.append({
                'action': 'SELL',
                'stock_code': index if index else '',
                'price': price,
                'date': date,
                'volume': volume,
                'reason': f'跌破中轨 {price:.2f} < {cur_sma:.2f}',
                'indicators': {'upper': cur_upper, 'sma': cur_sma, 'lower': cur_lower}
            })
        
        self.signals = signals
        return signals
    
    def get_strategy_info(self) -> dict:
        return {
            'name': 'BollStrategy',
            'type': 'boll',
            'period': self.period,
            'std_dev': self.std_dev,
            'last_signal': self.signals[-1] if self.signals else None
        }

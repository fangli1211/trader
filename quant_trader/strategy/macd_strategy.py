"""
MACD 趋势策略
基于 MACD 金叉/死叉信号
"""
import pandas as pd
import numpy as np
from .base_strategy import StrategyBase


class MACDStrategy(StrategyBase):
    """
    MACD 趋势跟踪策略
    参数:
        fast_period: 快速EMA周期 (默认12)
        slow_period: 慢速EMA周期 (默认26)
        signal_period: DEA周期 (默认9)
        min_periods: 最小数据周期
    """
    
    def __init__(self, config: dict = None):
        config = config or {}
        self.fast_period = config.get('fast_period', 12)
        self.slow_period = config.get('slow_period', 26)
        self.signal_period = config.get('signal_period', 9)
        self.min_periods = config.get('min_periods', self.slow_period + self.signal_period)
        self.prev_dif = None
        self.prev_dea = None
        super().__init__(config)
    
    def on_bar(self, data: pd.DataFrame, index: str = None) -> list:
        """
        处理数据，生成 MACD 交易信号
        :param data: OHLCV DataFrame
        :param index: 当前日期标识
        :return: 信号列表
        """
        signals = []
        if len(data) < self.min_periods:
            return signals
        
        close = data['close']
        
        # 计算 MACD
        ema_fast = close.ewm(span=self.fast_period, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_period, adjust=False).mean()
        dif = ema_fast - ema_slow
        dea = dif.ewm(span=self.signal_period, adjust=False).mean()
        macd = (dif - dea) * 2
        
        # 当前值
        cur_dif = dif.iloc[-1]
        cur_dea = dea.iloc[-1]
        date = str(data.index[-1]) if not index else index
        price = close.iloc[-1]
        volume = data['volume'].iloc[-1] if 'volume' in data.columns else 0
        
        # 金叉: DIF 从下向上穿越 DEA → 买入
        if self.prev_dif is not None and self.prev_dea is not None:
            if self.prev_dif <= self.prev_dea and cur_dif > cur_dea and cur_dif > 0:
                signals.append({
                    'action': 'BUY',
                    'stock_code': index if index else '',
                    'price': price,
                    'date': date,
                    'volume': volume,
                    'reason': f'MACD金叉 DIF={cur_dif:.3f} > DEA={cur_dea:.3f}',
                    'indicators': {'dif': cur_dif, 'dea': cur_dea, 'macd': macd.iloc[-1]}
                })
            # 死叉: DIF 从上向下穿越 DEA → 卖出
            elif self.prev_dif >= self.prev_dea and cur_dif < cur_dea:
                signals.append({
                    'action': 'SELL',
                    'stock_code': index if index else '',
                    'price': price,
                    'date': date,
                    'volume': volume,
                    'reason': f'MACD死叉 DIF={cur_dif:.3f} < DEA={cur_dea:.3f}',
                    'indicators': {'dif': cur_dif, 'dea': cur_dea, 'macd': macd.iloc[-1]}
                })
        
        self.prev_dif = cur_dif
        self.prev_dea = cur_dea
        
        self.signals = signals
        return signals
    
    def get_strategy_info(self) -> dict:
        return {
            'name': 'MACDStrategy',
            'type': 'macd',
            'fast_period': self.fast_period,
            'slow_period': self.slow_period,
            'signal_period': self.signal_period,
            'min_periods': self.min_periods,
            'last_signal': self.signals[-1] if self.signals else None
        }

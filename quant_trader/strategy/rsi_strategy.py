"""
RSI 超买超卖策略
基于 RSI 指标的均值回归
"""
import pandas as pd
import numpy as np
from .base_strategy import StrategyBase


class RSIStrategy(StrategyBase):
    """
    RSI 均值回归策略
    参数:
        period: RSI 计算周期 (默认14)
        oversold: 超卖阈值 (默认30)
        overbought: 超买阈值 (默认70)
    """
    
    def __init__(self, config: dict = None):
        config = config or {}
        self.period = config.get('period', 14)
        self.oversold = config.get('oversold', 30)
        self.overbought = config.get('overbought', 70)
        self.prev_rsi = None
        super().__init__(config)
    
    def on_bar(self, data: pd.DataFrame, index: str = None) -> list:
        """
        处理数据，生成 RSI 交易信号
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
        
        # 计算 RSI
        delta = close.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        cur_rsi = rsi.iloc[-1]
        
        # RSI 从超卖区回升 → 买入
        if self.prev_rsi is not None and self.prev_rsi <= self.oversold and cur_rsi >= self.oversold:
            signals.append({
                'action': 'BUY',
                'stock_code': index if index else '',
                'price': price,
                'date': date,
                'volume': volume,
                'reason': f'RSI超卖回升 RSI={cur_rsi:.1f} >= {self.oversold}',
                'indicators': {'rsi': cur_rsi}
            })
        # RSI 从超买区回落 → 卖出
        elif self.prev_rsi is not None and self.prev_rsi >= self.overbought and cur_rsi <= self.overbought:
            signals.append({
                'action': 'SELL',
                'stock_code': index if index else '',
                'price': price,
                'date': date,
                'volume': volume,
                'reason': f'RSI超买回落 RSI={cur_rsi:.1f} < {self.overbought}',
                'indicators': {'rsi': cur_rsi}
            })
        
        self.prev_rsi = cur_rsi
        self.signals = signals
        return signals
    
    def get_strategy_info(self) -> dict:
        return {
            'name': 'RSIStrategy',
            'type': 'rsi',
            'period': self.period,
            'oversold': self.oversold,
            'overbought': self.overbought,
            'last_signal': self.signals[-1] if self.signals else None
        }

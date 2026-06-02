"""
动量策略
选取过去N日涨幅最大的股票买入
"""
import pandas as pd
from .base_strategy import StrategyBase


class MomentumStrategy(StrategyBase):
    """动量策略"""
    
    def __init__(self, config: dict):
        super().__init__(config)
        self.lookback = config.get('lookback_period', 20)
        self.hold_period = config.get('hold_period', 5)
        self.top_n = config.get('top_n', 10)
        self.tracked_stocks = {}  # 跟踪的股票
    
    def calculate_momentum(self, data: pd.DataFrame) -> float:
        """计算动量"""
        if len(data) < self.lookback:
            return 0.0
        start_price = data['close'].iloc[-self.lookback]
        end_price = data['close'].iloc[-1]
        return (end_price - start_price) / start_price * 100
    
    def on_bar(self, data: pd.DataFrame, index: int) -> list:
        """处理K线"""
        signals = []
        current_price = data['close'].iloc[-1]
        
        # 计算动量
        momentum = self.calculate_momentum(data)
        
        if abs(momentum) > 1.0:  # 动量超过1%才记录
            signal = {
                'action': 'BUY' if momentum > 0 else 'SELL',
                'stock_code': data.name if hasattr(data, 'name') else 'unknown',
                'price': current_price,
                'momentum': round(momentum, 2),
                'reason': f'动量策略: {momentum:.2f}%'
            }
            signals.append(signal)
        
        return signals

"""
均线交叉策略
短期均线上穿长期均线买入，下穿卖出
"""
import pandas as pd
from .base_strategy import StrategyBase


class MACrossStrategy(StrategyBase):
    """均线交叉策略"""
    
    def __init__(self, config: dict):
        super().__init__(config)
        self.short_window = config.get('short_window', 5)
        self.long_window = config.get('long_window', 20)
        self.last_signal = None
    
    def on_bar(self, data: pd.DataFrame) -> list:
        """处理K线数据，生成交易信号"""
        if len(data) < self.long_window:
            return []
        
        # 计算均线
        ma_short = self.get_ma(data, self.short_window)
        ma_long = self.get_ma(data, self.long_window)
        
        # 获取最后两个数据点的均线值
        if len(ma_short) < 2 or len(ma_long) < 2:
            return []
        
        prev_short = ma_short.iloc[-2]
        curr_short = ma_short.iloc[-1]
        prev_long = ma_long.iloc[-2]
        curr_long = ma_long.iloc[-1]
        
        signals = []
        current_date = data.index[-1] if hasattr(data.index, 'date') else None
        
        # 金叉：短期均线上穿长期均线
        if prev_short <= prev_long and curr_short > curr_long:
            signal = {
                'action': 'BUY',
                'stock_code': data.attrs.get('stock_code', 'unknown'),
                'price': data['close'].iloc[-1],
                'date': current_date,
                'reason': f'金叉：MA{self.short_window}上穿MA{self.long_window}'
            }
            signals.append(signal)
            self.last_signal = 'BUY'
        
        # 死叉：短期均线下穿长期均线
        elif prev_short >= prev_long and curr_short < curr_long:
            signal = {
                'action': 'SELL',
                'stock_code': data.attrs.get('stock_code', 'unknown'),
                'price': data['close'].iloc[-1],
                'date': current_date,
                'reason': f'死叉：MA{self.short_window}下穿MA{self.long_window}'
            }
            signals.append(signal)
            self.last_signal = 'SELL'
        
        return signals
    
    def get_strategy_info(self) -> dict:
        """获取策略信息"""
        return {
            'name': self.name,
            'type': 'ma_cross',
            'short_window': self.short_window,
            'long_window': self.long_window,
            'last_signal': self.last_signal
        }

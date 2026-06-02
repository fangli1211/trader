"""
策略基类
所有策略的抽象基类
"""
from abc import ABC, abstractmethod
import pandas as pd
from datetime import datetime


class StrategyBase(ABC):
    """策略基类"""
    
    def __init__(self, config: dict):
        self.config = config
        self.name = self.__class__.__name__
        self.signals = []
        self.positions = {}
    
    def initialize(self):
        """策略初始化"""
        pass
    
    @abstractmethod
    def on_bar(self, data: pd.DataFrame) -> list:
        """
        处理K线数据，生成交易信号
        :param data: 包含OHLCV数据的DataFrame
        :return: 信号列表 [{action, stock_code, price, shares, reason}]
        """
        pass
    
    def get_ma(self, data: pd.DataFrame, period: int) -> pd.Series:
        """计算移动平均线"""
        return data['close'].rolling(window=period).mean()
    
    def get_rsi(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """计算RSI指标"""
        delta = data['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    def get_macd(self, data: pd.DataFrame) -> tuple:
        """计算MACD指标"""
        ema12 = data['close'].ewm(span=12, adjust=False).mean()
        ema26 = data['close'].ewm(span=26, adjust=False).mean()
        dif = ema12 - ema26
        dea = dif.ewm(span=9, adjust=False).mean()
        macd = (dif - dea) * 2
        return dif, dea, macd

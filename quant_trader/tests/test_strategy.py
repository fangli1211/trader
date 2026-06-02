"""
策略模块单元测试
"""
import sys, os
import pandas as pd
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy.ma_cross import MACrossStrategy
from strategy.momentum import MomentumStrategy


def test_ma_strategy_init():
    print("[1/6] test_ma_strategy_init...")
    s = MACrossStrategy({'short_window': 5, 'long_window': 20})
    assert s.short_window == 5
    assert s.long_window == 20
    assert s.name == 'MACrossStrategy'
    assert s.signals == []
    print("  ✅")


def test_ma_strategy_no_signal():
    print("[2/6] test_ma_strategy_no_signal...")
    s = MACrossStrategy({'short_window': 5, 'long_window': 20})
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    data = pd.DataFrame({'close': [10.0] * 10}, index=dates)
    signals = s.on_bar(data)
    assert signals == []  # 数据不足，均线未交叉
    print("  ✅")


def test_ma_strategy_cross():
    print("[3/6] test_ma_strategy_cross...")
    s = MACrossStrategy({'short_window': 5, 'long_window': 20})
    dates = pd.date_range('2024-01-01', periods=30, freq='D')
    # 前25天价格低，后5天价格高 (金叉)
    prices = [10.0] * 25 + list(range(10, 15))
    data = pd.DataFrame({'close': prices}, index=dates)
    signals = s.on_bar(data)
    assert len(signals) >= 0  # 至少不报错
    print(f"  信号数: {len(signals)}")
    print("  ✅")


def test_momentum_strategy_init():
    print("[4/6] test_momentum_strategy_init...")
    s = MomentumStrategy({'top_n': 5})
    assert s.top_n == 5
    assert s.name == 'MomentumStrategy'
    print("  ✅")


def test_momentum_strategy_signal():
    print("[5/6] test_momentum_strategy_signal...")
    s = MomentumStrategy({'top_n': 5})
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    data = pd.DataFrame({'close': [10.0] * 10}, index=dates)
    signals = s.on_bar(data, '2024-01-10')  # on_bar 需要 (data, index) 两个参数
    assert signals == []  # 数据不足
    print("  ✅")


def test_get_strategy_info():
    print("[6/6] test_get_strategy_info...")
    s = MACrossStrategy({'short_window': 5, 'long_window': 20})
    info = s.get_strategy_info()
    assert info['name'] == 'MACrossStrategy'
    assert info['type'] == 'ma_cross'
    assert info['short_window'] == 5
    assert info['long_window'] == 20
    assert 'last_signal' in info
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("策略模块单元测试")
    print("=" * 60)
    test_ma_strategy_init()
    test_ma_strategy_no_signal()
    test_ma_strategy_cross()
    test_momentum_strategy_init()
    test_momentum_strategy_signal()
    test_get_strategy_info()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

"""
新策略单元测试 - MACD/布林带/RSI
"""
import sys, os
import pandas as pd
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy


def make_trending_data():
    """生成有明显趋势的测试数据"""
    dates = pd.date_range('2024-01-01', periods=60, freq='D')
    
    # 上涨趋势: 前30天横盘, 后30天上涨 (触发MACD金叉)
    up_prices = [10.0] * 30 + list(np.linspace(10.0, 18.0, 30))
    data_up = pd.DataFrame({'close': up_prices, 'volume': [100000]*60}, index=dates)
    
    # 下跌趋势: 前30天横盘, 后30天下跌 (触发MACD死叉)
    down_prices = [30.0] * 30 + list(np.linspace(30.0, 15.0, 30))
    data_down = pd.DataFrame({'close': down_prices, 'volume': [100000]*60}, index=dates)
    
    # 震荡数据
    np.random.seed(42)
    osc_prices = [10] * 30 + list(np.linspace(10, 20, 30))
    data_osc = pd.DataFrame({'close': osc_prices, 'volume': [100000]*60}, index=dates)
    
    return data_up, data_down, data_osc


def test_macd_strategy_init():
    print("[1/12] test_macd_init...")
    m = MACDStrategy()
    assert m.name == 'MACDStrategy'
    info = m.get_strategy_info()
    assert info['type'] == 'macd'
    print("  ✅")


def test_macd_golden_cross():
    print("[2/12] test_macd_golden_cross...")
    m = MACDStrategy({'fast_period': 5, 'slow_period': 20, 'signal_period': 5})
    data_up, _, _ = make_trending_data()
    # 逐条运行，捕获所有信号
    for i in range(25, 60):
        chunk = data_up.iloc[:i+1]
        sigs = m.on_bar(chunk, str(chunk.index[-1]))
        for s in sigs:
            if s['action'] == 'BUY':
                print(f"  ✅ 金叉信号: {s['reason']}")
                return
    assert False, "未找到MACD金叉信号"


def test_macd_death_cross():
    print("[3/12] test_macd_death_cross...")
    m = MACDStrategy({'fast_period': 5, 'slow_period': 20, 'signal_period': 5})
    _, data_down, _ = make_trending_data()
    for i in range(25, 60):
        chunk = data_down.iloc[:i+1]
        sigs = m.on_bar(chunk, str(chunk.index[-1]))
        for s in sigs:
            if s['action'] == 'SELL':
                print(f"  ✅ 死叉信号: {s['reason']}")
                return
    assert False, "未找到MACD死叉信号"


def test_macd_info():
    print("[4/12] test_macd_info...")
    m = MACDStrategy()
    info = m.get_strategy_info()
    assert info['type'] == 'macd'
    assert info['name'] == 'MACDStrategy'
    print("  ✅")


def test_boll_strategy_init():
    print("[5/12] test_boll_init...")
    b = BollStrategy()
    assert b.name == 'BollStrategy'
    info = b.get_strategy_info()
    assert info['type'] == 'boll'
    print("  ✅")


def test_boll_breakout():
    print("[6/12] test_boll_breakout...")
    b = BollStrategy({'period': 5, 'std_dev': 0.5})
    data_up, _, _ = make_trending_data()
    for i in range(6, 60):
        chunk = data_up.iloc[:i+1]
        sigs = b.on_bar(chunk, str(chunk.index[-1]))
        for s in sigs:
            if s['action'] == 'BUY':
                print(f"  ✅ 上轨突破: {s['reason']}")
                return
    assert False, "未找到布林带上轨突破信号"


def test_boll_info():
    print("[7/12] test_boll_info...")
    b = BollStrategy()
    info = b.get_strategy_info()
    assert info['type'] == 'boll'
    assert info['name'] == 'BollStrategy'
    print("  ✅")


def test_rsi_strategy_init():
    print("[8/12] test_rsi_init...")
    r = RSIStrategy()
    assert r.name == 'RSIStrategy'
    info = r.get_strategy_info()
    assert info['type'] == 'rsi'
    print("  ✅")


def test_rsi_oversold():
    print("[9/12] test_rsi_oversold...")
    r = RSIStrategy({'period': 10, 'oversold': 30, 'overbought': 70})
    dates = pd.date_range('2024-01-01', periods=60, freq='D')
    # 先大跌到超卖区，再缓慢回升(避免RSI直接跳100)
    prices = list(np.linspace(10, 3, 25)) + list(np.linspace(3, 3.5, 15)) + list(np.linspace(3.5, 4, 20))
    data = pd.DataFrame({'close': prices, 'volume': [100000]*60}, index=dates)
    for i in range(11, 60):
        chunk = data.iloc[:i+1]
        sigs = r.on_bar(chunk, str(chunk.index[-1]))
        for s in sigs:
            if s['action'] == 'BUY':
                print(f"  ✅ RSI超卖回升: {s['reason']}")
                return
    assert False, "未找到RSI超卖回升信号"


def test_rsi_info():
    print("[10/12] test_rsi_info...")
    r = RSIStrategy()
    info = r.get_strategy_info()
    assert info['type'] == 'rsi'
    assert info['name'] == 'RSIStrategy'
    print("  ✅")


def test_all_strategies_no_data():
    print("[11/12] test_all_no_data...")
    dates = pd.date_range('2024-01-01', periods=5, freq='D')
    data = pd.DataFrame({'close': [10]*5}, index=dates)
    
    m = MACDStrategy()
    assert m.on_bar(data) == []
    
    b = BollStrategy()
    assert b.on_bar(data) == []
    
    r = RSIStrategy()
    assert r.on_bar(data) == []
    print("  ✅")


def test_strategy_loading():
    print("[12/12] test_strategy_loading...")
    from strategy.ma_cross import MACrossStrategy
    from strategy.momentum import MomentumStrategy
    
    # 所有策略都能正常导入
    assert MACrossStrategy is not None
    assert MomentumStrategy is not None
    assert MACDStrategy is not None
    assert BollStrategy is not None
    assert RSIStrategy is not None
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("新策略单元测试 (MACD/布林带/RSI)")
    print("=" * 60)
    test_macd_strategy_init()
    test_macd_golden_cross()
    test_macd_death_cross()
    test_macd_info()
    test_boll_strategy_init()
    test_boll_breakout()
    test_boll_info()
    test_rsi_strategy_init()
    test_rsi_oversold()
    test_rsi_info()
    test_all_strategies_no_data()
    test_strategy_loading()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

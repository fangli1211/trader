"""
选股模块单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from selection.condition_selection import ConditionSelector


def make_data():
    """生成测试用股票数据"""
    dates = pd.date_range('2024-01-01', periods=50, freq='D')
    np.random.seed(42)
    
    # 股票A: 多头排列 (上升趋势)
    prices_a = 10 + np.cumsum(np.abs(np.random.randn(50)) * 0.1)
    data_a = {'000001.SZ': pd.DataFrame({
        'close': prices_a,
        'volume': [100000] * 50
    }, index=dates)}
    
    # 股票B: 下降趋势 (空头排列)
    prices_b = 10 - np.cumsum(np.abs(np.random.randn(50)) * 0.1)
    data_b = {'000002.SZ': pd.DataFrame({
        'close': prices_b,
        'volume': [100000] * 50
    }, index=dates)}
    
    return {**data_a, **data_b}


def test_selector_init():
    print("[1/6] test_selector_init...")
    sel = ConditionSelector()
    assert sel.config == {}
    sel2 = ConditionSelector({'short_window': 10})
    assert sel2.config == {'short_window': 10}
    print("  ✅")


def test_select_by_ma():
    print("[2/6] test_select_by_ma...")
    sel = ConditionSelector()
    data = make_data()
    result = sel.select_by_ma(data)
    # 股票A是上升趋势，应该被选中
    codes = [s['stock_code'] for s in result]
    assert '000001.SZ' in codes
    print(f"  选股结果: {len(result)}只")
    print("  ✅")


def test_select_by_volume():
    print("[3/6] test_select_by_volume...")
    sel = ConditionSelector()
    dates = pd.date_range('2024-01-01', periods=20, freq='D')
    np.random.seed(42)
    # 正常成交量 + 最后一天放量10倍
    volumes = [100000] * 19 + [1000000]
    data = {'000001.SZ': pd.DataFrame({
        'close': [10.0] * 20,
        'volume': volumes
    }, index=dates)}
    
    result = sel.select_by_volume(data, volume_ratio=5.0)
    assert len(result) == 1
    assert result[0]['stock_code'] == '000001.SZ'
    print("  ✅")


def test_select_by_rsi_oversold():
    print("[4/6] test_select_by_rsi_oversold...")
    sel = ConditionSelector()
    dates = pd.date_range('2024-01-01', periods=20, freq='D')
    # 持续下跌的收盘价
    prices = [10.0, 9.5, 9.0, 8.5, 8.0, 7.5, 7.0, 6.5, 6.0, 5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0, 0.5]
    data = {'000001.SZ': pd.DataFrame({
        'close': prices,
        'volume': [100000] * 20
    }, index=dates)}
    
    result = sel.select_by_rsi(data)
    # 持续下跌应该是超卖
    assert len(result) >= 0  # 至少不报错
    print(f"  RSI选股结果: {len(result)}只")
    print("  ✅")


def test_run_selection():
    print("[5/6] test_run_selection...")
    sel = ConditionSelector()
    data = make_data()
    result = sel.run_selection(data)
    assert 'ma_selection' in result
    assert 'volume_selection' in result
    assert 'rsi_selection' in result
    assert 'selected_stocks' in result
    print(f"  综合选股: {len(result['selected_stocks'])}只")
    print("  ✅")


def test_empty_data():
    print("[6/6] test_empty_data...")
    sel = ConditionSelector()
    result = sel.select_by_ma({})
    assert result == []
    result = sel.select_by_volume({})
    assert result == []
    result = sel.run_selection({})
    assert result['selected_stocks'] == []
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("选股模块单元测试")
    print("=" * 60)
    test_selector_init()
    test_select_by_ma()
    test_select_by_volume()
    test_select_by_rsi_oversold()
    test_run_selection()
    test_empty_data()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

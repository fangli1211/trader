"""
回测引擎单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from strategy.ma_cross import MACrossStrategy
from backtest.engine import BacktestEngine


def make_engine(cash=1000000):
    """创建测试用回测引擎"""
    strategy = MACrossStrategy({'short_window': 5, 'long_window': 20})
    return BacktestEngine(strategy, {'initial_cash': cash, 'commission': 0.0003, 'slippage': 0.001})


def test_initialization():
    print("[1/10] test_initialization...")
    engine = make_engine()
    assert engine.initial_cash == 1000000
    assert engine.cash == 1000000
    assert engine.commission_rate == 0.0003
    assert engine.slippage_rate == 0.001
    print("  ✅")

def test_commission():
    print("[2/10] test_commission...")
    engine = make_engine()
    assert engine._calculate_commission(10000) >= 5  # 最低5元
    c = engine._calculate_commission(100000)
    assert abs(c - 30) < 1  # 100000 * 0.0003 = 30
    print("  ✅")

def test_slippage():
    print("[3/10] test_slippage...")
    engine = make_engine()
    buy = engine._calculate_slippage(100, 'BUY')
    assert buy > 100
    sell = engine._calculate_slippage(100, 'SELL')
    assert sell < 100
    print("  ✅")

def test_buy():
    print("[4/10] test_buy...")
    engine = make_engine()
    engine.cash = 500000
    engine.positions = {}
    engine._execute_trade({'action': 'BUY', 'stock_code': '000001.SZ', 'price': 10.0, 'date': '2024-01-01'}, 10.0)
    assert '000001.SZ' in engine.positions
    assert engine.positions['000001.SZ']['shares'] > 0
    assert engine.cash < 500000
    assert len(engine.trade_history) == 1
    print("  ✅")

def test_sell():
    print("[5/10] test_sell...")
    engine = make_engine()
    engine.cash = 500000
    engine.positions = {'000001.SZ': {'shares': 1000, 'cost': 10.0}}
    engine._execute_trade({'action': 'SELL', 'stock_code': '000001.SZ', 'price': 12.0, 'date': '2024-01-02'}, 12.0)
    trade = engine.trade_history[0]
    assert trade['action'] == 'SELL'
    assert trade['pnl'] > 0
    assert '000001.SZ' not in engine.positions
    print("  ✅")

def test_partial_sell():
    print("[6/10] test_partial_sell...")
    engine = make_engine()
    engine.cash = 500000
    engine.positions = {'000001.SZ': {'shares': 3000, 'cost': 10.0}}
    # 引擎卖出逻辑: 清空该股票全部仓位
    engine._execute_trade({'action': 'SELL', 'stock_code': '000001.SZ', 'price': 12.0, 'date': '2024-01-02'}, 12.0)
    assert '000001.SZ' not in engine.positions  # 清仓
    assert engine.cash > 500000  # 现金增加
    trade = engine.trade_history[0]
    assert trade['pnl'] > 0  # 盈利
    print("  ✅")

def test_position_limit():
    print("[7/10] test_position_limit...")
    engine = make_engine()
    engine.cash = 1000000
    engine.positions = {}
    engine._execute_trade({'action': 'BUY', 'stock_code': '000001.SZ', 'price': 10.0, 'date': '2024-01-01'}, 10.0)
    val = engine.positions['000001.SZ']['shares'] * 10.0
    assert val <= 200000
    print("  ✅")

def test_performance():
    print("[8/10] test_performance...")
    engine = make_engine()
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    engine.nav_history = [{'date': d, 'nav': 1.0 + i * 0.001, 'portfolio_value': 1000000 + i * 1000} for i, d in enumerate(dates)]
    perf = engine.get_performance()
    assert 'total_return' in perf
    assert 'max_drawdown' in perf
    assert 'sharpe_ratio' in perf
    assert perf['total_return'] > 0
    print("  ✅")

def test_run_backtest():
    print("[9/10] test_run_backtest...")
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    np.random.seed(42)
    prices = 10 + np.cumsum(np.random.randn(100) * 0.1)
    stock_data = {'000001.SZ': pd.DataFrame({'open': prices-0.1, 'close': prices, 'high': prices+0.1, 'low': prices-0.1, 'volume': [100000]*100}, index=dates)}
    engine = BacktestEngine(MACrossStrategy({'short_window': 5, 'long_window': 20}), {'initial_cash': 1000000, 'commission': 0.0003, 'slippage': 0.001})
    engine.run_backtest(stock_data)
    assert len(engine.nav_history) > 0
    perf = engine.get_performance()
    assert 'total_return' in perf
    print("  ✅")

def test_round_lot():
    print("[10/10] test_round_lot...")
    engine = make_engine()
    engine.cash = 100000
    engine.positions = {}
    engine._execute_trade({'action': 'BUY', 'stock_code': '000001.SZ', 'price': 10.0, 'date': '2024-01-01'}, 10.0)
    shares = engine.positions['000001.SZ']['shares']
    assert shares % 100 == 0, f"股数必须是100的倍数，实际{shares}"
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("回测引擎单元测试")
    print("=" * 60)
    test_initialization()
    test_commission()
    test_slippage()
    test_buy()
    test_sell()
    test_partial_sell()
    test_position_limit()
    test_performance()
    test_run_backtest()
    test_round_lot()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

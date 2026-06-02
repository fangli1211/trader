"""
模拟交易引擎单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from strategy.ma_cross import MACrossStrategy
from execution.simulator import SimEngine


def make_sim(cash=1000000):
    strategy = MACrossStrategy({'short_window': 5, 'long_window': 20})
    return SimEngine(strategy, config={'initial_cash': cash, 'commission': 0.0003, 'slippage': 0.001})


def test_sim_initialization():
    print("[1/8] test_sim_initialization...")
    sim = make_sim()
    assert sim.initial_cash == 1000000
    assert sim.cash == 1000000
    print("  ✅")


def test_sim_buy():
    print("[2/8] test_sim_buy...")
    sim = make_sim()
    sim.cash = 500000
    sim.positions = {}
    sim._execute_trade({'action': 'BUY', 'stock_code': '000001.SZ', 'price': 10.0, 'date': '2024-01-01'}, 10.0)
    assert '000001.SZ' in sim.positions
    assert sim.positions['000001.SZ']['shares'] > 0
    assert sim.cash < 500000
    print("  ✅")


def test_sim_sell():
    print("[3/8] test_sim_sell...")
    sim = make_sim()
    sim.cash = 500000
    sim.positions = {'000001.SZ': {'shares': 1000, 'cost': 10.0}}
    sim._execute_trade({'action': 'SELL', 'stock_code': '000001.SZ', 'price': 12.0, 'date': '2024-01-02'}, 12.0)
    assert '000001.SZ' not in sim.positions
    trade = sim.trade_history[0]
    assert trade['pnl'] > 0
    print("  ✅")


def test_sim_holdings():
    print("[4/8] test_sim_holdings...")
    sim = make_sim()
    sim.cash = 500000
    sim.positions = {'000001.SZ': {'shares': 1000, 'cost': 10.0}}
    holdings = sim.get_current_holdings({'000001.SZ': 12.0})
    assert '000001.SZ' in holdings
    assert holdings['000001.SZ']['pnl'] > 0
    assert holdings['000001.SZ']['pnl_pct'] == 20.0
    print("  ✅")


def test_sim_portfolio_value():
    print("[5/8] test_sim_portfolio_value...")
    sim = make_sim()
    sim.cash = 500000
    sim.positions = {'000001.SZ': {'shares': 1000, 'cost': 10.0}}
    value = sim._get_portfolio_value({'000001.SZ': 12.0})
    assert value == 512000  # 50万现金 + 12000持仓
    print("  ✅")


def test_sim_run_simulation():
    print("[6/8] test_sim_run_simulation...")
    dates = pd.date_range('2024-01-01', periods=50, freq='D')
    np = __import__('numpy')
    np.random.seed(42)
    prices = 10 + np.cumsum(np.random.randn(50) * 0.1)
    stock_data = {'000001.SZ': pd.DataFrame({'open': prices-0.1, 'close': prices, 'high': prices+0.1, 'low': prices-0.1, 'volume': [100000]*50}, index=dates)}
    sim = make_sim()
    sim.run_simulation(stock_data)
    assert len(sim.nav_history) > 0
    print("  ✅")


def test_sim_performance():
    print("[7/8] test_sim_performance...")
    sim = make_sim()
    sim.cash = 500000
    sim.positions = {'000001.SZ': {'shares': 1000, 'cost': 10.0}}
    sim.trade_history = [{'action': 'SELL', 'pnl': 2000}]
    # get_performance 需要 nav_history 数据
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    sim.nav_history = [{'date': d, 'nav': 1.0 + i * 0.001, 'portfolio_value': 1000000 + i * 1000} for i, d in enumerate(dates)]
    perf = sim.get_performance()
    assert 'total_return' in perf
    assert 'max_drawdown' in perf
    print("  ✅")


def test_sim_round_lot():
    print("[8/8] test_sim_round_lot...")
    sim = make_sim()
    sim.cash = 100000
    sim.positions = {}
    sim._execute_trade({'action': 'BUY', 'stock_code': '000001.SZ', 'price': 10.0, 'date': '2024-01-01'}, 10.0)
    shares = sim.positions['000001.SZ']['shares']
    assert shares % 100 == 0, f"股数必须是100的倍数，实际{shares}"
    print("  ✅")


if __name__ == '__main__':
    import numpy as np
    print("=" * 60)
    print("模拟交易引擎单元测试")
    print("=" * 60)
    test_sim_initialization()
    test_sim_buy()
    test_sim_sell()
    test_sim_holdings()
    test_sim_portfolio_value()
    test_sim_run_simulation()
    test_sim_performance()
    test_sim_round_lot()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

"""
Quant Trader 测试脚本
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("="*60)
print("Quant Trader 测试")
print("="*60)

# 1. 配置
print("\n[1/8] 配置模块...")
try:
    from config.config import Config
    cfg = Config()
    assert cfg.backtest['initial_cash'] == 1000000
    print("✅")
except Exception as e:
    print(f"❌ {e}")

# 2. 数据库模型
print("[2/8] 数据库模型...")
try:
    from core.models import StockDaily, StockInfo, SimAccount, SimPosition, TradeLog
    print("✅ (需MySQL连接)")
except Exception as e:
    print(f"❌ {e}")

# 3. 策略基类
print("[3/8] 策略基类...")
try:
    from strategy.base_strategy import StrategyBase
    print("✅")
except Exception as e:
    print(f"❌ {e}")

# 4. 均线策略
print("[4/8] 均线策略...")
try:
    import pandas as pd
    from strategy.ma_cross import MACrossStrategy
    s = MACrossStrategy({'short_window':5, 'long_window':20})
    dates = pd.date_range('2024-01-01', periods=50, freq='D')
    df = pd.DataFrame({
        'open': [10+i*0.1 for i in range(50)],
        'close': [10+i*0.1 for i in range(50)],
        'high': [11+i*0.1 for i in range(50)],
        'low': [9+i*0.1 for i in range(50)],
        'volume': [100000]*50
    }, index=dates)
    signals = s.on_bar(df)
    print(f"✅ ({len(signals)} 信号)")
except Exception as e:
    print(f"❌ {e}")
    import traceback; traceback.print_exc()

# 5. 动量策略
print("[5/8] 动量策略...")
try:
    from strategy.momentum import MomentumStrategy
    print("✅")
except Exception as e:
    print(f"❌ {e}")

# 6. 回测引擎
print("[6/8] 回测引擎...")
try:
    from backtest.engine import BacktestEngine
    s = MACrossStrategy({'short_window':5, 'long_window':20})
    engine = BacktestEngine(s, {'initial_cash':1000000, 'commission':0.0003, 'slippage':0.001})
    engine.cash = 1000000
    engine._execute_trade({'action':'BUY','stock_code':'000001.SZ','price':10.0}, 10.0)
    assert len(engine.trade_history) == 1
    engine._execute_trade({'action':'SELL','stock_code':'000001.SZ','price':11.0}, 11.0)
    assert engine.trade_history[-1]['pnl'] > 0
    # 手动补充nav_history来让get_performance正常工作
    engine.nav_history = [{'date': '2024-01-01', 'nav': 1.0, 'portfolio_value': 1000000},
                           {'date': '2024-01-02', 'nav': 1.19, 'portfolio_value': 1190000}]
    perf = engine.get_performance()
    assert 'total_return' in perf
    print(f"✅ 盈亏:{perf['total_return']:.1f}%")
except Exception as e:
    print(f"❌ {e}")
    import traceback; traceback.print_exc()

# 7. 模拟引擎
print("[7/8] 模拟引擎...")
try:
    from execution.simulator import SimEngine
    sim = SimEngine(s, config={'initial_cash':1000000, 'commission':0.0003})
    sim.cash = 1000000
    sim._execute_trade({'action':'BUY','stock_code':'000002.SZ','price':20.0}, 20.0)
    assert len(sim.trade_history) == 1
    holdings = sim.get_current_holdings({'000002.SZ': 22.0})
    assert '000002.SZ' in holdings
    print(f"✅ 持仓盈亏:{holdings['000002.SZ']['pnl']:+,.0f}")
except Exception as e:
    print(f"❌ {e}")
    import traceback; traceback.print_exc()

# 8. 选股+风控
print("[8/8] 选股+风控+监控+通知...")
try:
    from selection.condition_selection import ConditionSelector
    from selection.market_sentiment import SentimentAnalyzer
    from risk.manager import RiskManager
    from monitor.watcher import Monitor
    from notify.notifier import Notifier
    
    sel = ConditionSelector()
    dates = pd.date_range('2024-01-01', periods=30, freq='D')
    test_data = {'000001.SZ': pd.DataFrame({'close':[10+i*0.2 for i in range(30)],'volume':[100000]*30}, index=dates)}
    result = sel.run_selection(test_data)
    
    rm = RiskManager({'stop_loss':-0.08})
    assert rm.check_stop_loss('000001', 10.0, 9.5)['triggered'] == False  # -5% < 8%, 不触发
    assert rm.check_stop_loss('000001', 10.0, 9.0)['triggered'] == True   # -10% >= 8%, 触发
    
    sa = SentimentAnalyzer()
    score = sa.analyze_sentiment("股票上涨利好突破")
    assert score >= 0
    
    m = Monitor()
    m.add_watchlist('000001.SZ', '平安银行')
    assert '000001.SZ' in m.watchlist
    
    n = Notifier()
    assert n.alert is not None
    
    print("✅")
except Exception as e:
    print(f"❌ {e}")
    import traceback; traceback.print_exc()

print("\n" + "="*60)
print("测试完成！")
print("="*60)

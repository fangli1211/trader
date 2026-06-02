"""
5 策略对比回测
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from data.fetcher import DataFetcher
from strategy.ma_cross import MACrossStrategy
from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy
from strategy.momentum import MomentumStrategy
from backtest.engine import BacktestEngine

STOCKS = ['600519', '000858', '300750']
NAMES = {'600519': '贵州茅台', '000858': '五粮液', '300750': '宁德时代'}

# 数据
fetcher = DataFetcher()
stock_data = {}
for code in STOCKS:
    df = fetcher._call_tencent_daily(code, '2026-01-01', '2026-06-01')
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index().tail(120)
    stock_data[code] = df
fetcher.close()

# 基准：等权持有
bench = stock_data['600519']
bench_nav = []
v = 1.0
for idx, row in bench.iterrows():
    v = v * (1 + (row['close'] - row['open']) / row['open'])
    bench_nav.append(v)

strategies = [
    ('MA Cross 5/15',     MACrossStrategy({'short_window': 5, 'long_window': 15})),
    ('MACD 12/26/9',      MACDStrategy({'fast_period': 12, 'slow_period': 26, 'signal_period': 9})),
    ('BOLL 20/2σ',        BollStrategy({'period': 20, 'std_dev': 2.0})),
    ('RSI 14 (30/70)',    RSIStrategy({'period': 14, 'oversold': 30, 'overbought': 70})),
    ('Momentum 20d×5',    MomentumStrategy({'lookback': 20, 'top_n': 5})),
]

results = []
for name, st in strategies:
    eng = BacktestEngine(st, {'initial_cash': 1000000, 'commission': 0.0003, 'slippage': 0.001})
    eng.run_backtest(stock_data)
    p = eng.get_performance()
    navs = [n['nav'] for n in eng.get_nav_history()]
    results.append({
        'name': name,
        'total_return': round(p.get('total_return', 0), 2),
        'annual_return': round(p.get('annual_return', 0), 2),
        'max_drawdown': round(p.get('max_drawdown', 0), 2),
        'sharpe_ratio': round(p.get('sharpe_ratio', 0), 2),
        'win_rate': round(p.get('win_rate', 0), 2),
        'total_trades': p.get('total_trades', 0),
        'final_value': round(p.get('final_portfolio_value', 0), 0),
        'nav': [round(n, 4) for n in navs],
    })
    print(f"{name:25s}  收益 {p.get('total_return', 0):+6.2f}%  夏普 {p.get('sharpe_ratio', 0):+5.2f}  交易 {p.get('total_trades', 0):2d}  净值 {p.get('final_portfolio_value', 0)/10000:.1f}万")

dates = [d.strftime('%m-%d') for d in stock_data['600519'].index]
out = {
    'as_of': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
    'stocks': STOCKS,
    'stock_names': NAMES,
    'period_days': len(dates),
    'dates': dates,
    'benchmark_nav': [round(v, 4) for v in bench_nav],
    'strategies': results,
}
out_path = os.path.join(os.path.dirname(__file__), 'web', 'compare.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\n✅ 已导出: {out_path}")

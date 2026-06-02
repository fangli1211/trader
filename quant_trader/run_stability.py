"""
策略稳定性测试
- 12 只代表性股票（跨行业）
- 3 个时间窗（2024-11~2025-04 / 2025-05~2025-10 / 2025-11~2026-04）
- 5 个策略各跑一遍
- 输出：策略在不同时间窗的稳定性矩阵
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

# 12 只跨行业代表
STOCKS = [
    ('600519', '贵州茅台', '白酒'),
    ('000858', '五粮液',   '白酒'),
    ('300750', '宁德时代', '新能源'),
    ('002594', '比亚迪',   '新能源车'),
    ('601318', '中国平安', '保险'),
    ('600036', '招商银行', '银行'),
    ('000333', '美的集团', '家电'),
    ('600276', '恒瑞医药', '医药'),
    ('000063', '中兴通讯', '通信'),
    ('002415', '海康威视', '电子'),
    ('600030', '中信证券', '券商'),
    ('601012', '隆基绿能', '光伏'),
]
NAMES = {c: n for c, n, _ in STOCKS}

# 1. 拉数据
print("=== 拉 12 只票 1.5 年日线 ===")
fetcher = DataFetcher()
stock_data = {}
for code, name, _ in STOCKS:
    df = fetcher._call_tencent_daily(code, '2024-01-01', '2026-06-01')
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index()
    stock_data[code] = df
    print(f"  {code} {name}: {len(df)} 行")
fetcher.close()

# 2. 定义时间窗
windows = [
    ('W1: 2024-11 ~ 2025-04', '2024-11-01', '2025-04-30'),
    ('W2: 2025-05 ~ 2025-10', '2025-05-01', '2025-10-31'),
    ('W3: 2025-11 ~ 2026-04', '2025-11-01', '2026-04-30'),
    ('W:  2024-11 ~ 2026-06 (全量)', '2024-11-01', '2026-06-30'),
]

STRATEGIES = [
    ('MA Cross',     MACrossStrategy({'short_window': 5, 'long_window': 15})),
    ('MACD',         MACDStrategy({'fast_period': 12, 'slow_period': 26, 'signal_period': 9})),
    ('BOLL',         BollStrategy({'period': 20, 'std_dev': 2.0})),
    ('RSI',          RSIStrategy({'period': 14, 'oversold': 30, 'overbought': 70})),
    ('Momentum',     MomentumStrategy({'lookback': 20, 'top_n': 5})),
]

# 3. 跑回测
results = {}  # {window_name: {strategy_name: perf}}
nav_data = {}  # {window_name: {strategy_name: nav_list}}

for wname, start, end in windows:
    print(f"\n=== {wname} ===")
    results[wname] = {}
    nav_data[wname] = {}
    # 切分数据
    sub = {}
    for code, df in stock_data.items():
        s = df[(df.index >= start) & (df.index <= end)]
        if len(s) >= 30:
            sub[code] = s
    if not sub:
        print(f"  无数据，跳过")
        continue
    print(f"  标的: {len(sub)} 只, 时间: {sub[list(sub.keys())[0]].index[0].date()} ~ {sub[list(sub.keys())[0]].index[-1].date()}")

    for sname, st in STRATEGIES:
        eng = BacktestEngine(st, {'initial_cash': 1000000, 'commission': 0.0003, 'slippage': 0.001})
        eng.run_backtest(sub)
        p = eng.get_performance()
        results[wname][sname] = {
            'total_return': round(p.get('total_return', 0), 2),
            'annual_return': round(p.get('annual_return', 0), 2),
            'max_drawdown': round(p.get('max_drawdown', 0), 2),
            'sharpe_ratio': round(p.get('sharpe_ratio', 0), 2),
            'win_rate': round(p.get('win_rate', 0), 2),
            'total_trades': p.get('total_trades', 0),
            'final_value': round(p.get('final_portfolio_value', 0), 0),
        }
        nav_data[wname][sname] = [round(n['nav'], 4) for n in eng.get_nav_history()]
        r = results[wname][sname]
        print(f"  {sname:10s}  收益 {r['total_return']:+6.2f}%  夏普 {r['sharpe_ratio']:+5.2f}  交易 {r['total_trades']:2d}")

# 4. 计算稳定性指标（每个策略在多窗口上的标准差）
print("\n=== 策略稳定性（标准差越小越稳定）===")
stability = {}
for sname, _ in STRATEGIES:
    returns = []
    sharpes = []
    for wname, _, _ in windows:
        if sname in results[wname]:
            returns.append(results[wname][sname]['total_return'])
            sharpes.append(results[wname][sname]['sharpe_ratio'])
    if returns:
        stability[sname] = {
            'avg_return': round(sum(returns)/len(returns), 2),
            'return_std': round(pd.Series(returns).std(), 2),
            'avg_sharpe': round(sum(sharpes)/len(sharpes), 2),
            'sharpe_std': round(pd.Series(sharpes).std(), 2),
            'positive_windows': sum(1 for r in returns if r > 0),
            'total_windows': len(returns),
        }
        s = stability[sname]
        print(f"  {sname:10s}  均收益 {s['avg_return']:+6.2f}%  收益标准差 {s['return_std']:5.2f}  均夏普 {s['avg_sharpe']:+5.2f}  正收益窗口 {s['positive_windows']}/{s['total_windows']}")

# 5. 输出
out = {
    'as_of': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
    'stocks': [{'code': c, 'name': n, 'sector': s} for c, n, s in STOCKS],
    'windows': [w[0] for w in windows],
    'results': results,
    'nav_data': nav_data,
    'stability': stability,
}
out_path = os.path.join(os.path.dirname(__file__), 'web', 'stability.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\n✅ 已存: {out_path}")

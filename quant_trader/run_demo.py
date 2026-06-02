"""
Demo 脚本：拉真实数据 → 跑均线策略回测 → 导出 dashboard 数据
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from data.fetcher import DataFetcher
from strategy.ma_cross import MACrossStrategy
from backtest.engine import BacktestEngine

STOCKS = ['600519', '000858', '300750']
NAMES = {'600519': '贵州茅台', '000858': '五粮液', '300750': '宁德时代'}

# 1. 拉数据
print("=== 拉数据 ===")
fetcher = DataFetcher()
stock_data = {}
for code in STOCKS:
    df = fetcher._call_tencent_daily(code, '2026-01-01', '2026-06-01')
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index()
    # 只取最近 60 个交易日
    df = df.tail(120)
    stock_data[code] = df
    print(f"  {code} {NAMES[code]}: {len(df)} rows, {df.index[0].date()} ~ {df.index[-1].date()}")
fetcher.close()

# 2. 跑回测
print("\n=== 跑回测 ===")
strategy = MACrossStrategy({'short_window': 5, 'long_window': 15})
engine = BacktestEngine(strategy, {
    'initial_cash': 1000000,
    'commission': 0.0003,
    'slippage': 0.001,
})
engine.run_backtest(stock_data)

# 3. 拿结果
perf = engine.get_performance()
nav_hist = engine.get_nav_history()
trades = engine.get_trade_history()
positions = engine.positions

print("\n=== 绩效 ===")
for k, v in perf.items():
    if isinstance(v, float):
        print(f"  {k}: {v:.4f}")
    else:
        print(f"  {k}: {v}")

print(f"\n=== 最终持仓 ===")
print(json.dumps(positions, ensure_ascii=False, indent=2, default=str))

# 4. 导出 JSON 给 dashboard 用
# 把 nav_history 转成日期+净值列表
nav_series = [(n['date'].strftime('%Y-%m-%d'), round(n['nav'], 4), round(n['portfolio_value'], 0)) for n in nav_hist]

# 构造 dashboard 数据
dashboard_data = {
    'as_of': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
    'stocks': STOCKS,
    'stock_names': NAMES,
    'initial_cash': 1000000,
    'performance': {
        'final_value': round(perf.get('final_portfolio_value', 0), 0),
        'total_return': round(perf.get('total_return', 0), 2),
        'annual_return': round(perf.get('annual_return', 0), 2),
        'max_drawdown': round(perf.get('max_drawdown', 0), 2),
        'sharpe_ratio': round(perf.get('sharpe_ratio', 0), 2),
        'win_rate': round(perf.get('win_rate', 0), 2),
        'total_trades': perf.get('total_trades', 0),
    },
    'nav_series': nav_series,
    'positions': {code: {
        'shares': pos['shares'],
        'cost': round(pos['cost'], 2),
        'name': NAMES.get(code, code),
    } for code, pos in positions.items()},
    'trades': [{
        'date': t.get('date', '').strftime('%Y-%m-%d') if hasattr(t.get('date'), 'strftime') else str(t.get('date', '')),
        'action': t['action'],
        'code': t['stock_code'],
        'name': NAMES.get(t['stock_code'], t['stock_code']),
        'price': round(t['price'], 2),
        'shares': t['shares'],
        'pnl': round(t.get('pnl', 0), 0),
    } for t in trades],
}

out_path = os.path.join(os.path.dirname(__file__), 'web', 'data.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(dashboard_data, f, ensure_ascii=False, indent=2)
print(f"\n✅ 数据已导出: {out_path}")
print(f"   净值点数: {len(nav_series)}, 交易笔数: {len(trades)}, 持仓: {len(positions)}")

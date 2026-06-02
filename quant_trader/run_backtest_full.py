"""
详细回测报告数据导出：交易明细 + 每日持仓 + 标的 K 线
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
fetcher = DataFetcher()
stock_data = {}
kline_data = {}  # {code: [{date, open, close, high, low, volume}, ...]}
for code in STOCKS:
    df = fetcher._call_tencent_daily(code, '2026-01-01', '2026-06-01')
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index().tail(120)
    stock_data[code] = df
    kline_data[code] = [{
        'date': idx.strftime('%Y-%m-%d'),
        'open': round(float(r['open']), 2),
        'close': round(float(r['close']), 2),
        'high': round(float(r['high']), 2),
        'low': round(float(r['low']), 2),
        'volume': float(r['volume']),
    } for idx, r in df.iterrows()]
fetcher.close()

# 2. 跑回测
strategy = MACrossStrategy({'short_window': 5, 'long_window': 15})
engine = BacktestEngine(strategy, {'initial_cash': 1000000, 'commission': 0.0003, 'slippage': 0.001})
engine.run_backtest(stock_data, list(stock_data.values())[0])  # 用 600519 当基准

# 3. 提取明细
trades = engine.get_trade_history()
trade_records = []
for t in trades:
    d = t.get('date')
    trade_records.append({
        'date': d.strftime('%Y-%m-%d') if hasattr(d, 'strftime') else str(d),
        'action': t['action'],
        'code': t['stock_code'],
        'name': NAMES.get(t['stock_code'], t['stock_code']),
        'price': round(t['price'], 2),
        'shares': t['shares'],
        'amount': round(t['amount'], 0),
        'pnl': round(t.get('pnl', 0), 0),
        'pnl_pct': round(t.get('pnl_pct', 0), 2),
        'reason': t.get('reason', ''),
    })

# 4. 净值序列
nav_series = [(n['date'].strftime('%Y-%m-%d'), round(n['nav'], 4), round(n['portfolio_value'], 0))
              for n in engine.get_nav_history()]

# 5. 月度收益
nav_df = pd.DataFrame(nav_series, columns=['date', 'nav', 'value'])
nav_df['date'] = pd.to_datetime(nav_df['date'])
nav_df['month'] = nav_df['date'].dt.strftime('%Y-%m')
monthly = nav_df.groupby('month').agg(start=('value', 'first'), end=('value', 'last'))
monthly['ret'] = ((monthly['end'] / monthly['start']) - 1) * 100
monthly_records = [{'month': m, 'return_pct': round(r, 2)} for m, r in monthly['ret'].items()]

# 6. 绩效
perf = engine.get_performance()

# 7. 基准（用 600519 走势代理）
bench = kline_data['600519']
bench_nav = []
v = 1.0
for k in bench:
    v = v * (1 + (k['close'] - k['open']) / k['open'])
    bench_nav.append(round(v, 4))

# 8. 输出
out = {
    'as_of': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
    'strategy': 'MA Cross (5/15)',
    'stocks': STOCKS,
    'stock_names': NAMES,
    'period': {
        'start': kline_data['600519'][0]['date'],
        'end': kline_data['600519'][-1]['date'],
        'days': len(kline_data['600519']),
    },
    'initial_cash': 1000000,
    'performance': {
        'final_value': round(perf.get('final_portfolio_value', 0), 0),
        'total_return': round(perf.get('total_return', 0), 2),
        'annual_return': round(perf.get('annual_return', 0), 2),
        'max_drawdown': round(perf.get('max_drawdown', 0), 2),
        'sharpe_ratio': round(perf.get('sharpe_ratio', 0), 2),
        'win_rate': round(perf.get('win_rate', 0), 2),
        'total_trades': perf.get('total_trades', 0),
        'sell_trades': sum(1 for t in trades if t['action']=='SELL'),
    },
    'nav_series': nav_series,
    'benchmark_nav': bench_nav,
    'kline_data': kline_data,
    'trades': trade_records,
    'monthly_returns': monthly_records,
}

out_path = os.path.join(os.path.dirname(__file__), 'web', 'backtest_full.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"✅ 已导出: {out_path}")
print(f"   交易: {len(trade_records)}, K线: {sum(len(v) for v in kline_data.values())} 总行")
print(f"   净值: {len(nav_series)} 点, 月度: {len(monthly_records)}")

#!/usr/bin/env python3
"""
每日自动跑脚本（Quant Trader 日报）

用法：
  python daily_runner.py                       # 手动跑一次，生成今日日报
  python daily_runner.py --date 2026-06-02     # 指定日期（回填日报）
  python daily_runner.py --quiet               # 静默模式（只输出 Markdown 到 stdout）
"""
import sys, os, json, argparse
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用代理
for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import pandas as pd
import requests
from data.fetcher import DataFetcher
from strategy.ma_cross import MACrossStrategy
from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy
from strategy.momentum import MomentumStrategy

DEMO_STOCKS = [
    ('600519', '贵州茅台'),
    ('000858', '五粮液'),
    ('300750', '宁德时代'),
    ('601318', '中国平安'),
    ('000333', '美的集团'),
]
NAMES = dict(DEMO_STOCKS)


def get_realtime_quotes():
    """批量拉 demo 票实时行情"""
    s = requests.Session()
    s.trust_env = False
    s.proxies = {'http': None, 'https': None}
    s.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Referer': 'https://finance.sina.com.cn/',
    })

    out = []
    for code, name in DEMO_STOCKS:
        market = 'sh' if code.startswith(('6', '9', '5')) else 'sz'
        try:
            r = s.get(f'https://qt.gtimg.cn/q={market}{code}', timeout=5)
            text = r.text.strip()
            if '="' not in text:
                continue
            payload = text.split('"')[1]
            parts = payload.split('~')
            if len(parts) < 35:
                continue
            out.append({
                'code': code,
                'name': name,
                'price': float(parts[3] or 0),
                'open': float(parts[5] or 0),
                'prev_close': float(parts[4] or 0),
                'high': float(parts[33] or 0),
                'low': float(parts[34] or 0),
                'pct_change': float(parts[32] or 0),
                'volume': float(parts[6] or 0),
            })
        except Exception as e:
            print(f"  {code} 拉取失败: {e}", file=sys.stderr)
    return out


def get_strategy_signals(quotes, as_of):
    """对每只票跑 5 个策略的当前信号（基于最近 120 天日线）"""
    f = DataFetcher()
    STRATEGIES = [
        ('MA',    MACrossStrategy({'short_window': 5, 'long_window': 15})),
        ('MACD',  MACDStrategy({'fast_period': 12, 'slow_period': 26, 'signal_period': 9})),
        ('BOLL',  BollStrategy({'period': 20, 'std_dev': 2.0})),
        ('RSI',   RSIStrategy({'period': 14, 'oversold': 30, 'overbought': 70})),
        ('MOM',   MomentumStrategy({'lookback': 20, 'top_n': 5})),
    ]

    # 拉最近 120 天日线（保险起见 150 天）
    end = as_of
    start_dt = datetime.strptime(as_of, '%Y-%m-%d') - timedelta(days=150)
    start = start_dt.strftime('%Y-%m-%d')

    import inspect
    results = []
    for quote in quotes:
        code = quote['code']
        try:
            df = f._call_tencent_daily(code, start, end)
            if df is None or len(df) < 30:
                continue
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date').sort_index()
            # 只取到 as_of 的数据
            df = df[df.index <= as_of]
            if len(df) < 30:
                continue

            for sname, st in STRATEGIES:
                cur = df.copy()
                cur.attrs['stock_code'] = code
                try:
                    sig = inspect.signature(st.on_bar)
                    if len(sig.parameters) >= 2:
                        sigs = st.on_bar(cur, df.index[-1])
                    else:
                        sigs = st.on_bar(cur)
                except Exception as e:
                    continue
                for s in sigs or []:
                    results.append({
                        'code': code,
                        'name': quote['name'],
                        'strategy': sname,
                        'action': s.get('action', ''),
                        'reason': s.get('reason', ''),
                        'price': s.get('price', quote['price']),
                        'date': as_of,
                    })
        except Exception as e:
            print(f"  {code} 策略跑失败: {e}", file=sys.stderr)
    f.close()
    return results


def render_html(quotes, signals, as_of):
    """生成 HTML 日报"""
    rows_quote = ''.join(f'''
    <tr>
      <td style="color:#4fc3f7;font-family:monospace;">{q['code']}</td>
      <td>{q['name']}</td>
      <td class="right">{q['price']:.2f}</td>
      <td class="right {'pnl-up' if q['pct_change']>=0 else 'pnl-down'}">{(q['pct_change']>=0 and '+' or '')}{q['pct_change']:.2f}%</td>
      <td class="right">{q['high']:.2f}</td>
      <td class="right">{q['low']:.2f}</td>
    </tr>''' for q in quotes)

    if signals:
        rows_sig = ''.join(f'''
    <tr>
      <td style="color:#4fc3f7;font-family:monospace;">{s['code']}</td>
      <td>{s['name']}</td>
      <td><b style="color:{'#66bb6a' if s['action']=='BUY' else '#ef5350'};">{'▲ 买入' if s['action']=='BUY' else '▼ 卖出'}</b></td>
      <td style="color:#4fc3f7;">{s['strategy']}</td>
      <td class="right">{s['price']:.2f}</td>
      <td style="color:#6a7280;font-size:11px;">{s['reason']}</td>
    </tr>''' for s in signals)
    else:
        rows_sig = '<tr><td colspan="6" style="text-align:center;color:#6a7280;padding:30px;">今日无信号</td></tr>'

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<title>Quant Trader 日报 · {as_of}</title>
<style>
  body {{ font-family: -apple-system, sans-serif; background: #0a0e17; color: #c8d0e0; padding: 20px 28px; }}
  h1 {{ color: #4fc3f7; border-bottom: 1px solid #1f2733; padding-bottom: 10px; }}
  .meta {{ color: #6a7280; font-size: 12px; }}
  .panel {{ background: #131825; border: 1px solid #232b3d; border-radius: 10px; padding: 18px 20px; margin: 12px 0; }}
  .panel h2 {{ color: #c8d0e0; font-size: 14px; margin-bottom: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ color: #6a7280; padding: 8px; border-bottom: 1px solid #1f2733; text-align: left; font-size: 12px; }}
  td {{ padding: 8px; border-bottom: 1px solid #1a2032; }}
  .right {{ text-align: right; }}
  .pnl-up {{ color: #66bb6a; }}
  .pnl-down {{ color: #ef5350; }}
  a {{ color: #4fc3f7; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
</style></head><body>

<h1>📊 Quant Trader 日报 <span class="meta">· {as_of}</span></h1>
<p class="meta">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

<div class="panel">
  <h2>📈 今日行情快照（5 只 demo 标的）</h2>
  <table>
    <thead><tr><th>代码</th><th>名称</th><th class="right">最新价</th><th class="right">涨跌幅</th><th class="right">最高</th><th class="right">最低</th></tr></thead>
    <tbody>{rows_quote}</tbody>
  </table>
</div>

<div class="panel">
  <h2>🎯 今日策略信号（5 策略 × 5 标的）</h2>
  <table>
    <thead><tr><th>代码</th><th>名称</th><th>动作</th><th>策略</th><th class="right">信号价</th><th>理由</th></tr></thead>
    <tbody>{rows_sig}</tbody>
  </table>
</div>

<div class="panel">
  <h2>🔗 快速跳转</h2>
  <p>
    <a href="../index.html">主页</a> ·
    <a href="../dashboard.html">仪表盘</a> ·
    <a href="../backtest_report.html">回测报告</a> ·
    <a href="../compare.html">多策略对比</a> ·
    <a href="../stability.html">稳定性测试</a> ·
    <a href="../data.html">数据中心</a>
  </p>
</div>

</body></html>'''


def render_markdown(quotes, signals, as_of):
    """生成 Markdown 摘要（用于 QQ 推送）"""
    lines = [f"📊 **Quant Trader 日报** · {as_of}", ""]
    lines.append("**今日行情快照**")
    for q in quotes:
        arrow = '🔺' if q['pct_change'] >= 0 else '🔻'
        lines.append(f"  {arrow} {q['code']} {q['name']}：¥{q['price']:.2f} ({q['pct_change']:+.2f}%)")

    lines.append("")
    if signals:
        lines.append(f"**今日策略信号**（共 {len(signals)} 条）")
        for s in signals[:10]:
            emoji = '🟢' if s['action'] == 'BUY' else '🔴'
            lines.append(f"  {emoji} {s['strategy']} → {s['action']} {s['code']} {s['name']} @ ¥{s['price']:.2f}")
        if len(signals) > 10:
            lines.append(f"  ... 及其他 {len(signals)-10} 条")
    else:
        lines.append("**今日无策略信号**")

    lines.append("")
    lines.append(f"📁 详细报告: http://127.0.0.1:8765/daily/{as_of}.html")
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=None, help='指定日期 (YYYY-MM-DD)，默认今天')
    ap.add_argument('--quiet', action='store_true', help='静默模式')
    args = ap.parse_args()

    as_of = args.date or datetime.now().strftime('%Y-%m-%d')

    if not args.quiet:
        print(f"[daily_runner] 开始生成日报: {as_of}", file=sys.stderr)

    # 1. 拉行情
    if not args.quiet:
        print("[daily_runner] 拉行情快照...", file=sys.stderr)
    quotes = get_realtime_quotes()
    if not quotes:
        if not args.quiet:
            print("[daily_runner] 拉行情失败，退出", file=sys.stderr)
        sys.exit(1)
    if not args.quiet:
        print(f"[daily_runner] 拿到 {len(quotes)} 只行情", file=sys.stderr)

    # 2. 跑策略
    if not args.quiet:
        print("[daily_runner] 跑策略信号...", file=sys.stderr)
    signals = get_strategy_signals(quotes, as_of)
    if not args.quiet:
        print(f"[daily_runner] 收到 {len(signals)} 个信号", file=sys.stderr)

    # 3. 生成日报
    html = render_html(quotes, signals, as_of)
    md = render_markdown(quotes, signals, as_of)

    # 3.5 收盘后检查止盈/止损 + 模拟卖出
    try:
        from sim_trader import sim_check_sell
        sell_result = sim_check_sell()
        if sell_result.get('actions'):
            md += "\n\n🤖 **AI 收盘后自动模拟卖出** (" + str(len(sell_result['actions'])) + " 单)：\n"
            for a in sell_result['actions']:
                md += f"  - 卖 **{a['code']} {a['name']}** × {a['shares']}股 @ ¥{a['price']:.2f}（{a['pnl']:+,.0f} / {a['pnl_pct']:+.2f}% | {a['reason']}）\n"
            if not args.quiet:
                print(f"[daily_runner] 模拟卖出 {len(sell_result['actions'])} 单", file=sys.stderr)
    except Exception as e:
        if not args.quiet:
            print(f"[daily_runner] ⚠️ 模拟卖出失败: {e}", file=sys.stderr)

    # 4. 保存 HTML + JSON
    daily_dir = os.path.join(os.path.dirname(__file__), 'web', 'daily')
    os.makedirs(daily_dir, exist_ok=True)
    html_path = os.path.join(daily_dir, f'{as_of}.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)

    json_path = os.path.join(daily_dir, f'{as_of}.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            'as_of': as_of,
            'generated_at': datetime.now().isoformat(),
            'quotes': quotes,
            'signals': signals,
        }, f, ensure_ascii=False, indent=2)

    # 5. Markdown 输出到 stdout（cron 推送用）
    print(md)
    if not args.quiet:
        print(f"\n[daily_runner] ✅ 完成", file=sys.stderr)
        print(f"  HTML: {html_path}", file=sys.stderr)
        print(f"  JSON: {json_path}", file=sys.stderr)


if __name__ == '__main__':
    main()

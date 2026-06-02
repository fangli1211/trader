#!/usr/bin/env python3
"""
每日早盘选股推荐 (工作日 9:00)

逻辑：
  1. 从 market.json 加载全 A 股 5524 只实时行情
  2. 过滤：排除 ST / 停牌 / 低价股 / 北交所
  3. 按成交额排序，取活跃前 80 只
  4. 拉这 80 只最近 60 天日线
  5. 跑 5 策略，对每只出 BUY/SELL 信号
  6. 推荐分 = 出现 BUY 信号的策略数（去重）+ 加成分
  7. 按代码段分组（沪A/沪科创/深A/创业板）去重
  8. 选 top 4 输出
"""
import sys, os, json, argparse
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用代理
for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import pandas as pd
from data.fetcher import DataFetcher
from strategy.ma_cross import MACrossStrategy
from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy
from strategy.momentum import MomentumStrategy


def board_of(code):
    """根据代码前缀判断板块"""
    if code.startswith(('60', '90')): return '沪A主板'
    if code.startswith(('688', '689')): return '科创板'
    if code.startswith(('00', '20')): return '深A主板'
    if code.startswith(('30', '301')): return '创业板'
    if code.startswith(('8', '92', '43')): return '北交所'
    return '其他'


def filter_stocks(stocks):
    """过滤：排除 ST/停牌/低价/北交所，按成交量排序取活跃股"""
    out = []
    for s in stocks:
        if 'ST' in s['name'] or '*' in s['name']: continue
        if s['price'] < 3: continue
        if s['volume'] < 50000: continue  # 成交量 < 5万手 = 换手太低
        if s['code'].startswith(('8', '92', '43')): continue  # 北交所波动大，暂排除
        out.append(s)
    return out


def score_stock(df, code, name, current_price):
    """跑 5 策略，返回推荐分和触发详情"""
    import inspect

    cur = df.copy()
    cur.attrs['stock_code'] = code

    strategies = [
        ('MA',   MACrossStrategy({'short_window': 5, 'long_window': 15})),
        ('MACD', MACDStrategy({'fast_period': 12, 'slow_period': 26, 'signal_period': 9})),
        ('BOLL', BollStrategy({'period': 20, 'std_dev': 2.0})),
        ('RSI',  RSIStrategy({'period': 14, 'oversold': 30, 'overbought': 70})),
        ('MOM',  MomentumStrategy({'lookback': 20, 'top_n': 5})),
    ]

    details = []
    buy_count = 0
    bonus = 0

    close = df['close']
    for sname, st in strategies:
        try:
            sig = inspect.signature(st.on_bar)
            if len(sig.parameters) >= 2:
                sigs = st.on_bar(cur, df.index[-1])
            else:
                sigs = st.on_bar(cur)
        except Exception:
            sigs = []
        if not sigs:
            continue
        for s in sigs:
            action = s.get('action', '')
            reason = s.get('reason', '')
            details.append({'strategy': sname, 'action': action, 'reason': reason})
            if action == 'BUY':
                buy_count += 1
                # 加成逻辑
                if sname == 'MA' and '金叉' in reason: bonus += 1
                if sname == 'RSI' and 'RSI' in reason: bonus += 0.5
                if sname == 'BOLL' and '下轨' in reason: bonus += 0.5
                if sname == 'MACD' and '金叉' in reason: bonus += 1
                if sname == 'MOM' and '动量' in reason: bonus += 0.5
            elif action == 'SELL':
                buy_count -= 1  # SELL 信号拉低分数

    score = buy_count * 2 + bonus  # 基础 2 分 + 加成
    return {
        'score': round(score, 2),
        'buy_count': buy_count,
        'details': details,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--top', type=int, default=4, help='推荐股票数')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()

    as_of = datetime.now().strftime('%Y-%m-%d')
    if not args.quiet:
        print(f"[morning_picker] 开始推荐: {as_of}", file=sys.stderr)

    # 1. 加载 market.json
    market_path = os.path.join(os.path.dirname(__file__), 'web', 'market.json')
    if not os.path.exists(market_path):
        print(f"[morning_picker] market.json 不存在，需要先跑 fetch_market.py", file=sys.stderr)
        sys.exit(1)
    with open(market_path) as f:
        market = json.load(f)
    if not args.quiet:
        print(f"[morning_picker] 加载 {market['total']} 只票行情", file=sys.stderr)

    # 2. 过滤 + 按成交量排序取活跃前 80
    candidates = filter_stocks(market['stocks'])
    candidates.sort(key=lambda x: -x['volume'])
    candidates = candidates[:150]
    if not args.quiet:
        print(f"[morning_picker] 活跃候选: {len(candidates)} 只", file=sys.stderr)

    # 3. 拉 60 天日线 + 跑策略
    f = DataFetcher()
    end = as_of
    start = (datetime.now() - timedelta(days=120)).strftime('%Y-%m-%d')

    results = []
    for i, c in enumerate(candidates):
        try:
            df = f._call_tencent_daily(c['code'], start, end)
            if df is None or len(df) < 30:
                continue
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date').sort_index()
            df = df[df.index <= as_of]

            r = score_stock(df, c['code'], c['name'], c['price'])
            results.append({
                'code': c['code'],
                'name': c['name'],
                'board': board_of(c['code']),
                'price': c['price'],
                'pct_change': c['pct_change'],
                'amount_yi': round(c['volume'] * 100 * c['price'] / 1e8, 2),  # 估算成交额（亿元）
                'score': r['score'],
                'buy_count': r['buy_count'],
                'details': r['details'],
            })
        except Exception as e:
            if not args.quiet:
                print(f"  {c['code']} 失败: {e}", file=sys.stderr)
    f.close()

    if not results:
        print("[morning_picker] 无推荐结果", file=sys.stderr)
        sys.exit(1)

    # 4. 排序：分数高 → 优先
    results.sort(key=lambda x: -x['score'])

    # 5. 板块去重：每板块最多 2 只（不严格的 4 只都不同板块）
    final = []
    board_count = {}
    for r in results:
        if r['score'] < 2:  # 分数太低的不要
            break
        if board_count.get(r['board'], 0) >= 2:
            continue
        final.append(r)
        board_count[r['board']] = board_count.get(r['board'], 0) + 1
        if len(final) >= args.top:
            break

    # 如果不足 top 只，放宽到 score >= 1 且每板块最多 2 只
    if len(final) < args.top:
        for r in results:
            if r in final: continue
            if r['score'] < 1: break
            if board_count.get(r['board'], 0) >= 2: continue
            final.append(r)
            board_count[r['board']] = board_count.get(r['board'], 0) + 1
            if len(final) >= args.top:
                break

    final = final[:args.top]
    if not args.quiet:
        print(f"[morning_picker] 最终推荐 {len(final)} 只：", file=sys.stderr)
        for r in final:
            print(f"  {r['code']} {r['name']}  板块:{r['board']}  分:{r['score']}  买:{r['buy_count']}", file=sys.stderr)

    # 6. 输出 JSON
    out = {
        'as_of': as_of,
        'generated_at': datetime.now().isoformat(),
        'candidates_count': len(candidates),
        'scanned_count': len(results),
        'recommendations': final,
    }
    out_dir = os.path.join(os.path.dirname(__file__), 'web', 'morning')
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, f'{as_of}.json')
    with open(json_path, 'w', encoding='utf-8') as f_:
        json.dump(out, f_, ensure_ascii=False, indent=2)

    # 7. 生成 HTML
    html = render_html(final, as_of, len(candidates), len(results))
    html_path = os.path.join(out_dir, f'{as_of}.html')
    with open(html_path, 'w', encoding='utf-8') as f_:
        f_.write(html)

    # 8. Markdown 摘要（stdout）
    md = render_markdown(final, as_of, len(candidates))
    print(md)
    if not args.quiet:
        print(f"\n[morning_picker] ✅ 完成", file=sys.stderr)
        print(f"  HTML: {html_path}", file=sys.stderr)

    # 9. 自动模拟买入
    if final:
        try:
            from sim_trader import sim_buy_from_morning
            buy_result = sim_buy_from_morning()
            if buy_result.get('actions'):
                print(f"\n[morning_picker] 🤖 自动模拟买入 {len(buy_result['actions'])} 单：", file=sys.stderr)
                for a in buy_result['actions']:
                    print(f"  {a['code']} {a['name']} × {a['shares']}股 @ ¥{a['price']:.2f}", file=sys.stderr)
                # 附加到 Markdown 末尾
                md += "\n\n---\n\n🤖 **AI 已自动模拟买入**：\n"
                for a in buy_result['actions']:
                    md += f"  - 买 **{a['code']} {a['name']}** × {a['shares']}股 @ ¥{a['price']:.2f}（{a['reason']}）\n"
                print(md, file=sys.stderr)  # 重打给 sub-agent
        except Exception as e:
            print(f"[morning_picker] ⚠️ 模拟买入失败: {e}", file=sys.stderr)


def render_html(recs, as_of, cand_count, scan_count):
    if not recs:
        body = '<p style="color:#6a7280;">今日无推荐</p>'
    else:
        rows = ''
        for i, r in enumerate(recs, 1):
            signals = ', '.join(d['strategy'] for d in r['details'] if d['action'] == 'BUY')
            if not signals:
                signals = '—'
            reasons_html = '<br>'.join(
                f"<span style='color:#4fc3f7;'>{d['strategy']}</span> · {d['reason']}"
                for d in r['details']
            )
            rows += f'''
        <tr>
          <td><b style="color:#4fc3f7;font-size:16px;">#{i}</b></td>
          <td class="stock-code">{r['code']}</td>
          <td><b>{r['name']}</b><br><span style="color:#6a7280;font-size:11px;">{r['board']}</span></td>
          <td class="right">{r['price']:.2f}<br><span style="color:{'#66bb6a' if r['pct_change']>=0 else '#ef5350'};font-size:11px;">{r['pct_change']:+.2f}%</span></td>
          <td class="right">{r['amount_yi']} 亿</td>
          <td class="right" style="font-weight:600;color:{'#66bb6a' if r['score']>=2 else '#ffa726'};">{r['score']}</td>
          <td>{signals}</td>
          <td style="font-size:11px;color:#8892a6;">{reasons_html}</td>
        </tr>'''
        body = f'''
    <table>
      <thead><tr>
        <th>#</th><th>代码</th><th>名称 / 板块</th>
        <th class="right">现价</th><th class="right">成交额</th>
        <th class="right">推荐分</th>
        <th>看多策略</th><th>信号详情</th>
      </tr></thead>
      <tbody>{rows}</tbody>
    </table>'''

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<title>早盘推荐 · {as_of}</title>
<style>
  body {{ font-family: -apple-system, sans-serif; background: #0a0e17; color: #c8d0e0; padding: 20px 28px; }}
  h1 {{ color: #4fc3f7; border-bottom: 1px solid #1f2733; padding-bottom: 10px; }}
  .meta {{ color: #6a7280; font-size: 12px; }}
  .panel {{ background: #131825; border: 1px solid #232b3d; border-radius: 10px; padding: 18px 20px; margin: 12px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ color: #6a7280; padding: 8px 6px; border-bottom: 1px solid #1f2733; text-align: left; font-size: 11px; }}
  td {{ padding: 10px 6px; border-bottom: 1px solid #1a2032; vertical-align: top; }}
  .right {{ text-align: right; }}
  .stock-code {{ color: #4fc3f7; font-family: monospace; font-size: 12px; }}
  a {{ color: #4fc3f7; text-decoration: none; }}
</style></head><body>
<h1>🌅 早盘推荐 <span class="meta">· {as_of}</span></h1>
<p class="meta">生成时间: {datetime.now().strftime('%H:%M:%S')} · 候选 {cand_count} 只 → 扫描 {scan_count} 只 → 推荐 {len(recs)} 只</p>
<div class="panel">
  <h2 style="color:#c8d0e0;font-size:14px;margin-bottom:10px;">📈 今日推荐（按推荐分排序）</h2>
  {body}
</div>
<div class="panel">
  <h2 style="color:#c8d0e0;font-size:14px;margin-bottom:10px;">ℹ️ 推荐逻辑</h2>
  <ul style="color:#8892a6;font-size:12px;line-height:1.8;">
    <li>从全 A 股 5524 只中按成交额筛选活跃股，过滤 ST / 停牌 / 北交所 / 低价股</li>
    <li>对每只票跑 5 个内置策略（MA / MACD / BOLL / RSI / Momentum）</li>
    <li>推荐分 = BUY 信号数 × 2 + 金叉/超卖/动量加成</li>
    <li>板块去重：沪A / 科创 / 深A / 创业板 各最多 1 只，保证分散</li>
    <li>⚠️ 这是量化参考，不构成投资建议。实盘前请人工二次确认</li>
  </ul>
</div>
<p><a href="../index.html">← 主页</a> · <a href="../morning/index.html">历史推荐</a></p>
</body></html>'''


def render_markdown(recs, as_of, cand_count):
    lines = [f"🌅 **早盘推荐** · {as_of}", ""]
    if not recs:
        lines.append("今日无推荐")
        return '\n'.join(lines)
    lines.append(f"扫描 {cand_count} 只活跃股 → 推荐 {len(recs)} 只：")
    lines.append("")
    for i, r in enumerate(recs, 1):
        signals = ' / '.join(d['strategy'] for d in r['details'] if d['action'] == 'BUY') or '—'
        reason = r['details'][0]['reason'] if r['details'] else '无信号'
        lines.append(f"**#{i} {r['code']} {r['name']}**（{r['board']}）")
        lines.append(f"  ¥{r['price']:.2f}（{r['pct_change']:+.2f}%）  推荐分 {r['score']}  看多：{signals}")
        lines.append(f"  💡 {reason}")
        lines.append("")
    lines.append(f"📊 详情: http://127.0.0.1:8765/morning/{as_of}.html")
    return '\n'.join(lines)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
早盘推荐跟踪（15:30 跑）
- 读今早 morning_picker.py 推荐的 4 只
- 拉它们的实际表现（开盘/最高/最低/现价）
- 计算胜率 + 平均收益
- 输出 JSON + Markdown 摘要
"""
import sys, os, json, argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用代理
for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import requests


def fetch_realtime(code):
    s = requests.Session()
    s.trust_env = False
    s.proxies = {'http': None, 'https': None}
    s.headers['User-Agent'] = 'Mozilla/5.0'
    market = 'sh' if code.startswith(('6', '9', '5')) else 'sz'
    try:
        r = s.get(f'https://qt.gtimg.cn/q={market}{code}', timeout=5)
        text = r.text.strip()
        if '="' not in text:
            return None
        parts = text.split('"')[1].split('~')
        if len(parts) < 35:
            return None
        return {
            'code': code,
            'open': float(parts[5] or 0),
            'prev_close': float(parts[4] or 0),
            'price': float(parts[3] or 0),
            'high': float(parts[33] or 0),
            'low': float(parts[34] or 0),
            'pct_change': float(parts[32] or 0),
        }
    except Exception as e:
        return None


def fetch_historical_open(code, as_of):
    """从腾讯接口拉当天的开盘价（用 daily K 线接口，截最后一行）"""
    s = requests.Session()
    s.trust_env = False
    s.proxies = {'http': None, 'https': None}
    s.headers['User-Agent'] = 'Mozilla/5.0'
    market = 'sh' if code.startswith(('6', '9', '5')) else 'sz'
    try:
        url = f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
        params = {'param': f'{market}{code},day,,{as_of},5,qfq'}
        r = s.get(url, params=params, timeout=10)
        data = r.json()
        if data.get('code') != 0:
            return None
        stock = list(data['data'].values())[0]
        # 腾讯接口字段名: qfqday / qfqweek / qfqmonth，前复权；也可能是 day/week/month 不复权
        klines = stock.get('qfqday') or stock.get('day') or []
        if not klines:
            return None
        last = klines[-1]
        return {
            'open': float(last[1]),
            'close': float(last[2]),
            'high': float(last[3]),
            'low': float(last[4]),
        }
    except Exception as e:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=None, help='跟踪日期 (YYYY-MM-DD)，默认今天')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()

    as_of = args.date or datetime.now().strftime('%Y-%m-%d')
    if not args.quiet:
        print(f"[morning_tracker] 跟踪 {as_of} 早盘推荐", file=sys.stderr)

    # 1. 读今早推荐
    rec_path = os.path.join(os.path.dirname(__file__), 'web', 'morning', f'{as_of}.json')
    if not os.path.exists(rec_path):
        print(f"[morning_tracker] ❌ 找不到 {rec_path}", file=sys.stderr)
        sys.exit(1)
    with open(rec_path) as f:
        rec = json.load(f)
    recommendations = rec.get('recommendations', [])
    if not recommendations:
        print(f"[morning_tracker] ⚠️ {as_of} 无推荐", file=sys.stderr)
        sys.exit(0)

    if not args.quiet:
        print(f"[morning_tracker] 读 {len(recommendations)} 只推荐", file=sys.stderr)

    # 2. 拉每只的实际表现
    tracks = []
    for r in recommendations:
        code = r['code']
        rec_price = r['price']  # 推荐时的最新价
        # 推荐价 = 今早 9:00 跑 morning_picker 时的最新价（可能是昨收 + 集合竞价后）
        # 实际开盘价 = 今天的 open
        # 当前价 = 现在的 price
        # 计算 4 个收益率：
        #  - vs 昨收: (current - prev_close) / prev_close
        #  - vs 推荐: (current - rec_price) / rec_price
        #  - vs 开盘: (current - today_open) / today_open
        #  - 日内最大涨幅: (today_high - today_open) / today_open
        #  - 日内最大回撤: (today_low - today_open) / today_open

        # 拉今天 K 线 + 实时行情
        kline = fetch_historical_open(code, as_of)
        rt = fetch_realtime(code)

        if kline and rt and rt['price'] > 0:
            prev_close = rt['prev_close']  # 昨收从实时接口拿
            today_open = kline['open']     # 今开从 K 线拿
            current = rt['price']
            high = max(kline['high'], rt.get('high', 0))
            low = min(kline['low'], rt.get('low', 999999))

            # 昨收到现价（A 股标准涨跌幅）
            pct_vs_prev = (current - prev_close) / prev_close * 100 if prev_close else 0
            # 推荐时到现价
            pct_vs_rec = (current - rec_price) / rec_price * 100 if rec_price else 0
            # 开盘到现价
            pct_vs_open = (current - today_open) / today_open * 100 if today_open else 0
            # 日内最大涨幅
            pct_intra_high = (high - today_open) / today_open * 100 if today_open else 0
            # 日内最大回撤
            pct_intra_low = (low - today_open) / today_open * 100 if today_open else 0

            # 命中判断：以"昨收到现价" > 0 为涨（推荐买入，应该涨）
            win = pct_vs_prev > 0

            tracks.append({
                'code': code,
                'name': r['name'],
                'board': r.get('board', ''),
                'rec_price': rec_price,         # 推荐时看到的价
                'prev_close': round(prev_close, 2),
                'today_open': round(today_open, 2),
                'current': round(current, 2),
                'high': round(high, 2),
                'low': round(low, 2),
                'pct_vs_prev': round(pct_vs_prev, 2),
                'pct_vs_rec': round(pct_vs_rec, 2),
                'pct_vs_open': round(pct_vs_open, 2),
                'pct_intra_high': round(pct_intra_high, 2),
                'pct_intra_low': round(pct_intra_low, 2),
                'win': win,
                'rec_score': r.get('score', 0),
                'rec_strategies': [d['strategy'] for d in r.get('details', []) if d['action'] == 'BUY'],
            })

    if not tracks:
        print(f"[morning_tracker] ⚠️ 拉不到任何行情", file=sys.stderr)
        sys.exit(1)

    # 3. 汇总统计
    win_count = sum(1 for t in tracks if t['win'])
    avg_pct = sum(t['pct_vs_prev'] for t in tracks) / len(tracks)
    avg_vs_rec = sum(t['pct_vs_rec'] for t in tracks) / len(tracks)
    best = max(tracks, key=lambda x: x['pct_vs_prev'])
    worst = min(tracks, key=lambda x: x['pct_vs_prev'])

    # 4. 累计统计（从 web/morning_track_history.json 读历史）
    history_path = os.path.join(os.path.dirname(__file__), 'web', 'morning_track_history.json')
    history = []
    if os.path.exists(history_path):
        with open(history_path) as f:
            history = json.load(f)
    # 追加今天
    history = [h for h in history if h['date'] != as_of]
    history.append({
        'date': as_of,
        'rec_count': len(tracks),
        'win_count': win_count,
        'win_rate': round(win_count / len(tracks) * 100, 1) if tracks else 0,
        'avg_pct': round(avg_pct, 2),
        'avg_vs_rec': round(avg_vs_rec, 2),
    })
    history.sort(key=lambda x: x['date'])
    with open(history_path, 'w', encoding='utf-8') as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    # 5. 输出当日
    out = {
        'as_of': as_of,
        'generated_at': datetime.now().isoformat(),
        'rec_count': len(tracks),
        'win_count': win_count,
        'win_rate': round(win_count / len(tracks) * 100, 1) if tracks else 0,
        'avg_pct': round(avg_pct, 2),
        'avg_vs_rec': round(avg_vs_rec, 2),
        'best': {'code': best['code'], 'name': best['name'], 'pct': best['pct_vs_prev']},
        'worst': {'code': worst['code'], 'name': worst['name'], 'pct': worst['pct_vs_prev']},
        'tracks': tracks,
        'history': history,
    }
    track_dir = os.path.join(os.path.dirname(__file__), 'web', 'morning')
    out_path = os.path.join(track_dir, f'{as_of}_track.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # 6. Markdown 摘要
    md = render_markdown(out)
    print(md)
    if not args.quiet:
        print(f"\n[morning_tracker] ✅ {len(tracks)} 只 / 命中 {win_count} / 平均 {avg_pct:+.2f}%", file=sys.stderr)


def render_markdown(d):
    lines = [f"📊 **早盘跟踪** · {d['as_of']}", ""]
    lines.append(f"推荐 {d['rec_count']} 只 · **命中 {d['win_count']}** · 平均 **{d['avg_pct']:+.2f}%**")
    lines.append("")
    for t in d['tracks']:
        icon = '🟢' if t['win'] else '🔴'
        lines.append(f"  {icon} **{t['code']} {t['name']}** · {t['board']}")
        lines.append(f"     昨收 {t['prev_close']} → 现价 {t['current']} ({t['pct_vs_prev']:+.2f}%) | 推荐时 {t['rec_price']} ({t['pct_vs_rec']:+.2f}%)")
    if d['history'] and len(d['history']) > 1:
        total = len(d['history'])
        total_wins = sum(h['win_count'] for h in d['history'])
        total_recs = sum(h['rec_count'] for h in d['history'])
        cum_win_rate = round(total_wins / total_recs * 100, 1) if total_recs else 0
        cum_avg = round(sum(h['avg_pct'] for h in d['history']) / total, 2)
        lines.append("")
        lines.append(f"📈 **累计 {total} 天 · 推荐 {total_recs} 次 · 命中 {total_wins} · 胜率 {cum_win_rate}% · 均收益 {cum_avg:+.2f}%**")
    lines.append("")
    lines.append(f"📁 详情: http://127.0.0.1:8765/morning/track.html")
    return '\n'.join(lines)


if __name__ == '__main__':
    main()

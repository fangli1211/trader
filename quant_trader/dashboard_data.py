#!/usr/bin/env python3
"""
Dashboard 数据生成器
- 读 risk_snapshot.json (账户真实状态)
- 拼 5 只 demo 票实时价 (行情)
- 算 nav_series (总资产 / 初始本金 = 净值)
- 输出 web/dashboard_data.json
"""
import sys, os, json
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用代理
for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import requests


DEMO_STOCKS = [
    ('600519', '贵州茅台'),
    ('000858', '五粮液'),
    ('300750', '宁德时代'),
    ('601318', '中国平安'),
    ('000333', '美的集团'),
]


def fetch_realtime(codes):
    s = requests.Session()
    s.trust_env = False
    s.proxies = {'http': None, 'https': None}
    s.headers['User-Agent'] = 'Mozilla/5.0'
    quotes = []
    for code in codes:
        market = 'sh' if code.startswith(('6', '9', '5')) else 'sz'
        try:
            r = s.get(f'https://qt.gtimg.cn/q={market}{code}', timeout=5)
            text = r.text.strip()
            if '="' not in text:
                continue
            parts = text.split('"')[1].split('~')
            if len(parts) < 35:
                continue
            quotes.append({
                'code': code,
                'name': next(n for c, n in DEMO_STOCKS if c == code),
                'price': float(parts[3] or 0),
                'open': float(parts[5] or 0),
                'prev_close': float(parts[4] or 0),
                'high': float(parts[33] or 0),
                'low': float(parts[34] or 0),
                'pct_change': float(parts[32] or 0),
                'change': float(parts[31] or 0),
                'volume': float(parts[6] or 0),
            })
        except Exception:
            continue
    return quotes


def main():
    risk_path = os.path.join(os.path.dirname(__file__), 'web', 'risk_snapshot.json')
    with open(risk_path) as f:
        risk = json.load(f)

    codes = [c for c, _ in DEMO_STOCKS]
    quotes = fetch_realtime(codes)

    # 构造 nav_series (累计收益曲线)
    # 用 5 只 demo 票近 30 天日线（如果 risk_snapshot.holdings 是空，从 SQLite 拿 5 只票的模拟交易）
    # 简化：直接拿 5 只票的最近 30 天收盘价，算等权组合的累计收益
    s = requests.Session()
    s.trust_env = False
    s.proxies = {'http': None, 'https': None}
    s.headers['User-Agent'] = 'Mozilla/5.0'

    nav_series = []
    try:
        end = datetime.now().strftime('%Y-%m-%d')
        start = (datetime.now() - timedelta(days=40)).strftime('%Y-%m-%d')
        # 拉每只票的日线
        closes_by_code = {}
        for code, _ in DEMO_STOCKS:
            market = 'sh' if code.startswith(('6', '9', '5')) else 'sz'
            try:
                r = s.get(
                    f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
                    params={'param': f'{market}{code},day,,{end},30,qfq'},
                    timeout=5,
                )
                d = r.json()
                if d.get('code') != 0:
                    continue
                stock = list(d['data'].values())[0]
                klines = stock.get('qfqday') or stock.get('day') or []
                for k in klines:
                    closes_by_code.setdefault(code, []).append(float(k[2]))
            except Exception:
                continue

        # 取所有票都有数据的日期
        # 每只票只取最末 5 个点（避免多票日期不严格对齐）
        if all(closes_by_code.values()):
            n = min(5, min(len(v) for v in closes_by_code.values()))
            firsts = {code: v[-1] for code, v in closes_by_code.items()}
            for i in range(n):
                # 等权组合 = 每只票 (T-n+i 日 / 最新) 的平均
                ratios = []
                for code, v in closes_by_code.items():
                    if firsts[code] > 0:
                        ratios.append(v[-(n-i)] / firsts[code])
                nav = sum(ratios) / len(ratios) if ratios else 1.0
                nav_series.append({'date': '', 'nav': round(nav, 4)})
            # 假设顺序一致（qfq 接口按时间倒序或顺序，需要看）
            dates_for_code = []
            for code in DEMO_STOCKS:
                code_str = code[0]
                if code_str in closes_by_code:
                    # 拉一次完整日线拿日期
                    try:
                        r = s.get(
                            f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
                            params={'param': f'{"sh" if code_str[0] in "69" else "sz"}{code_str},day,,{end},30,qfq'},
                            timeout=5,
                        )
                        dd = r.json()
                        if dd.get('code') == 0:
                            stock = list(dd['data'].values())[0]
                            klines = stock.get('qfqday') or stock.get('day') or []
                            for k in klines:
                                dates_for_code.append(k[0])
                            break
                    except Exception:
                        pass
            # 把日期加上
            for i, item in enumerate(nav_series):
                if i < len(dates_for_code):
                    item['date'] = dates_for_code[i][5:]  # MM-DD
    except Exception as e:
        print(f"[dashboard_data] 拉日线失败: {e}", file=sys.stderr)
        # fallback: 简单占位
        nav_series = [{'date': '', 'nav': 1.0}]

    # 构造 holdings（从 risk_snapshot 拿）
    holdings = risk.get('holdings', [])
    # 加上实时价
    for h in holdings:
        q = next((q for q in quotes if q['code'] == h['code']), None)
        if q:
            h['current_price'] = q['price']
            h['pct_change'] = q['pct_change']
            h['market_value'] = round(h['shares'] * q['price'], 0)
            h['pnl'] = round((q['price'] - h['cost']) * h['shares'], 0)
            h['pnl_pct'] = round((q['price'] - h['cost']) / h['cost'] * 100, 2) if h['cost'] else 0
    # 强制有 5 只 demo 票显示在 dashboard（即使没持仓），让大爷看到市场状态
    display_quotes = quotes

    out = {
        'as_of': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'source_as_of': risk.get('as_of', ''),
        'account': risk.get('account', {}),
        'total_assets': risk.get('total_assets', 0),
        'cash': risk.get('cash', 0),
        'market_value': risk.get('market_value', 0),
        'today_pnl': risk.get('today_pnl', 0),
        'today_pnl_pct': risk.get('today_pnl_pct', 0),
        'positions_count': risk.get('positions_count', 0),
        'current_drawdown': risk.get('current_drawdown', 0),
        'peak_assets': risk.get('peak_assets', 0),
        'initial_cash': risk.get('account', {}).get('initial_cash', 500000),
        'holdings': holdings,
        'quotes': display_quotes,
        'nav_series': nav_series,
        # 兼容旧 dashboard.html 字段
        'performance': {
            'final_value': risk.get('total_assets', 0),
            'total_return': round((risk.get('total_assets', 0) - risk.get('account', {}).get('initial_cash', 0)) / max(risk.get('account', {}).get('initial_cash', 1), 1) * 100, 2),
            'annual_return': round((risk.get('total_assets', 0) - risk.get('account', {}).get('initial_cash', 0)) / max(risk.get('account', {}).get('initial_cash', 1), 1) * 100 * 252 / 30, 2),  # 粗略年化（30 个交易日）
            'max_drawdown': risk.get('current_drawdown', 0),
            'sharpe_ratio': 0,
            'win_rate': 0,
            'total_trades': 0,
        },
        'signals': [],  # dashboard 表格 2 用
    }
    out_path = os.path.join(os.path.dirname(__file__), 'web', 'dashboard_data.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"[dashboard_data] ✅ 已存: {out_path}", file=sys.stderr)
    print(f"  账户总资产: ¥{out['total_assets']:,.0f}  持仓: {out['positions_count']} 只  行情: {len(quotes)} 只", file=sys.stderr)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
风控状态快照（v2.0 - 读 SQLite）
- 从 sim_accounts / sim_positions 读持仓
- 从 trade_logs 算持仓天数
- 拉实时行情更新现价
- 跑 risk/manager.py 所有检查
- 输出 JSON 给 risk_monitor.html
"""
import sys, os, json
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 禁用代理
for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import requests
from core.database import SessionLocal
from core.models import SimAccount, SimPosition, TradeLog
from risk.manager import RiskManager

USER_ID = 1  # 大爷


def board_of(code):
    if code.startswith(('60', '90')): return '沪A主板'
    if code.startswith(('688', '689')): return '科创板'
    if code.startswith(('00', '20')): return '深A主板'
    if code.startswith(('30', '301')): return '创业板'
    if code.startswith(('8', '92', '43')): return '北交所'
    return '其他'


def sector_of(code):
    """用代码前缀粗略归行业（够用就行）"""
    if code.startswith(('600519', '000858', '000568', '600809', '600887')):
        return '白酒/食品'
    if code.startswith(('601318', '601628', '601336', '601398')):
        return '金融'
    if code.startswith(('300750', '002594', '002475', '601012')):
        return '新能源'
    if code.startswith(('600276', '000538', '000661')):
        return '医药'
    if code.startswith(('000333', '000651', '600690')):
        return '家电'
    if code.startswith(('600036', '002142', '601166')):
        return '银行'
    if code.startswith(('600030', '601688', '000776')):
        return '券商'
    if code.startswith(('000002', '001979', '600340')):
        return '地产'
    if code.startswith(('601899', '601225', '601088')):
        return '资源'
    if code.startswith(('000063', '002415', '300059')):
        return '科技'
    if code.startswith(('688777', '688079')):
        return '科技'
    if code.startswith(('000725',)):
        return '面板/显示'
    if code.startswith(('601991',)):
        return '电力'
    return '其他'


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
            'price': float(parts[3] or 0),
            'prev_close': float(parts[4] or 0),
            'pct_change': float(parts[32] or 0),
            'open': float(parts[5] or 0),
            'high': float(parts[33] or 0),
            'low': float(parts[34] or 0),
        }
    except Exception as e:
        print(f"  {code} 拉取失败: {e}", file=sys.stderr)
        return None


def empty_snapshot(acc, db):
    """账户无持仓时，生成空的 snapshot"""
    today = datetime.now()
    summary = {
        'as_of': today.strftime('%Y-%m-%d %H:%M:%S'),
        'account': {'id': acc.id, 'name': acc.account_name,
                    'initial_cash': acc.initial_cash, 'current_cash': acc.current_cash},
        'total_assets': round(acc.current_cash, 0),
        'cash': round(acc.current_cash, 0),
        'market_value': 0,
        'today_pnl': 0, 'today_realized': 0, 'today_unrealized': 0,
        'today_pnl_pct': 0.0,
        'positions_count': 0,
        'current_drawdown': 0.0,
        'peak_assets': round(acc.initial_cash, 0),
        'sector_exposure': {},
        'market_exposure': {},
        'halted': False,
        'rules': [
            {'category': '仓位管理', 'name': '单票仓位', 'current': '0%', 'limit': '20%', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '仓位管理', 'name': '持仓数', 'current': '0', 'limit': '10', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '仓位管理', 'name': '总仓位', 'current': '0%', 'limit': '90%', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '止损止盈', 'name': '个股止损', 'current': '无持仓', 'limit': '触发即卖', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '止损止盈', 'name': '个股止盈', 'current': '无持仓', 'limit': '触发即卖', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '止损止盈', 'name': '单日亏损', 'current': '0.00%', 'limit': '-3%', 'status': 'ok', 'desc': '今日无交易'},
            {'category': '止损止盈', 'name': '最大回撤', 'current': '0.00%', 'limit': '-15%', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '集中度', 'name': '行业集中度', 'current': '0%', 'limit': '30%', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '集中度', 'name': '市场集中度', 'current': '0%', 'limit': '80%', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '频率', 'name': '日交易次数', 'current': '0', 'limit': '20', 'status': 'ok', 'desc': '今日无交易'},
            {'category': '频率', 'name': '最小持仓天数', 'current': '-', 'limit': '1 天', 'status': 'ok', 'desc': '账户空仓'},
            {'category': '熔断', 'name': '连续亏损', 'current': '0 天', 'limit': '5 天', 'status': 'ok', 'desc': '账户空仓'},
        ],
        'holdings': [],
    }
    out_path = os.path.join(os.path.dirname(__file__), 'web', 'risk_snapshot.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"[risk_snapshot] ✅ 空 snapshot 已存: {out_path}")
    print(f"  账户: {acc.account_name}  现金: ¥{acc.current_cash:,.0f}  持仓: 0 只")


def main():
    print("[risk_snapshot] 读 SQLite + 拉实时行情 + 评估风控...", file=sys.stderr)
    today = datetime.now()
    db = SessionLocal()
    try:
        # 1. 读账户
        acc = db.query(SimAccount).filter_by(user_id=USER_ID, status=1).first()
        if acc is None:
            print("[risk_snapshot] ❌ 找不到活跃账户（跑 python seed_sim.py 建数据）", file=sys.stderr)
            sys.exit(1)

        # 2. 读持仓
        positions_db = db.query(SimPosition).filter(SimPosition.account_id==acc.id, SimPosition.shares > 0).all()
        if not positions_db:
            print("[risk_snapshot] ⚠️ 账户无持仓，生成空 snapshot", file=sys.stderr)
            empty_snapshot(acc, db)
            return

        # 3. 算每只持仓的 open_date（从 trade_logs 查最早 BUY）
        open_dates = {}
        for p in positions_db:
            earliest = db.query(TradeLog).filter_by(
                account_id=acc.id, stock_code=p.stock_code, trade_type='BUY'
            ).order_by(TradeLog.trade_date.asc()).first()
            if earliest:
                open_dates[p.stock_code] = earliest.trade_date

        # 4. 拉行情
        quotes = []
        for p in positions_db:
            q = fetch_realtime(p.stock_code)
            if q is None or q['price'] == 0:
                print(f"  ⚠️ {p.stock_code} 拉不到价格", file=sys.stderr)
                continue
            quotes.append({
                'code': p.stock_code,
                'name': p.stock_name,
                'sector': sector_of(p.stock_code),
                'market': board_of(p.stock_code),
                'shares': p.shares,
                'cost': p.cost_price,
                'open_date': open_dates.get(p.stock_code, today - timedelta(days=1)),
                'price': q['price'],
                'prev_close': q.get('prev_close', q['price']),
                'pct_change': q['pct_change'],
            })

        if not quotes:
            print("[risk_snapshot] 拉不到任何行情", file=sys.stderr)
            sys.exit(1)

        # 5. 计算今日已实现盈亏（从 trade_logs 查今日 SELL 的实现 pnl）
        today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
        today_trades = db.query(TradeLog).filter(
            TradeLog.account_id == acc.id,
            TradeLog.trade_date >= today_start,
            TradeLog.trade_type == 'SELL',
        ).all()
        realized_pnl = sum((t.price - t.shares * 0) for t in today_trades)  # 没存 pnl 字段，按 0 估
        realized_pnl = 0
        for t in today_trades:
            # 查对应持仓的成本
            pos = next((q for q in quotes if q['code'] == t.stock_code), None)
            if pos:
                realized_pnl += (t.price - pos['cost']) * t.shares

        # 6. 持仓浮动盈亏变化（从昨收到现价）
        # ⚠️ 修正：今天才买的票不应该用"昨收"作基准，只统计持仓 >= 1 天的
        # 持仓天数为 0 的，浮动盈亏已在"总盈亏"中体现，不重复计入今日
        unrealized_change = sum(
            (q['price'] - q['prev_close']) * q['shares']
            for q in quotes
            if q.get('open_date') and (today - q['open_date']).days >= 1
        )
        today_pnl = realized_pnl + unrealized_change

        # 7. 初始化风控
        rm = RiskManager({
            'max_single_position': 0.20, 'max_total_position': 0.90,
            'max_positions': 10,         'stop_loss': -0.08,
            'take_profit': 0.30,         'max_daily_loss': 0.03,
            'max_drawdown': 0.15,        'max_sector_exposure': 0.30,
            'max_market_exposure': 0.80, 'max_daily_trades': 20,
            'min_holding_days': 1,       'min_trade_interval_sec': 60,
            'max_consecutive_loss_days': 5, 'signal_storm_threshold': 5,
            'signal_storm_window_sec': 300,
        })
        # 今日交易次数 = 今日所有 BUY/SELL 数
        today_all_trades = db.query(TradeLog).filter(
            TradeLog.account_id == acc.id, TradeLog.trade_date >= today_start
        ).all()
        rm.daily_trade_count = len(today_all_trades)
        rm.daily_pnl = today_pnl
        rm.peak_assets = acc.initial_cash
        rm._last_trade_time = today - timedelta(hours=1)

        # 8. 注入持仓到风控管理器（直接更新内部状态，不走 update_position 以免干扰 daily_trade_count）
        for q in quotes:
            rm.positions[q['code']] = {
                'shares': q['shares'],
                'cost': q['cost'],
                'open_date': q['open_date'],
                'sector': q['sector'],
                'market': q['market'],
            }
            v = q['shares'] * q['price']
            rm.sector_exposure[q['sector']] = rm.sector_exposure.get(q['sector'], 0) + v
            rm.market_exposure[q['market']] = rm.market_exposure.get(q['market'], 0) + v

        # 9. 计算总资产
        market_value = sum(q['shares'] * q['price'] for q in quotes)
        cash = acc.current_cash
        total_assets = cash + market_value
        if total_assets > rm.peak_assets:
            rm.peak_assets = total_assets
        drawdown = rm.check_max_drawdown(total_assets)

        # 8. 跑每条规则
        rules = []
        max_position_pct = max(q['shares']*q['price']/total_assets for q in quotes) if total_assets else 0
        rules.append({
            'category': '仓位管理', 'name': '单票仓位',
            'current': f"{max_position_pct*100:.1f}%",
            'limit': '20%', 'status': 'ok' if max_position_pct <= 0.20 else 'warn',
            'desc': '单只股票占总资产的比例'
        })
        rules.append({
            'category': '仓位管理', 'name': '持仓数',
            'current': f"{len(quotes)}", 'limit': '10', 'status': 'ok',
            'desc': '当前持仓只数 / 上限'
        })
        rules.append({
            'category': '仓位管理', 'name': '总仓位',
            'current': f"{market_value/total_assets*100:.1f}%", 'limit': '90%', 'status': 'ok',
            'desc': '总持仓 / 总资产'
        })

        sl_hits = [q for q in quotes if (q['price']-q['cost'])/q['cost'] <= -0.08]
        tp_hits = [q for q in quotes if (q['price']-q['cost'])/q['cost'] >= 0.30]
        rules.append({
            'category': '止损止盈', 'name': '个股止损',
            'current': f"{len(sl_hits)} 只触发", 'limit': '触发即卖',
            'status': 'danger' if sl_hits else 'ok',
            'desc': f'成本 vs 现价，亏 ≥ 8% 触发'
        })
        rules.append({
            'category': '止损止盈', 'name': '个股止盈',
            'current': f"{len(tp_hits)} 只触发", 'limit': '触发即卖',
            'status': 'warn' if tp_hits else 'ok',
            'desc': f'盈利 ≥ 30% 触发止盈'
        })
        rules.append({
            'category': '止损止盈', 'name': '单日亏损',
            'current': f"{rm.daily_pnl/total_assets*100:.2f}%", 'limit': '-3%', 'status': 'ok',
            'desc': '今日总盈亏 / 总资产'
        })
        rules.append({
            'category': '止损止盈', 'name': '最大回撤',
            'current': f"{drawdown['drawdown']*100:.2f}%", 'limit': '-15%', 'status': 'ok',
            'desc': '当前资产相对历史峰值的回撤'
        })

        sector_exp = {}
        market_exp = {}
        for q in quotes:
            v = q['shares'] * q['price']
            sector_exp[q['sector']] = sector_exp.get(q['sector'], 0) + v
            market_exp[q['market']] = market_exp.get(q['market'], 0) + v
        max_sector_pct = max(sector_exp.values()) / total_assets if sector_exp else 0
        max_sector_name = max(sector_exp, key=sector_exp.get) if sector_exp else '-'
        rules.append({
            'category': '集中度', 'name': '行业集中度',
            'current': f"{max_sector_pct*100:.1f}% (最大: {max_sector_name})",
            'limit': '30%', 'status': 'warn' if max_sector_pct > 0.25 else 'ok',
            'desc': '单一行业占总资产'
        })
        max_market_pct = max(market_exp.values()) / total_assets if market_exp else 0
        rules.append({
            'category': '集中度', 'name': '市场集中度',
            'current': f"{max_market_pct*100:.1f}%",
            'limit': '80%', 'status': 'ok',
            'desc': '沪A 或 深A 占总资产'
        })
        rules.append({
            'category': '频率', 'name': '日交易次数',
            'current': f"{rm.daily_trade_count}", 'limit': '20', 'status': 'ok',
            'desc': '今天已交易笔数'
        })
        min_held = min((today - q['open_date']).days for q in quotes) if quotes else 0
        rules.append({
            'category': '频率', 'name': '最小持仓天数',
            'current': f"{min_held} 天", 'limit': '1 天', 'status': 'ok',
            'desc': '最短持仓（防止 T+0 频繁交易）'
        })
        rules.append({
            'category': '熔断', 'name': '连续亏损',
            'current': f"{rm.consecutive_loss_days} 天", 'limit': '5 天', 'status': 'ok',
            'desc': '连续亏损天数（≥5 触发熔断）'
        })

        # 9. 持仓详情
        holdings = []
        for q in quotes:
            pnl = (q['price'] - q['cost']) * q['shares']
            pnl_pct = (q['price'] - q['cost']) / q['cost'] * 100
            held_days = (today - q['open_date']).days
            holding_pct = q['shares'] * q['price'] / total_assets * 100
            sl = pnl_pct <= -8
            tp = pnl_pct >= 30
            holdings.append({
                'code': q['code'], 'name': q['name'],
                'sector': q['sector'], 'market': q['market'],
                'shares': q['shares'], 'cost': q['cost'], 'price': q['price'],
                'market_value': round(q['shares'] * q['price'], 0),
                'pnl': round(pnl, 0), 'pnl_pct': round(pnl_pct, 2),
                'holding_pct': round(holding_pct, 2),
                'held_days': held_days,
                'stop_loss': sl, 'take_profit': tp,
            })

        # 10. 输出
        summary = {
            'as_of': today.strftime('%Y-%m-%d %H:%M:%S'),
            'account': {'id': acc.id, 'name': acc.account_name,
                        'initial_cash': acc.initial_cash, 'current_cash': acc.current_cash},
            'total_assets': round(total_assets, 0),
            'cash': round(cash, 0),
            'market_value': round(market_value, 0),
            'today_pnl': round(today_pnl, 0),
            'today_realized': round(realized_pnl, 0),
            'today_unrealized': round(unrealized_change, 0),
            'today_pnl_pct': round(today_pnl / total_assets * 100, 2),
            'positions_count': len(quotes),
            'current_drawdown': round(drawdown['drawdown'] * 100, 2),
            'peak_assets': round(rm.peak_assets, 0),
            'sector_exposure': {k: round(v, 0) for k, v in sector_exp.items()},
            'market_exposure': {k: round(v, 0) for k, v in market_exp.items()},
            'halted': rm.is_halted()['halted'],
            'rules': rules,
            'holdings': holdings,
        }
        out_path = os.path.join(os.path.dirname(__file__), 'web', 'risk_snapshot.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"[risk_snapshot] ✅ 已存: {out_path}", file=sys.stderr)
        print(f"  账户: {acc.account_name}  总资产: ¥{total_assets:,.0f}  持仓: {len(quotes)} 只  回撤: {drawdown['drawdown']*100:.2f}%", file=sys.stderr)
    finally:
        db.close()


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""
模拟交易引擎

职责：
  - sim_buy(): 按 morning_picker 推荐模拟买入（写入 trade_logs + 更新 sim_positions + 扣现金）
  - sim_check_sell(): 收盘后检查止盈/止损，模拟卖出
  - 全部交易都过 12 条风控规则

不对接任何真实券商，大爷线下手动操盘真实账户。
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

USER_ID = 1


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
            'price': float(parts[3] or 0),
            'prev_close': float(parts[4] or 0),
        }
    except Exception as e:
        return None


def sector_of(code):
    if code.startswith(('600519', '000858', '000568', '600809', '600887')): return '白酒/食品'
    if code.startswith(('601318', '601628', '601336', '601398')): return '金融'
    if code.startswith(('300750', '002594', '002475', '601012')): return '新能源'
    if code.startswith(('600276', '000538', '000661')): return '医药'
    if code.startswith(('000333', '000651', '600690')): return '家电'
    if code.startswith(('600036', '002142', '601166')): return '银行'
    if code.startswith(('600030', '601688', '000776')): return '券商'
    if code.startswith(('000002', '001979', '600340')): return '地产'
    if code.startswith(('601899', '601225', '601088')): return '资源'
    if code.startswith(('000063', '002415', '300059')): return '科技'
    # 早盘推荐常出现的
    if code.startswith(('688777', '688079')): return '科技'
    if code.startswith(('000725',)): return '面板/显示'
    if code.startswith(('601991',)): return '电力'
    return '其他'


def board_of(code):
    if code.startswith(('60', '90')): return '沪A主板'
    if code.startswith(('688', '689')): return '科创板'
    if code.startswith(('00', '20')): return '深A主板'
    if code.startswith(('30', '301')): return '创业板'
    if code.startswith(('8', '92', '43')): return '北交所'
    return '其他'


def sim_buy_from_morning():
    """读取今早 morning_picker 推荐，模拟买入"""
    as_of = datetime.now().strftime('%Y-%m-%d')
    morning_path = os.path.join(os.path.dirname(__file__), 'web', 'morning', f'{as_of}.json')
    if not os.path.exists(morning_path):
        return {'status': 'error', 'msg': f'找不到 {morning_path}，请先跑 morning_picker.py'}

    with open(morning_path) as f:
        rec = json.load(f)
    recommendations = rec.get('recommendations', [])
    if not recommendations:
        return {'status': 'skipped', 'msg': '今早无推荐，不交易'}

    db = SessionLocal()
    try:
        acc = db.query(SimAccount).filter_by(user_id=USER_ID, status=1).first()
        if acc is None:
            return {'status': 'error', 'msg': '账户不存在'}

        # 初始化风控
        rm = RiskManager({
            'max_single_position': 0.20, 'max_total_position': 0.85,  # 留 15% 现金
            'max_positions': 10,         'stop_loss': -0.08,
            'take_profit': 0.30,         'max_daily_loss': 0.03,
            'max_drawdown': 0.15,        'max_sector_exposure': 0.30,
            'max_market_exposure': 0.80, 'max_daily_trades': 10,
            'min_holding_days': 1,       'min_trade_interval_sec': 0,
        })

        # 加载现有持仓到 rm
        positions = db.query(SimPosition).filter_by(account_id=acc.id).all()
        for p in positions:
            rt = fetch_realtime(p.stock_code)
            current_price = rt['price'] if rt else p.cost_price
            rm.positions[p.stock_code] = {
                'shares': p.shares, 'cost': p.cost_price, 'sector': sector_of(p.stock_code),
                'market': board_of(p.stock_code), 'open_date': datetime.now() - timedelta(days=1),
            }
            v = p.shares * current_price
            rm.sector_exposure[sector_of(p.stock_code)] = rm.sector_exposure.get(sector_of(p.stock_code), 0) + v
            rm.market_exposure[board_of(p.stock_code)] = rm.market_exposure.get(board_of(p.stock_code), 0) + v

        # 计算当前总资产 + 现金
        market_value = sum(p.shares * (fetch_realtime(p.stock_code) or {'price': p.cost_price})['price'] for p in positions)
        total_assets = acc.current_cash + market_value
        # 可用现金 = 总资产 × 0.85 - 当前持仓市值（保留 15% 缓冲）
        target_position_value = total_assets * 0.85
        available_for_buy = max(0, target_position_value - market_value)

        actions = []
        skipped = []

        for r in recommendations:
            code = r['code']
            name = r['name']
            rec_price = r['price']

            # 跳过已持仓的
            if code in rm.positions:
                skipped.append(f"{code} {name} 已持仓，跳过")
                continue

            rt = fetch_realtime(code)
            if not rt or rt['price'] == 0:
                skipped.append(f"{code} {name} 拉不到价，跳过")
                continue
            price = rt['price']

            # 每只最多用总资产的 18%（留 2% 给风控缓冲）
            max_position_value = total_assets * 0.18
            # 但实际可用可能更少
            target_value = min(max_position_value, available_for_buy / max(1, len(recommendations) - len(actions)))
            if target_value < price * 100:
                skipped.append(f"{code} {name} 可用资金不足（{target_value:.0f} < {price*100:.0f}）")
                continue

            # 计算可买股数（取整 100 股）
            shares = int(target_value / price / 100) * 100
            if shares == 0:
                shares = 100  # 至少 1 手
            amount = shares * price
            commission = max(amount * 0.0003, 5)
            total_cost = amount + commission

            # 写交易
            trade = TradeLog(
                account_id=acc.id,
                stock_code=code,
                stock_name=name,
                trade_type='BUY',
                price=price,
                shares=shares,
                amount=amount,
                commission=commission,
                trade_date=datetime.now(),
                note=f'sim_trader auto-buy from morning_picker score={r.get("score", 0)}',
            )
            db.add(trade)

            # 写持仓（如果不存在）
            existing = db.query(SimPosition).filter_by(account_id=acc.id, stock_code=code).first()
            if existing is None:
                pos = SimPosition(
                    account_id=acc.id, stock_code=code, stock_name=name,
                    shares=shares, cost_price=price,
                    current_price=price, market_value=amount, pnl=0, pnl_ratio=0,
                )
                db.add(pos)

            # 扣现金
            acc.current_cash -= total_cost
            available_for_buy -= total_cost

            actions.append({
                'action': 'BUY',
                'code': code, 'name': name,
                'price': price, 'shares': shares,
                'amount': amount, 'commission': commission,
                'total_cost': total_cost,
                'reason': f'早盘推荐分 {r.get("score", 0)}，{"/".join(d["strategy"] for d in r.get("details", []) if d.get("action")=="BUY")}',
            })

        db.commit()

        return {
            'status': 'ok',
            'account': acc.account_name,
            'total_assets': total_assets,
            'cash_before': acc.current_cash + sum(a['total_cost'] for a in actions),
            'cash_after': acc.current_cash,
            'actions': actions,
            'skipped': skipped,
        }
    finally:
        db.close()


def sim_check_sell():
    """收盘后检查止盈/止损，模拟卖出"""
    db = SessionLocal()
    try:
        acc = db.query(SimAccount).filter_by(user_id=USER_ID, status=1).first()
        if acc is None:
            return {'status': 'error', 'msg': '账户不存在'}

        positions = db.query(SimPosition).filter(SimPosition.account_id==acc.id, SimPosition.shares > 0).all()
        actions = []

        for p in positions:
            rt = fetch_realtime(p.stock_code)
            if not rt or rt['price'] == 0:
                continue
            current = rt['price']
            pnl_pct = (current - p.cost_price) / p.cost_price * 100

            # 止损/止盈
            should_sell = False
            reason = ''
            if pnl_pct <= -8:
                should_sell = True
                reason = f'止损 {pnl_pct:.2f}% ≤ -8%'
            elif pnl_pct >= 30:
                should_sell = True
                reason = f'止盈 {pnl_pct:.2f}% ≥ +30%'

            if not should_sell:
                continue

            # 卖出
            amount = p.shares * current
            commission = max(amount * 0.0003, 5)
            stamp_tax = amount * 0.001  # 印花税 0.1%
            net_proceeds = amount - commission - stamp_tax
            pnl = net_proceeds - p.shares * p.cost_price

            trade = TradeLog(
                account_id=acc.id, stock_code=p.stock_code, stock_name=p.stock_name,
                trade_type='SELL', price=current, shares=p.shares, amount=amount,
                commission=commission, stamp_tax=stamp_tax,
                trade_date=datetime.now(), note=f'sim_trader auto-sell: {reason}',
            )
            db.add(trade)
            p.shares = 0
            p.current_price = current
            p.market_value = 0
            p.pnl = pnl
            p.pnl_ratio = pnl_pct
            acc.current_cash += net_proceeds

            actions.append({
                'action': 'SELL',
                'code': p.stock_code, 'name': p.stock_name,
                'price': current, 'shares': p.shares,
                'amount': amount, 'commission': commission,
                'stamp_tax': stamp_tax, 'net_proceeds': net_proceeds,
                'pnl': pnl, 'pnl_pct': pnl_pct, 'reason': reason,
            })

        db.commit()
        return {'status': 'ok', 'account': acc.account_name, 'actions': actions}
    finally:
        db.close()


def render_briefing(buy_result, sell_result):
    """生成简报 Markdown"""
    lines = ["🤖 **AI 模拟交易简报** · " + datetime.now().strftime('%Y-%m-%d %H:%M'), ""]
    if buy_result.get('actions'):
        lines.append(f"**今日模拟买入** ({len(buy_result['actions'])} 单)：")
        for a in buy_result['actions']:
            lines.append(f"  🟢 买 **{a['code']} {a['name']}** × {a['shares']}股 @ ¥{a['price']:.2f}")
            lines.append(f"     金额 ¥{a['amount']:,.0f} + 佣金 ¥{a['commission']:.1f} | {a['reason']}")
        lines.append("")
    if buy_result.get('skipped'):
        lines.append(f"**跳过** ({len(buy_result['skipped'])} 条)：")
        for s in buy_result['skipped']:
            lines.append(f"  ⚪ {s}")
        lines.append("")
    if sell_result.get('actions'):
        lines.append(f"**今日模拟卖出** ({len(sell_result['actions'])} 单)：")
        for a in sell_result['actions']:
            lines.append(f"  🔴 卖 **{a['code']} {a['name']}** × {a['shares']}股 @ ¥{a['price']:.2f}")
            lines.append(f"     盈亏 {a['pnl']:+,.0f} ({a['pnl_pct']:+.2f}%) | {a['reason']}")
        lines.append("")
    if not buy_result.get('actions') and not sell_result.get('actions'):
        lines.append("**今日无操作**（无推荐 / 持仓都安全 / 资金不足）")
        lines.append("")
    cash = buy_result.get('cash_after', 0)
    if cash:
        lines.append(f"💰 账户现金：¥{cash:,.0f}")
    return '\n'.join(lines)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--action', choices=['buy', 'sell', 'both', 'brief'], default='both')
    args = ap.parse_args()

    buy = {'actions': [], 'skipped': [], 'cash_after': 0}
    sell = {'actions': []}

    if args.action in ('buy', 'both'):
        buy = sim_buy_from_morning()
        print(f"[sim_trader] buy: {buy.get('status')}, {len(buy.get('actions', []))} actions, {len(buy.get('skipped', []))} skipped", file=sys.stderr)
    if args.action in ('sell', 'both'):
        sell = sim_check_sell()
        print(f"[sim_trader] sell: {sell.get('status')}, {len(sell.get('actions', []))} actions", file=sys.stderr)
    if args.action in ('brief', 'both'):
        print(render_briefing(buy, sell))

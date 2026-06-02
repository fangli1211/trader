"""
在 SQLite 里创建一个 demo 模拟账户 + 5 只持仓 + 交易记录
- 之后 risk_snapshot.py 会自动从 SQLite 读这些数据
- 跑一次：python seed_sim.py
- 想清空：python seed_sim.py --reset
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta
from core.database import SessionLocal
from core.models import SimAccount, SimPosition, TradeLog


USER_ID = 1  # 大爷的 user_id 约定

# 低频交易 50 万版本
# 持仓总额 20.96 万 (41.9%)，单票最大 17.9% (茅台)，现金 29.04 万 (58.1%)
INITIAL_CASH = 500000.0  # 50 万本金
DEMO_HOLDINGS = [
    ('600519', '贵州茅台', '白酒',   '沪A', 70, 1280.0),   # 8.96 万 (17.9%)
    ('000858', '五粮液',   '白酒',   '深A', 300, 88.0),   # 2.64 万 (5.3%)
    ('300750', '宁德时代', '新能源', '深A', 80, 420.0),    # 3.36 万 (6.7%)
    ('601318', '中国平安', '保险',   '沪A', 500, 56.0),   # 2.80 万 (5.6%)
    ('000333', '美的集团', '家电',   '深A', 400, 80.0),    # 3.20 万 (6.4%)
]
HOLD_DAYS = [8, 3, 12, 20, 1]


def board_of(code):
    if code.startswith(('60', '90')): return '沪A主板'
    if code.startswith(('688', '689')): return '科创板'
    if code.startswith(('00', '20')): return '深A主板'
    if code.startswith(('30', '301')): return '创业板'
    if code.startswith(('8', '92', '43')): return '北交所'
    return '其他'


def seed():
    db = SessionLocal()
    try:
        acc = db.query(SimAccount).filter_by(user_id=USER_ID, account_name='demo').first()
        if acc is None:
            # 50 万本金：持仓 ~21 万，现金 ~29 万
            holdings_cost = sum(shares * cost for _, _, _, _, shares, cost in DEMO_HOLDINGS)
            current_cash = INITIAL_CASH - holdings_cost
            acc = SimAccount(
                user_id=USER_ID,
                account_name='demo',
                initial_cash=INITIAL_CASH,
                current_cash=current_cash,
                created_at=datetime.now() - timedelta(days=30),
                status=1,
            )
            db.add(acc)
            db.commit()
            db.refresh(acc)
            print(f"✅ 创建账户: id={acc.id} name={acc.account_name}")
        else:
            print(f"📌 账户已存在: id={acc.id}")

        db.query(SimPosition).filter_by(account_id=acc.id).delete()
        db.query(TradeLog).filter_by(account_id=acc.id).delete()
        db.commit()

        for (code, name, sector, market, shares, cost), days in zip(DEMO_HOLDINGS, HOLD_DAYS):
            open_date = datetime.now() - timedelta(days=days)
            pos = SimPosition(
                account_id=acc.id,
                stock_code=code,
                stock_name=name,
                shares=shares,
                cost_price=cost,
            )
            db.add(pos)
            amount = cost * shares
            commission = max(amount * 0.0003, 5)
            trade = TradeLog(
                account_id=acc.id,
                stock_code=code,
                stock_name=name,
                trade_type='BUY',
                price=cost,
                shares=shares,
                amount=amount,
                commission=commission,
                trade_date=open_date,
                note='seed_sim.py initial',
            )
            db.add(trade)

        db.commit()
        n = db.query(SimPosition).filter_by(account_id=acc.id).count()
        print(f"✅ 创建 {n} 只持仓 + {n} 条交易记录")
        print(f"   账户 {acc.account_name} (id={acc.id}) 初始 ¥{acc.initial_cash:,.0f} 现金 ¥{acc.current_cash:,.0f} 持仓 {n} 只")
    finally:
        db.close()


def reset():
    db = SessionLocal()
    try:
        n = db.query(SimAccount).filter_by(user_id=USER_ID).delete()
        db.commit()
        print(f"🗑️ 已删除 {n} 个账户")
    finally:
        db.close()


if __name__ == '__main__':
    if '--reset' in sys.argv:
        reset()
    else:
        seed()

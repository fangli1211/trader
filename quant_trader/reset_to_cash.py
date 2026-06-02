#!/usr/bin/env python3
"""
一键清仓 + 重置账户到 50 万现金
- 清空 sim_positions
- 清空今日 trade_logs（保留 seed_sim 初始）
- sim_accounts.current_cash 重置为 50 万
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from core.database import SessionLocal
from core.models import SimAccount, SimPosition, TradeLog

USER_ID = 1
INITIAL_CASH = 500000.0

db = SessionLocal()
try:
    # 1. 清空 sim_positions
    n_pos = db.query(SimPosition).filter(SimPosition.account_id == USER_ID).delete()
    print(f"🗑️ 删除 {n_pos} 条持仓记录")

    # 2. 清空今日 trade_logs（保留 seed_sim 的）
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    n_today = db.query(TradeLog).filter(
        TradeLog.account_id == USER_ID,
        TradeLog.trade_date >= today_start,
    ).delete()
    print(f"🗑️ 删除今日 {n_today} 条交易记录（保留 seed_sim 初始的）")

    # 3. 重置账户现金
    acc = db.query(SimAccount).filter_by(user_id=USER_ID, status=1).first()
    if acc:
        acc.current_cash = INITIAL_CASH
        acc.initial_cash = INITIAL_CASH
        print(f"✅ 账户重置: initial=¥{acc.initial_cash:,.0f}, current=¥{acc.current_cash:,.0f}")
    else:
        acc = SimAccount(
            user_id=USER_ID, account_name='demo',
            initial_cash=INITIAL_CASH, current_cash=INITIAL_CASH,
            created_at=datetime.now(), status=1,
        )
        db.add(acc)
        print(f"✅ 创建新账户: ¥{INITIAL_CASH:,.0f}")

    db.commit()

    # 4. 验证
    pos_count = db.query(SimPosition).filter(SimPosition.account_id == USER_ID).count()
    cash = db.query(SimAccount).filter_by(user_id=USER_ID, status=1).first().current_cash
    print(f"\n📊 验证: 持仓 {pos_count} 只, 现金 ¥{cash:,.0f}")
    print(f"   系统状态: 空仓就绪 ✅")
finally:
    db.close()

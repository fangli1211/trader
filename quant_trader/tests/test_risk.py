"""
RiskManager v2.0 单元测试
覆盖：仓位/止损/止盈/回撤/集中度/频率/熔断/一键全检
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import datetime, timedelta
from risk.manager import RiskManager


def test_position_limit():
    """单票仓位限制"""
    rm = RiskManager({'max_single_position': 0.20})
    # 1 万资产，买 30 元股票 100 股 = 3000，占 30% → 超限
    r = rm.check_position_limit(10000, '600519', 100, 30)
    assert not r['allowed'], f"应被拒绝: {r}"
    # 2000 元 / 30 = 66 股 < 1 手，max_shares=0（无法开仓）
    assert r['max_shares'] == 0
    # 10000 资产买 60 股 30 块 = 1800，占 18% → OK
    r = rm.check_position_limit(10000, '600519', 60, 30)
    assert r['allowed']


def test_stop_loss_and_take_profit():
    """止损止盈"""
    rm = RiskManager({'stop_loss': -0.08, 'take_profit': 0.30})
    # 亏损 10% → 触发止损
    r = rm.check_stop_loss('X', 100, 90)
    assert r['triggered']
    # 盈利 35% → 触发止盈
    r = rm.check_take_profit('X', 100, 135)
    assert r['triggered']
    # 正常
    r = rm.check_stop_loss('X', 100, 95)
    assert not r['triggered']


def test_max_drawdown():
    """最大回撤"""
    rm = RiskManager({'max_drawdown': 0.15})
    rm.peak_assets = 100000
    # 当前 80000，回撤 20% → 触发
    r = rm.check_max_drawdown(80000)
    assert r['triggered']
    assert r['action'] == 'LIQUIDATE_ALL'
    # 当前 90000，回撤 10% → 不触发
    r = rm.check_max_drawdown(90000)
    assert not r['triggered']


def test_sector_concentration():
    """行业集中度"""
    rm = RiskManager({'max_sector_exposure': 0.30})
    rm.sector_exposure['白酒'] = 25000
    # 再加 5000（5%）→ 30% → 通过
    r = rm.check_sector_concentration('白酒', 5000, 100000)
    assert r['allowed']
    # 加 20000（20%）→ 45% → 拒绝
    r = rm.check_sector_concentration('白酒', 20000, 100000)
    assert not r['allowed']


def test_market_concentration():
    """市场集中度"""
    rm = RiskManager({'max_market_exposure': 0.80})
    rm.market_exposure['沪A'] = 700000
    # 再加 15 万（15%）→ 85% → 拒绝
    r = rm.check_market_concentration('沪A', 150000, 1000000)
    assert not r['allowed'], r
    # 加 5 万（5%）→ 75% → 通过
    r = rm.check_market_concentration('沪A', 50000, 1000000)
    assert r['allowed']


def test_trade_frequency():
    """日交易次数"""
    rm = RiskManager({'max_daily_trades': 20})
    rm.daily_trade_count = 20
    r = rm.check_trade_frequency()
    assert not r['allowed']


def test_holding_period():
    """最小持仓天数"""
    rm = RiskManager({'min_holding_days': 1})
    today = datetime(2026, 6, 2)
    # 今天开仓，明天卖 → 持仓 0 天 → 拒绝
    rm.positions['600519'] = {'shares': 100, 'cost': 100, 'open_date': today, 'sector': '', 'market': ''}
    r = rm.check_holding_period('600519', today)
    assert not r['allowed']
    # 后天卖 → 持仓 1 天 → OK
    r = rm.check_holding_period('600519', today + timedelta(days=2))
    assert r['allowed']


def test_signal_storm():
    """信号风暴"""
    rm = RiskManager({'signal_storm_threshold': 5, 'signal_storm_window_sec': 300})
    for _ in range(6):
        r = rm.check_signal_storm()
    assert r['triggered']
    assert rm.is_halted()['halted']


def test_consecutive_loss():
    """连续亏损熔断"""
    rm = RiskManager({'max_consecutive_loss_days': 3})
    rm.consecutive_loss_days = 0
    rm.check_consecutive_loss(-100)
    rm.check_consecutive_loss(-100)
    r = rm.check_consecutive_loss(-100)
    assert r['triggered']
    assert rm.is_halted()['halted']


def test_pre_trade_check_buy():
    """一键全检 - 买入"""
    rm = RiskManager({
        'max_single_position': 0.20, 'max_daily_loss': 0.03, 'max_drawdown': 0.15,
    })
    # 正常情况：通过
    r = rm.pre_trade_check(100000, '600519', 100, 100, 'BUY', sector='白酒', market='沪A')
    assert r['allowed'], r
    # 仓位超限：10000 资产买 100 股 * 30 = 3000 占 30% → 应被拒
    rm2 = RiskManager({'max_single_position': 0.20})
    r = rm2.pre_trade_check(10000, '600519', 100, 30, 'BUY')
    assert not r['allowed']


def test_pre_trade_check_sell_stop():
    """一键全检 - 卖出触发止损"""
    rm = RiskManager({'stop_loss': -0.08, 'min_holding_days': 1})
    rm.positions['600519'] = {
        'shares': 100, 'cost': 100, 'open_date': datetime(2026, 1, 1),
        'sector': '白酒', 'market': '沪A',
    }
    # 当前价 85（亏 15%）→ 止损触发，卖出应被允许
    r = rm.pre_trade_check(100000, '600519', 100, 85, 'SELL')
    assert r['allowed']


if __name__ == '__main__':
    tests = [
        test_position_limit, test_stop_loss_and_take_profit, test_max_drawdown,
        test_sector_concentration, test_market_concentration, test_trade_frequency,
        test_holding_period, test_signal_storm, test_consecutive_loss,
        test_pre_trade_check_buy, test_pre_trade_check_sell_stop,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✅ {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  ❌ {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  💥 {t.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print(f"\n{'='*40}")
    print(f"通过 {passed}/{len(tests)}")

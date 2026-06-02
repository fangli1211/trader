"""
盯盘模块单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from monitor.watcher import Monitor


def test_monitor_init():
    print("[1/5] test_monitor_init...")
    m = Monitor()
    assert m.watchlist == {}
    assert m.alerts == []
    assert m.price_cache == {}
    print("  ✅")


def test_add_watchlist():
    print("[2/5] test_add_watchlist...")
    m = Monitor()
    m.add_watchlist('000001.SZ', '平安银行', buy_price=10.0, sell_price=12.0)
    assert '000001.SZ' in m.watchlist
    assert m.watchlist['000001.SZ']['name'] == '平安银行'
    assert m.watchlist['000001.SZ']['buy_price'] == 10.0
    assert m.watchlist['000001.SZ']['sell_price'] == 12.0
    print("  ✅")


def test_remove_watchlist():
    print("[3/5] test_remove_watchlist...")
    m = Monitor()
    m.add_watchlist('000001.SZ', '平安银行')
    assert '000001.SZ' in m.watchlist
    m.remove_watchlist('000001.SZ')
    assert '000001.SZ' not in m.watchlist
    print("  ✅")


def test_price_alert():
    print("[4/5] test_price_alert...")
    m = Monitor()
    m.add_watchlist('000001.SZ', '平安银行', buy_price=10.0, sell_price=12.0)
    
    # 价格触及买入价
    alerts = m.check_alerts('000001.SZ', 9.9)
    assert len(alerts) > 0
    assert any(a['type'] == 'BUY_ALERT' for a in alerts)
    
    # 价格触及卖出价
    alerts = m.check_alerts('000001.SZ', 12.1)
    assert len(alerts) > 0
    assert any(a['type'] == 'SELL_ALERT' for a in alerts)
    
    # 正常价格
    alerts = m.check_alerts('000001.SZ', 11.0)
    assert len(alerts) == 0
    print("  ✅")


def test_get_status():
    print("[5/5] test_get_status...")
    m = Monitor()
    m.add_watchlist('000001.SZ', '平安银行', buy_price=10.0)
    
    status = m.get_watchlist_status({'000001.SZ': 11.5})
    assert '000001.SZ' in status
    assert status['000001.SZ']['current_price'] == 11.5
    
    alerts = m.get_recent_alerts()
    assert isinstance(alerts, list)
    
    m.clear_alerts()
    assert m.alerts == []
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("盯盘模块单元测试")
    print("=" * 60)
    test_monitor_init()
    test_add_watchlist()
    test_remove_watchlist()
    test_price_alert()
    test_get_status()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

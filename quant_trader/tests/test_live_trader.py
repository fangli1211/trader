"""
实盘交易模块单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from execution.live_trader import LiveTrader
from unittest.mock import MagicMock


def test_init():
    print("[1/8] test_init...")
    trader = LiveTrader()
    assert trader.broker_type == 'yonghe'
    assert trader.connected == False
    assert trader.positions == {}
    assert trader.cash == 0
    print("  ✅")


def test_custom_config():
    print("[2/8] test_custom_config...")
    config = {
        'broker_type': 'guotai',
        'commission_rate': 0.0002,
        'slippage_rate': 0.001
    }
    trader = LiveTrader(config)
    assert trader.broker_type == 'guotai'
    assert trader.commission_rate == 0.0002
    assert trader.slippage_rate == 0.001
    print("  ✅")


def test_calculate_slippage_buy():
    print("[3/8] test_calculate_slippage_buy...")
    trader = LiveTrader({'slippage_rate': 0.002})
    buy_price = trader.calculate_slippage(100.0, 'BUY')
    assert buy_price > 100.0
    assert abs(buy_price - 100.2) < 0.01
    print("  ✅")


def test_calculate_slippage_sell():
    print("[4/8] test_calculate_slippage_sell...")
    trader = LiveTrader({'slippage_rate': 0.002})
    sell_price = trader.calculate_slippage(100.0, 'SELL')
    assert sell_price < 100.0
    assert abs(sell_price - 99.8) < 0.01
    print("  ✅")


def test_buy_not_connected():
    print("[5/8] test_buy_not_connected...")
    trader = LiveTrader()
    result = trader.buy('000001.SZ', 10.0, 1000)
    assert result['success'] == False
    assert '未连接券商' in result['reason']
    print("  ✅")


def test_sell_not_connected():
    print("[6/8] test_sell_not_connected...")
    trader = LiveTrader()
    result = trader.sell('000001.SZ', 10.0, 1000)
    assert result['success'] == False
    assert '未连接券商' in result['reason']
    print("  ✅")


def test_buy_with_mock():
    print("[7/8] test_buy_with_mock...")
    trader = LiveTrader({'commission_rate': 0.0003, 'slippage_rate': 0.001})
    trader.cash = 1000000
    
    # Mock trader
    mock_trader = MagicMock()
    mock_trader.position = []
    mock_trader.balance = [{'可用金额': '999999', '总资产': '1000000', '市值': '1'}]
    mock_trader.buy.return_value = True
    trader.trader = mock_trader
    trader.connected = True
    
    result = trader.buy('000001.SZ', 10.0, 1000)
    assert result['success'] == True
    assert 'trade' in result
    trade = result['trade']
    assert trade['action'] == 'BUY'
    assert trade['stock_code'] == '000001.SZ'
    assert trade['shares'] >= 1000  # 向上取整到100的倍数
    assert trade['shares'] % 100 == 0  # 必须是100的倍数
    assert trade['price'] > 10.0  # 滑点价格
    assert trade['status'] == 'SUCCESS'
    print(f"  买入: {trade['shares']}股 @ {trade['price']:.2f}元")
    print("  ✅")


def test_sell_with_mock():
    print("[8/8] test_sell_with_mock...")
    trader = LiveTrader({'commission_rate': 0.0003, 'slippage_rate': 0.001})
    trader.cash = 1000000
    trader.positions = {'000001.SZ': {'shares': 1000, 'cost_price': 10.0, 'current_price': 12.0, 'market_value': 12000, 'pnl': 2000}}
    
    # Mock trader
    mock_trader = MagicMock()
    mock_trader.position = [{'证券代码': '000001.SZ', '可用余额': 1000, '成本价': 10.0, '现价': 12.0, '市值': 12000, '盈亏': 2000}]
    mock_trader.balance = [{'可用金额': '1019000', '总资产': '1031000', '市值': 12000}]
    mock_trader.buy.return_value = True
    trader.trader = mock_trader
    trader.connected = True
    
    result = trader.sell('000001.SZ', 12.0, 1000)
    assert result['success'] == True
    assert 'trade' in result
    trade = result['trade']
    assert trade['action'] == 'SELL'
    assert trade['stock_code'] == '000001.SZ'
    assert trade['pnl'] > 0  # 盈利
    assert trade['status'] == 'SUCCESS'
    print(f"  卖出: {trade['shares']}股 @ {trade['price']:.2f}元 盈亏:{trade['pnl']:+,.0f}元")
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("实盘交易模块单元测试")
    print("=" * 60)
    test_init()
    test_custom_config()
    test_calculate_slippage_buy()
    test_calculate_slippage_sell()
    test_buy_not_connected()
    test_sell_not_connected()
    test_buy_with_mock()
    test_sell_with_mock()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

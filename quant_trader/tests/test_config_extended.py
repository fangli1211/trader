"""
扩展配置单元测试 - 验证所有新增配置项
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.config import Config


def test_config_singleton():
    """测试单例模式"""
    print("[1/15] test_singleton...")
    config1 = Config()
    config2 = Config()
    assert config1 is config2
    print("  ✅")


def test_database_config():
    """测试数据库配置"""
    print("[2/15] test_database...")
    config = Config()
    db = config.database
    assert db.get('type') == 'mysql'
    assert db.get('host') == 'localhost'
    assert db.get('port') == 3306
    assert db.get('database') == 'quant_trader'
    print("  ✅")


def test_backtest_config():
    """测试回测配置"""
    print("[3/15] test_backtest...")
    config = Config()
    bt = config.backtest
    assert bt.get('initial_cash') == 1000000
    assert bt.get('commission') == 0.0003
    assert bt.get('slippage') == 0.001
    assert bt.get('benchmark') == '000300.SH'
    print("  ✅")


def test_trading_config():
    """测试交易风控配置"""
    print("[4/15] test_trading...")
    config = Config()
    t = config.trading
    assert t.get('max_single_position') == 0.20
    assert t.get('max_daily_loss') == 0.03
    assert t.get('stop_loss') == -0.08
    assert t.get('take_profit') == 0.20
    assert t.get('max_sector_exposure') == 0.30
    assert t.get('max_positions') == 10
    print("  ✅")


def test_strategy_config():
    """测试默认策略配置"""
    print("[5/15] test_strategy...")
    config = Config()
    s = config.strategy
    assert s.get('name') == 'ma_cross'
    params = s.get('params', {})
    assert params.get('short_window') == 5
    assert params.get('long_window') == 20
    print("  ✅")


def test_macd_config():
    """测试MACD策略配置"""
    print("[6/15] test_macd...")
    config = Config()
    m = config.macd
    assert m.get('fast_period') == 12
    assert m.get('slow_period') == 26
    assert m.get('signal_period') == 9
    assert m.get('min_periods') == 35
    print("  ✅")


def test_boll_config():
    """测试布林带策略配置"""
    print("[7/15] test_boll...")
    config = Config()
    b = config.boll
    assert b.get('period') == 20
    assert b.get('std_dev') == 2.0
    print("  ✅")


def test_rsi_config():
    """测试RSI策略配置"""
    print("[8/15] test_rsi...")
    config = Config()
    r = config.rsi
    assert r.get('period') == 14
    assert r.get('oversold') == 30
    assert r.get('overbought') == 70
    print("  ✅")


def test_momentum_config():
    """测试动量选股配置"""
    print("[9/15] test_momentum...")
    config = Config()
    m = config.momentum
    assert m.get('lookback_period') == 20
    assert m.get('hold_period') == 5
    assert m.get('top_n') == 10
    print("  ✅")


def test_selection_config():
    """测试选股条件配置"""
    print("[10/15] test_selection...")
    config = Config()
    s = config.selection
    assert s.get('min_market_cap') == 100
    assert s.get('max_market_cap') == 1000
    assert s.get('min_volume') == 50000
    assert s.get('max_pe') == 50
    assert s.get('max_pb') == 5
    assert s.get('min_rsi') == 30
    assert s.get('max_rsi') == 70
    print("  ✅")


def test_sentiment_config():
    """测试市场情绪配置"""
    print("[11/15] test_sentiment...")
    config = Config()
    s = config.sentiment
    assert s.get('macro_weight') == 0.30
    assert s.get('policy_weight') == 0.25
    assert s.get('market_sentiment_weight') == 0.25
    assert s.get('capital_weight') == 0.20
    assert s.get('score_threshold') == 0.60
    print("  ✅")


def test_live_config():
    """测试实盘交易配置"""
    print("[12/15] test_live...")
    config = Config()
    l = config.live
    assert l.get('broker_type') == 'yonghe'
    assert l.get('remote') == False
    assert l.get('api_host') == '127.0.0.1'
    assert l.get('api_port') == 9000
    assert l.get('commission_rate') == 0.0003
    assert l.get('slippage_rate') == 0.002
    assert l.get('auto_trade') == False
    assert l.get('trade_interval') == 30
    assert isinstance(l.get('watchlist'), list)
    print("  ✅")


def test_notify_config():
    """测试通知配置"""
    print("[13/15] test_notify...")
    config = Config()
    n = config.notify
    assert isinstance(n.get('qqbot'), dict)
    assert isinstance(n.get('email'), dict)
    assert n.get('alert_log_file') == './data/alerts.json'
    alerts = n.get('alert_levels', [])
    assert 'STOP_LOSS' in alerts
    assert 'TAKE_PROFIT' in alerts
    assert 'SELECTION' in alerts
    assert 'DAILY_REPORT' in alerts
    print("  ✅")


def test_system_config():
    """测试系统配置"""
    print("[14/15] test_system...")
    config = Config()
    s = config.system
    assert s.get('timezone') == 'Asia/Shanghai'
    assert s.get('pid_file') == './data/quant.pid'
    assert s.get('state_dir') == './data/state'
    print("  ✅")


def test_get_strategy_params():
    """测试策略参数获取"""
    print("[15/15] test_get_strategy_params...")
    config = Config()
    
    # MA交叉
    params = config.get_strategy_params('ma_cross')
    assert params.get('short_window') == 5
    assert params.get('long_window') == 20
    
    # MACD
    params = config.get_strategy_params('macd')
    assert params.get('fast_period') == 12
    assert params.get('slow_period') == 26
    
    # 布林带
    params = config.get_strategy_params('boll')
    assert params.get('period') == 20
    assert params.get('std_dev') == 2.0
    
    # RSI
    params = config.get_strategy_params('rsi')
    assert params.get('period') == 14
    assert params.get('oversold') == 30
    
    # 动量
    params = config.get_strategy_params('momentum')
    assert params.get('lookback_period') == 20
    
    # 未知策略
    params = config.get_strategy_params('unknown')
    assert params == {}
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("扩展配置单元测试")
    print("=" * 60)
    test_config_singleton()
    test_database_config()
    test_backtest_config()
    test_trading_config()
    test_strategy_config()
    test_macd_config()
    test_boll_config()
    test_rsi_config()
    test_momentum_config()
    test_selection_config()
    test_sentiment_config()
    test_live_config()
    test_notify_config()
    test_system_config()
    test_get_strategy_params()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

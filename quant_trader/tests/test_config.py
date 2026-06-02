"""
配置模块单元测试
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.config import Config
import yaml


def test_config_singleton():
    print("[1/4] test_config_singleton...")
    # Config是单例
    c1 = Config()
    c2 = Config()
    assert c1 is c2
    print("  ✅")


def test_config_properties():
    print("[2/4] test_config_properties...")
    c = Config()
    # 回测配置
    assert 'initial_cash' in c.backtest
    assert c.backtest['initial_cash'] == 1000000
    assert 'commission' in c.backtest
    # 策略配置
    assert 'name' in c.strategy
    assert c.strategy['name'] == 'ma_cross'
    # 数据库配置
    assert c.database['host'] == 'localhost'
    assert c.database['port'] == 3306
    print("  ✅")


def test_config_get():
    print("[3/4] test_config_get...")
    c = Config()
    # 层级获取
    val = c.get('backtest.initial_cash')
    assert val == 1000000
    # 不存在返回默认值
    val = c.get('nonexistent.key', 'default')
    assert val == 'default'
    print("  ✅")


def test_config_trading():
    print("[4/4] test_config_trading...")
    c = Config()
    assert c.trading['max_single_position'] == 0.2
    assert c.trading['stop_loss'] == -0.08
    assert c.trading['max_daily_loss'] == 0.03
    # 数据配置
    assert c.data_cfg['source'] == 'akshare'
    # 日志配置
    assert c.logging_cfg['level'] == 'INFO'
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("配置模块单元测试")
    print("=" * 60)
    test_config_singleton()
    test_config_properties()
    test_config_get()
    test_config_trading()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

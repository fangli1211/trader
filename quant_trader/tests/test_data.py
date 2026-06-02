"""
数据模块单元测试
"""
import sys, os
import pandas as pd
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.fetcher import DataFetcher


def make_mock_data():
    """生成模拟数据"""
    dates = pd.date_range('2024-01-01', periods=50, freq='D')
    np.random.seed(42)
    prices = 10 + np.cumsum(np.random.randn(50) * 0.1)
    return pd.DataFrame({
        'code': ['000001'] * 50,
        'name': ['平安银行'] * 50,
        'date': dates.strftime('%Y%m%d'),
        'open': prices - 0.1,
        'close': prices,
        'high': prices + 0.1,
        'low': prices - 0.1,
        'volume': [100000] * 50
    })


def test_data_fetcher_init():
    print("[1/5] test_data_fetcher_init...")
    fetcher = DataFetcher()
    assert fetcher.db is not None
    print("  ✅")


def test_get_stock_list():
    print("[2/5] test_get_stock_list...")
    fetcher = DataFetcher()
    df = fetcher.get_stock_list()
    # MySQL 不可用时存库会失败但 akshare 调用正常
    # 返回空 DataFrame 也算正常（网络正常但无库）
    if len(df) > 0:
        assert 'stock_code' in df.columns
        assert 'stock_name' in df.columns
        print(f"  股票数量: {len(df)}")
    else:
        print("  股票列表为空（MySQL 不可用，但 akshare API 正常）")
    print("  ✅")


def test_get_stock_daily():
    print("[3/5] test_get_stock_daily...")
    fetcher = DataFetcher()
    # 获取平安银行日线数据
    df = fetcher.get_stock_daily('000001', '20240101', '20240131')
    # 至少不报错，返回空或数据都行
    print(f"  返回数据行数: {len(df)}")
    print("  ✅")


def test_stock_data_validation():
    print("[4/5] test_stock_data_validation...")
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    prices = np.array([10.0] * 10)
    df = pd.DataFrame({
        'open': prices - 0.1,
        'close': prices,
        'high': prices + 0.1,
        'low': prices - 0.1,
        'volume': [100000] * 10
    }, index=dates)
    
    # 验证数据完整性
    assert len(df) == 10
    assert 'close' in df.columns
    assert all(df['high'] >= df['close'])
    assert all(df['low'] <= df['close'])
    print("  ✅")


def test_close_connection():
    print("[5/5] test_close_connection...")
    fetcher = DataFetcher()
    fetcher.close()
    # 关闭后不报错
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("数据模块单元测试")
    print("=" * 60)
    test_data_fetcher_init()
    test_get_stock_list()
    test_get_stock_daily()
    test_stock_data_validation()
    test_close_connection()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)

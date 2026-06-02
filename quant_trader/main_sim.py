"""
模拟交易主程序
"""
import sys
import os
import pandas as pd
from datetime import datetime, timedelta
from config.config import Config
from strategy.ma_cross import MACrossStrategy
from execution.simulator import SimEngine
from data.fetcher import DataFetcher

# 添加项目路径到系统路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run_simulation():
    """运行模拟交易"""
    config = Config()
    strategy_config = config.strategy.get('params', {})
    sim_config = config.backtest
    
    # 创建策略
    strategy = MACrossStrategy(strategy_config)
    
    # 创建模拟引擎
    engine = SimEngine(strategy, account_id=1, config=sim_config)
    
    # 获取数据
    print("正在获取数据...")
    fetcher = DataFetcher()
    
    # 获取股票列表
    stock_list_df = fetcher.get_stock_list()
    print(f"共获取 {len(stock_list_df)} 只股票")
    
    # 准备模拟数据
    stock_data = {}
    dates_range = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    end_date = datetime.now().strftime("%Y-%m-%d")
    
    # 只取前几只股票做演示
    demo_stocks = stock_list_df.head(5)
    
    for _, stock in demo_stocks.iterrows():
        stock_code = stock['stock_code']
        try:
            df = fetcher.get_stock_daily(stock_code, dates_range, end_date)
            if not df.empty:
                df.index = pd.to_datetime(df['date'])
                stock_data[stock_code] = df
                print(f"获取 {stock_code} 数据完成，共 {len(df)} 条记录")
        except Exception as e:
            print(f"获取 {stock_code} 数据失败: {e}")
    
    if not stock_data:
        print("没有获取到数据，请检查网络连接")
        return
    
    # 运行模拟
    print("\n开始模拟交易...")
    engine.run_simulation(stock_data)
    
    # 获取绩效
    performance = engine.get_performance()
    print("\n=== 模拟交易结果 ===")
    print(f"总收益率: {performance.get('total_return', 0):.2f}%")
    print(f"年化收益率: {performance.get('annual_return', 0):.2f}%")
    print(f"最大回撤: {performance.get('max_drawdown', 0):.2f}%")
    print(f"夏普比率: {performance.get('sharpe_ratio', 0):.2f}")
    print(f"总交易次数: {performance.get('total_trades', 0)}")
    
    # 获取当前持仓
    prices = {}
    for stock_code, data in stock_data.items():
        if not data.empty:
            prices[stock_code] = data.iloc[-1]['close']
    
    holdings = engine.get_current_holdings(prices)
    if holdings:
        print("\n=== 当前持仓 ===")
        for stock_code, pos in holdings.items():
            print(f"{pos['stock_code']} {pos['shares']}股 "
                  f"成本:{pos['cost_price']:.2f} 当前:{pos['current_price']:.2f} "
                  f"盈亏:{pos['pnl']:+,.0f}元 ({pos['pnl_pct']:+.2f}%)")
    
    # 获取交易历史
    trade_history = engine.get_trade_history()
    print(f"\n=== 交易记录 ===")
    for trade in trade_history:
        print(f"{trade['date']} {trade['action']} {trade['stock_code']} "
              f"{trade['shares']}股 @ {trade['price']:.2f}元")
    
    print("\n模拟交易完成！")


if __name__ == "__main__":
    run_simulation()

"""
回测主程序 - 支持配置化策略选择
用法:
    python main_backtest.py                  # 使用配置文件中默认策略
    python main_backtest.py --strategy macd  # 指定策略
    python main_backtest.py --stock 600519   # 指定单只股票
    python main_backtest.py --days 180       # 指定回测天数
"""
import sys
import os
import argparse
import pandas as pd
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.config import Config
from strategy.ma_cross import MACrossStrategy
from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy
from strategy.momentum import MomentumStrategy
from backtest.engine import BacktestEngine
from data.fetcher import DataFetcher


STRATEGY_MAP = {
    'ma_cross': MACrossStrategy,
    'macd': MACDStrategy,
    'boll': BollStrategy,
    'rsi': RSIStrategy,
    'momentum': MomentumStrategy,
}


def load_strategy(config, strategy_name):
    """加载策略"""
    if strategy_name not in STRATEGY_MAP:
        raise ValueError(f"未知策略: {strategy_name}\n"
                        f"可选: {', '.join(STRATEGY_MAP.keys())}")
    
    cls = STRATEGY_MAP[strategy_name]
    params = config.get_strategy_params(strategy_name)
    return cls(params)


def run_backtest(strategy_name=None, stock_code=None, days=365):
    """运行回测"""
    config = Config()
    
    # 确定策略
    if strategy_name is None:
        strategy_name = config.strategy.get('name', 'ma_cross')
    
    strategy = load_strategy(config, strategy_name)
    backtest_config = config.backtest
    
    print("=" * 60)
    print(f"Quant Trader 回测引擎")
    print("=" * 60)
    print(f"策略: {strategy_name}")
    print(f"回测天数: {days}")
    print(f"手续费: {backtest_config.get('commission', 0.0003):.4f}")
    print(f"滑点: {backtest_config.get('slippage', 0.001):.4f}")
    print(f"初始资金: {backtest_config.get('initial_cash', 1000000):,.0f}元")
    print("=" * 60)
    
    # 获取数据
    print("\n正在获取数据...")
    fetcher = DataFetcher()
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    
    stock_data = {}
    
    if stock_code:
        # 单只股票
        print(f"获取 {stock_code} 数据...")
        try:
            df = fetcher.get_stock_daily(stock_code, start_date, end_date)
            if df is not None and not df.empty:
                df.index = pd.to_datetime(df['date'])
                stock_data[stock_code] = df
                print(f"  ✅ {len(df)} 条记录")
            else:
                print(f"  ⚠️  {stock_code} 无数据")
        except Exception as e:
            print(f"  ❌ {stock_code} 获取失败: {e}")
    else:
        # 多只股票 - 按选股条件筛选
        print("获取股票列表...")
        stock_list_df = fetcher.get_stock_list()
        if stock_list_df.empty:
            print("获取股票列表失败")
            return
        
        print(f"共 {len(stock_list_df)} 只股票，筛选前 {min(5, len(stock_list_df))} 只...")
        selected = stock_list_df.head(min(5, len(stock_list_df)))
        
        for _, stock in selected.iterrows():
            code = stock['stock_code']
            try:
                df = fetcher.get_stock_daily(code, start_date, end_date)
                if df is not None and not df.empty:
                    df.index = pd.to_datetime(df['date'])
                    stock_data[code] = df
                    print(f"  ✅ {code}: {len(df)} 条")
                else:
                    print(f"  ⚠️ {code}: 无数据")
            except Exception as e:
                print(f"  ❌ {code}: {e}")
    
    if not stock_data:
        print("\n❌ 没有获取到数据，请检查网络或日期范围")
        return
    
    # 运行回测
    print(f"\n开始回测 {len(stock_data)} 只股票...")
    engine = BacktestEngine(strategy, backtest_config)
    engine.run_backtest(stock_data)
    
    # 输出结果
    performance = engine.get_performance()
    print("\n" + "=" * 60)
    print("回测结果")
    print("=" * 60)
    print(f"总收益率:     {performance.get('total_return', 0):>10.2f}%")
    print(f"年化收益率:   {performance.get('annual_return', 0):>10.2f}%")
    print(f"最大回撤:     {performance.get('max_drawdown', 0):>10.2f}%")
    print(f"夏普比率:     {performance.get('sharpe_ratio', 0):>10.2f}")
    print(f"胜率:         {performance.get('win_rate', 0):>10.2f}%")
    print(f"总交易次数:   {performance.get('total_trades', 0):>10d}")
    
    # 盈亏比
    profit_loss = performance.get('profit_loss_ratio', 0)
    if profit_loss > 0:
        print(f"盈亏比:       {profit_loss:>10.2f}")
    
    # 交易记录
    trade_history = engine.get_trade_history()
    if trade_history:
        print(f"\n交易记录 ({len(trade_history)} 笔):")
        print("-" * 60)
        for trade in trade_history[:20]:  # 最多显示20条
            print(f"  {trade['date']} {trade['action']:>4s} "
                  f"{trade['stock_code']} {trade['shares']}股 "
                  f"@ {trade['price']:.2f}")
        if len(trade_history) > 20:
            print(f"  ... 共 {len(trade_history)} 笔交易，显示前20笔")
    
    print("\n" + "=" * 60)
    print("回测完成！")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description='Quant Trader 回测引擎')
    parser.add_argument('--strategy', type=str, default=None,
                       help='策略名称: ma_cross/macd/boll/rsi/momentum')
    parser.add_argument('--stock', type=str, default=None,
                       help='股票代码（单只回测）')
    parser.add_argument('--days', type=int, default=365,
                       help='回测天数（默认365）')
    args = parser.parse_args()
    
    run_backtest(
        strategy_name=args.strategy,
        stock_code=args.stock,
        days=args.days
    )


if __name__ == "__main__":
    main()

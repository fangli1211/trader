"""
实盘交易主程序
使用 easytrader 连接券商
"""
import sys
import os
import time
import logging
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.config import Config
from strategy.ma_cross import MACrossStrategy
from strategy.macd_strategy import MACDStrategy
from strategy.boll_strategy import BollStrategy
from strategy.rsi_strategy import RSIStrategy
from strategy.momentum import MomentumStrategy
from backtest.engine import BacktestEngine
from execution.simulator import SimEngine
from execution.live_trader import LiveTrader
from selection.condition_selection import ConditionSelector
from selection.market_sentiment import SentimentAnalyzer
from risk.manager import RiskManager
from monitor.watcher import Monitor
from notify.notifier import Notifier
from utils.report_generator import ReportGenerator
from data.fetcher import DataFetcher

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_strategy(config):
    """加载策略 - 支持多策略"""
    strategy_config = config.strategy.get('params', {})
    strategy_name = config.strategy.get('name', 'ma_cross')
    
    strategies = {
        'ma_cross': MACrossStrategy,
        'macd': MACDStrategy,
        'boll': BollStrategy,
        'rsi': RSIStrategy,
    }
    
    if strategy_name in strategies:
        return strategies[strategy_name](strategy_config)
    elif strategy_name == 'momentum':
        return MomentumStrategy(strategy_config)
    else:
        raise ValueError(f"未知策略: {strategy_name}")


def is_trading_time(now: datetime) -> bool:
    """判断是否在交易时间"""
    hour, minute = now.hour, now.minute
    weekday = now.weekday()
    
    # 周末不交易
    if weekday >= 5:
        return False
    
    # 上午交易 9:30-11:30
    if hour == 9 and 30 <= minute <= 59:
        return True
    if hour == 10:
        return True
    if hour == 11 and minute <= 30:
        return True
    
    # 下午交易 13:00-15:00
    if hour == 13 or hour == 14:
        return True
    if hour == 15 and minute == 0:
        return False  # 15:00 收盘
    
    return False


def run_live():
    """实盘运行主循环"""
    config = Config()
    live_config = config.get('live', {})
    
    # 初始化各模块
    strategy = load_strategy(config)
    risk_mgr = RiskManager(config.risk_cfg)
    monitor = Monitor()
    notifier = Notifier(config.get('notify', {}))
    selector = ConditionSelector()
    sentiment = SentimentAnalyzer()
    reporter = ReportGenerator()
    fetcher = DataFetcher()
    
    # 连接实盘交易器
    live_trader = LiveTrader(config.get('live', {}))
    if not live_trader.connect():
        logger.warning("实盘交易器连接失败，使用模拟模式")
        live_trader = None
    
    # 添加自选股
    watchlist = live_config.get('watchlist', [])
    for stock in watchlist:
        monitor.add_watchlist(stock.get('code', ''), stock.get('name', ''))
    
    # 初始化选股数据缓存
    last_selection_date = None
    
    logger.info("=" * 60)
    logger.info("实盘交易系统启动")
    logger.info("=" * 60)
    logger.info(f"策略: {strategy.name}")
    logger.info(f"自选股: {len(monitor.watchlist)} 只")
    if live_trader:
        logger.info(f"券商: {live_trader.broker_type}")
        logger.info(f"可用资金: {live_trader.cash:,.0f}元")
    logger.info("=" * 60)
    
    while True:
        now = datetime.now()
        
        if is_trading_time(now):
            try:
                # 获取自选股行情
                prices = {}
                for stock_code in monitor.watchlist:
                    try:
                        df = fetcher.get_stock_realtime(stock_code)
                        if df is not None and not df.empty:
                            row = df.iloc[0]
                            prices[stock_code] = {
                                'price': float(row.get('price', 0)),
                                'volume': float(row.get('volume', 0))
                            }
                            monitor.check_alerts(stock_code, prices[stock_code]['price'])
                    except Exception as e:
                        logger.warning(f"获取 {stock_code} 行情失败: {e}")
                
                # 检查止损/止盈
                if prices:
                    for stock_code, price in prices.items():
                        if stock_code in risk_mgr.positions:
                            result = risk_mgr.check_stop_loss(
                                stock_code,
                                risk_mgr.positions[stock_code]['cost'],
                                price
                            )
                            if result['triggered']:
                                notifier.alert('STOP_LOSS', stock_code,
                                            f"触发止损: {result['reason']}")
                                
                            take_result = risk_mgr.check_take_profit(
                                stock_code,
                                risk_mgr.positions[stock_code]['cost'],
                                price
                            )
                            if take_result['triggered']:
                                notifier.alert('TAKE_PROFIT', stock_code,
                                            f"触发止盈: {take_result['reason']}")
                
                # 选股 (每天开盘后执行一次)
                today = now.strftime('%Y-%m-%d')
                if today != last_selection_date and now.hour == 9 and now.minute == 35:
                    logger.info("开始选股...")
                    stock_list = fetcher.get_stock_list()
                    if not stock_list.empty:
                        stock_codes = stock_list['stock_code'].tolist()
                        stock_data = {}
                        
                        # 获取候选股票数据
                        end_date = now.strftime('%Y-%m-%d')
                        start_date = (now - timedelta(days=60)).strftime('%Y-%m-%d')
                        for code in stock_codes[:20]:  # 只取前20只
                            try:
                                df = fetcher.get_stock_daily(code, start_date, end_date)
                                if not df.empty:
                                    stock_data[code] = df
                            except:
                                continue
                        
                        if stock_data:
                            selection_result = selector.run_selection(stock_data)
                            sentiment_result = sentiment.calculate_composite_score(
                                macro_score=0.5,
                                policy_score=0.3,
                                sentiment_score=0.4,
                                capital_score=0.2
                            )
                            
                            selected = selection_result.get('selected_stocks', [])
                            if selected:
                                logger.info(f"选股结果: {selected}")
                                logger.info(f"市场评分: {sentiment_result['composite_score']:.2f} ({sentiment_result['level']})")
                                notifier.alert('SELECTION', '选股', 
                                            f"选出 {len(selected)} 只股票\n{selected[:5]}")
                            
                            last_selection_date = today
                    
            except Exception as e:
                logger.error(f"交易循环异常: {e}")
                import traceback
                traceback.print_exc()
        
        # 非交易时间也定期检查持仓和生成日报
        if now.hour == 15 and now.minute == 5 and last_selection_date != now.strftime('%Y-%m-%d'):
            try:
                logger.info("生成收盘报告...")
                if live_trader:
                    portfolio = live_trader.get_portfolio()
                    report = reporter.generate_daily_report({
                        'cash': portfolio['cash'],
                        'get_current_holdings': lambda _: {
                            code: {**pos, 'current_price': pos.get('current_price', 0), 
                                   'market_value': pos.get('market_value', 0),
                                   'pnl': pos.get('pnl', 0), 'pnl_pct': pos.get('pnl_pct', 0)}
                            for code, pos in portfolio['positions']
                        },
                        'initial_cash': portfolio['total_assets'] - portfolio['market_value'] + portfolio['cash'],
                        'nav_history': []
                    }, {p['stock_code']: p['current_price'] for p in portfolio['positions']})
                    logger.info(f"总资产: {report['total_assets']:,.0f}元")
                    logger.info(f"今日盈亏: {report['daily_pnl']:+,.0f}元")
                    notifier.alert('DAILY_REPORT', '收盘报告',
                                f"总资产: {report['total_assets']:,.0f}元\n"
                                f"今日盈亏: {report['daily_pnl']:+,.0f}元")
            except Exception as e:
                logger.error(f"收盘报告生成失败: {e}")
        
        time.sleep(30)  # 30秒轮询


if __name__ == "__main__":
    run_live()

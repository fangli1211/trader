"""
回测引擎
事件驱动架构，与实盘共用策略代码
"""
import pandas as pd
import numpy as np
from datetime import datetime
from config.config import Config
from strategy.base_strategy import StrategyBase


class BacktestEngine:
    """回测引擎"""
    
    def __init__(self, strategy: StrategyBase, config: dict = None):
        self.config = config or {}
        self.strategy = strategy
        self.initial_cash = self.config.get('initial_cash', 1000000)
        self.commission_rate = self.config.get('commission', 0.0003)
        self.slippage_rate = self.config.get('slippage', 0.001)
        self.stamp_tax_rate = 0.001  # 印花税
        
        # 账户状态
        self.cash = self.initial_cash
        self.positions = {}  # {stock_code: {'shares': int, 'cost': float}}
        self.trade_history = []  # 交易记录
        self.nav_history = []  # 净值历史
        self.benchmark_nav = []  # 基准净值
        
    def initialize(self):
        """初始化"""
        self.strategy.initialize()
        print(f"回测初始化完成，初始资金：{self.initial_cash:,.0f}元")
    
    def _calculate_commission(self, amount: float) -> float:
        """计算交易佣金"""
        return max(amount * self.commission_rate, 5.0)  # 最低5元
    
    def _calculate_slippage(self, price: float, action: str) -> float:
        """计算滑点"""
        if action == 'BUY':
            return price * (1 + self.slippage_rate)
        else:
            return price * (1 - self.slippage_rate)
    
    def _execute_trade(self, signal: dict, current_price: float):
        """执行交易"""
        action = signal['action']
        stock_code = signal['stock_code']
        price = self._calculate_slippage(current_price, action)
        
        # 计算股数（A股最小单位100股）
        if action == 'BUY':
            max_shares = int((self.cash * 0.2) / (price * 1.01))  # 单票最多20%仓位
            shares = max(100, (max_shares // 100) * 100)  # 取整到100股
            amount = shares * price
            commission = self._calculate_commission(amount)
            total_cost = amount + commission
            
            if total_cost <= self.cash:
                # 买入
                if stock_code in self.positions:
                    # 计算新的成本价
                    old_shares = self.positions[stock_code]['shares']
                    old_cost = self.positions[stock_code]['cost']
                    total_shares = old_shares + shares
                    total_cost_basis = old_shares * old_cost + shares * price
                    self.positions[stock_code]['shares'] = total_shares
                    self.positions[stock_code]['cost'] = total_cost_basis / total_shares
                else:
                    self.positions[stock_code] = {
                        'shares': shares,
                        'cost': price
                    }
                
                self.cash -= total_cost
                
                # 记录交易
                trade = {
                    'date': signal.get('date'),
                    'stock_code': stock_code,
                    'action': 'BUY',
                    'price': price,
                    'shares': shares,
                    'amount': amount,
                    'commission': commission,
                    'reason': signal.get('reason', '')
                }
                self.trade_history.append(trade)
                
                print(f"[{signal.get('date', '')}] 买入 {stock_code} {shares}股 @ {price:.2f}元")
        
        elif action == 'SELL':
            if stock_code in self.positions:
                shares = self.positions[stock_code]['shares']
                amount = shares * price
                commission = self._calculate_commission(amount)
                stamp_tax = amount * self.stamp_tax_rate  # 卖出收印花税
                net_proceeds = amount - commission - stamp_tax
                
                # 卖出
                self.positions[stock_code]['shares'] = 0
                self.cash += net_proceeds
                
                # 计算盈亏
                pnl = net_proceeds - shares * self.positions[stock_code]['cost']
                pnl_pct = (pnl / (shares * self.positions[stock_code]['cost'])) * 100
                
                # 记录交易
                trade = {
                    'date': signal.get('date'),
                    'stock_code': stock_code,
                    'action': 'SELL',
                    'price': price,
                    'shares': shares,
                    'amount': amount,
                    'commission': commission,
                    'stamp_tax': stamp_tax,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'reason': signal.get('reason', '')
                }
                self.trade_history.append(trade)
                
                print(f"[{signal.get('date', '')}] 卖出 {stock_code} {shares}股 @ {price:.2f}元 盈亏:{pnl:+,.0f}元 ({pnl_pct:+.2f}%)")
                
                # 清理空仓位
                if self.positions[stock_code]['shares'] == 0:
                    del self.positions[stock_code]
    
    def _calculate_portfolio_value(self, prices: dict) -> float:
        """计算总资产"""
        portfolio_value = self.cash
        for stock_code, position in self.positions.items():
            if stock_code in prices:
                portfolio_value += position['shares'] * prices[stock_code]
        return portfolio_value
    
    def run_backtest(self, stock_data: dict, benchmark_data: pd.DataFrame = None):
        """
        运行回测
        :param stock_data: {stock_code: DataFrame} 股票数据字典
        :param benchmark_data: 基准数据 DataFrame
        """
        self.initialize()
        
        # 获取所有日期
        all_dates = set()
        for data in stock_data.values():
            all_dates.update(data.index)
        all_dates = sorted(list(all_dates))
        
        # 初始化净值
        nav = self.initial_cash / self.initial_cash  # 初始净值为1
        
        for date in all_dates:
            # 获取当日价格
            prices = {}
            for stock_code, data in stock_data.items():
                if date in data.index:
                    prices[stock_code] = data.loc[date, 'close']
            
            # 计算总资产净值
            portfolio_value = self._calculate_portfolio_value(prices)
            nav = portfolio_value / self.initial_cash
            self.nav_history.append({
                'date': date,
                'nav': nav,
                'portfolio_value': portfolio_value
            })
            
            # 生成策略信号
            for stock_code, data in stock_data.items():
                if date in data.index:
                    # 获取到当前日期的数据
                    current_data = data.loc[:date].copy()
                    current_data.attrs['stock_code'] = stock_code  # 注入 stock_code
                    # 兼容两种 on_bar 签名：on_bar(data) 或 on_bar(data, index)
                    import inspect
                    try:
                        sig = inspect.signature(self.strategy.on_bar)
                        if len(sig.parameters) >= 2:  # data, index
                            signals = self.strategy.on_bar(current_data, date)
                        else:
                            signals = self.strategy.on_bar(current_data)
                    except (TypeError, ValueError):
                        signals = self.strategy.on_bar(current_data)
                    
                    # 执行交易
                    for signal in signals:
                        # 修正 signal 里的 stock_code（策略可能没正确填）
                        signal['stock_code'] = stock_code
                        signal['date'] = date
                        self._execute_trade(signal, prices[stock_code])
        
        print(f"\n回测完成！最终净值：{nav:.3f}")
    
    def get_performance(self) -> dict:
        """计算绩效指标"""
        if not self.nav_history:
            return {}
        
        nav_series = pd.Series([nav['nav'] for nav in self.nav_history])
        dates = [nav['date'] for nav in self.nav_history]
        
        # 总收益率
        total_return = (nav_series.iloc[-1] / nav_series.iloc[0] - 1) * 100
        
        # 年化收益率
        d0 = pd.to_datetime(dates[0])
        d1 = pd.to_datetime(dates[-1])
        days = max((d1 - d0).days, 1)
        annual_return = ((1 + total_return/100) ** (365/days) - 1) * 100
        
        # 最大回撤
        cummax = nav_series.cummax()
        drawdown = (nav_series - cummax) / cummax
        max_drawdown = drawdown.min() * 100
        
        # 夏普比率（假设无风险利率3%）
        daily_returns = nav_series.pct_change()
        sharpe_ratio = (daily_returns.mean() - 0.03/252) / daily_returns.std() * np.sqrt(252) if daily_returns.std() > 0 else 0
        
        # 胜率
        winning_trades = [t for t in self.trade_history if t['action'] == 'SELL' and t.get('pnl', 0) > 0]
        losing_trades = [t for t in self.trade_history if t['action'] == 'SELL' and t.get('pnl', 0) <= 0]
        win_rate = len(winning_trades) / len(self.trade_history) * 100 if self.trade_history else 0
        
        return {
            'total_return': total_return,
            'annual_return': annual_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'win_rate': win_rate,
            'total_trades': len(self.trade_history),
            'final_portfolio_value': self._calculate_portfolio_value({})
        }
    
    def get_trade_history(self) -> list:
        """获取交易历史"""
        return self.trade_history
    
    def get_nav_history(self) -> list:
        """获取净值历史"""
        return self.nav_history

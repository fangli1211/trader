"""
模拟交易引擎
虚拟资金 + 真实行情，模拟A股交易
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config.config import Config
from strategy.base_strategy import StrategyBase


class SimEngine:
    """模拟交易引擎"""
    
    def __init__(self, strategy: StrategyBase, account_id: int = 1, config: dict = None):
        self.config = config or {}
        self.strategy = strategy
        self.account_id = account_id
        
        # 模拟账户状态
        self.initial_cash = self.config.get('initial_cash', 1000000)
        self.cash = self.initial_cash
        self.positions = {}  # {stock_code: {'shares': int, 'cost': float}}
        self.trade_history = []  # 交易记录
        self.nav_history = []  # 净值历史
        self.commission_rate = self.config.get('commission', 0.0003)
        self.slippage_rate = self.config.get('slippage', 0.001)
        self.stamp_tax_rate = 0.001  # 印花税
        self.max_single_position = self.config.get('max_single_position', 0.2)
        
    def initialize(self):
        """初始化"""
        self.strategy.initialize()
        print(f"模拟账户初始化完成，账户ID: {self.account_id}, 初始资金: {self.initial_cash:,.0f}元")
    
    def _get_portfolio_value(self, prices: dict) -> float:
        """计算总资产"""
        portfolio_value = self.cash
        for stock_code, position in self.positions.items():
            if stock_code in prices:
                portfolio_value += position['shares'] * prices[stock_code]
        return portfolio_value
    
    def _calculate_commission(self, amount: float) -> float:
        """计算佣金"""
        return max(amount * self.commission_rate, 5.0)
    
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
            max_shares = int((self.cash * self.max_single_position) / (price * 1.01))
            shares = max(100, (max_shares // 100) * 100)
            amount = shares * price
            commission = self._calculate_commission(amount)
            total_cost = amount + commission
            
            if total_cost <= self.cash:
                # 买入
                if stock_code in self.positions:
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
                
                print(f"[模拟] 买入 {stock_code} {shares}股 @ {price:.2f}元")
        
        elif action == 'SELL':
            if stock_code in self.positions:
                shares = self.positions[stock_code]['shares']
                amount = shares * price
                commission = self._calculate_commission(amount)
                stamp_tax = amount * self.stamp_tax_rate
                net_proceeds = amount - commission - stamp_tax
                
                # 卖出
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
                
                print(f"[模拟] 卖出 {stock_code} {shares}股 @ {price:.2f}元 盈亏:{pnl:+,.0f}元 ({pnl_pct:+.2f}%)")
                
                # 清理空仓位
                del self.positions[stock_code]
    
    def run_simulation(self, stock_data: dict, benchmark_data: pd.DataFrame = None):
        """
        运行模拟交易
        :param stock_data: {stock_code: DataFrame} 股票数据字典
        :param benchmark_data: 基准数据 DataFrame
        """
        self.initialize()
        
        # 获取所有日期
        all_dates = set()
        for data in stock_data.values():
            all_dates.update(data.index)
        all_dates = sorted(list(all_dates))
        
        for date in all_dates:
            # 获取当日价格
            prices = {}
            for stock_code, data in stock_data.items():
                if date in data.index:
                    prices[stock_code] = data.loc[date, 'close']
            
            # 计算总资产净值
            portfolio_value = self._get_portfolio_value(prices)
            nav = portfolio_value / self.initial_cash
            self.nav_history.append({
                'date': date,
                'nav': nav,
                'portfolio_value': portfolio_value
            })
            
            # 生成策略信号
            for stock_code, data in stock_data.items():
                if date in data.index:
                    current_data = data.loc[:date]
                    signals = self.strategy.on_bar(current_data)
                    
                    # 执行交易
                    for signal in signals:
                        if signal['stock_code'] == stock_code:
                            self._execute_trade(signal, prices[stock_code])
        
        print(f"\n模拟交易完成！最终净值：{nav:.3f}")
    
    def get_performance(self) -> dict:
        """计算绩效指标"""
        if not self.nav_history:
            return {}
        
        nav_series = pd.Series([nav['nav'] for nav in self.nav_history])
        dates = [nav['date'] for nav in self.nav_history]
        
        # 总收益率
        total_return = (nav_series.iloc[-1] / nav_series.iloc[0] - 1) * 100
        
        # 年化收益率
        days = (dates[-1] - dates[0]).days
        annual_return = ((1 + total_return/100) ** (365/days) - 1) * 100
        
        # 最大回撤
        cummax = nav_series.cummax()
        drawdown = (nav_series - cummax) / cummax
        max_drawdown = drawdown.min() * 100
        
        # 夏普比率
        daily_returns = nav_series.pct_change()
        sharpe_ratio = (daily_returns.mean() - 0.03/252) / daily_returns.std() * np.sqrt(252) if daily_returns.std() > 0 else 0
        
        return {
            'total_return': total_return,
            'annual_return': annual_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'total_trades': len(self.trade_history),
            'final_portfolio_value': self._get_portfolio_value({})
        }
    
    def get_current_holdings(self, prices: dict) -> dict:
        """获取当前持仓"""
        holdings = {}
        for stock_code, position in self.positions.items():
            if stock_code in prices:
                current_price = prices[stock_code]
                market_value = position['shares'] * current_price
                pnl = (current_price - position['cost']) * position['shares']
                pnl_pct = ((current_price - position['cost']) / position['cost']) * 100
                
                holdings[stock_code] = {
                    'stock_code': stock_code,
                    'shares': position['shares'],
                    'cost_price': position['cost'],
                    'current_price': current_price,
                    'market_value': market_value,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct
                }
        return holdings
    
    def get_trade_history(self) -> list:
        """获取交易历史"""
        return self.trade_history
    
    def get_nav_history(self) -> list:
        """获取净值历史"""
        return self.nav_history

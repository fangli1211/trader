"""
实盘交易模块
通过 easytrader 连接券商，执行实盘交易
"""
import logging
from datetime import datetime
from config.config import Config

logger = logging.getLogger(__name__)


class LiveTrader:
    """实盘交易器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.broker_type = self.config.get('broker_type', 'yonghe')  # 券商: yonghe/guotai/zixin
        self.remote = self.config.get('remote', False)
        self.api_host = self.config.get('api_host', '127.0.0.1')
        self.api_port = self.config.get('api_port', 9000)
        
        self.trader = None
        self.positions = {}  # 当前持仓
        self.trade_history = []  # 交易历史
        self.connected = False
        self.cash = 0
        self.initial_cash = 0
        
        # 交易参数
        self.commission_rate = self.config.get('commission_rate', 0.0003)
        self.stamp_tax_rate = 0.001
        self.slippage_rate = self.config.get('slippage_rate', 0.002)
    
    def connect(self) -> bool:
        """连接券商"""
        try:
            import easytrader
            
            if self.remote:
                # 远程连接 easytrader API
                self.trader = easytrader.remoteclient.connect(
                    host=self.api_host,
                    port=self.api_port
                )
            else:
                # 本地连接（需要启动券商客户端）
                self.trader = easytrader.connect(broker=self.broker_type)
            
            self.connected = True
            self._refresh_positions()
            self._get_balance()
            logger.info(f"实盘交易器连接成功 - 券商: {self.broker_type}")
            logger.info(f"初始资金: {self.cash:,.0f}元")
            logger.info(f"当前持仓: {len(self.positions)} 只")
            return True
            
        except Exception as e:
            logger.error(f"实盘交易器连接失败: {e}")
            return False
    
    def _refresh_positions(self):
        """刷新持仓"""
        if not self.trader:
            return
        try:
            positions = self.trader.position
            self.positions = {}
            for pos in positions:
                stock_code = pos['证券代码']
                shares = int(pos['可用余额'])
                if shares > 0:
                    self.positions[stock_code] = {
                        'shares': shares,
                        'cost_price': float(pos['成本价']),
                        'current_price': float(pos['现价']),
                        'market_value': float(pos['市值']),
                        'pnl': float(pos['盈亏']),
                        'pnl_pct': 0  # 需要计算
                    }
        except Exception as e:
            logger.error(f"刷新持仓失败: {e}")
    
    def _get_balance(self):
        """获取资金余额"""
        if not self.trader:
            return
        try:
            balance = self.trader.balance[0]
            self.cash = float(balance['可用金额'])
            self.initial_cash = float(balance['总资产']) - float(balance['总市值'])
            logger.info(f"可用资金: {self.cash:,.0f}元")
        except Exception as e:
            logger.error(f"获取余额失败: {e}")
    
    def calculate_slippage(self, price: float, action: str) -> float:
        """计算滑点"""
        if action == 'BUY':
            return price * (1 + self.slippage_rate)
        else:
            return price * (1 - self.slippage_rate)
    
    def buy(self, stock_code: str, price: float, shares: int) -> dict:
        """
        买入股票
        :param stock_code: 股票代码
        :param price: 买入价格
        :param shares: 买入股数
        :return: 交易结果
        """
        if not self.connected or not self.trader:
            return {'success': False, 'reason': '未连接券商'}
        
        try:
            # 计算滑点价格
            slippage_price = self.calculate_slippage(price, 'BUY')
            
            # 实际下单（向上取整到100股）
            actual_shares = ((shares // 100) + 1) * 100
            cost = actual_shares * slippage_price
            
            # 检查资金是否足够
            if cost > self.cash * 0.99:  # 留1%余量
                actual_shares = int(self.cash * 0.99 / slippage_price // 100) * 100
                if actual_shares <= 0:
                    return {'success': False, 'reason': '资金不足'}
            
            logger.info(f"[买入] {stock_code} {actual_shares}股 @ {slippage_price:.2f}元 (滑点后)")
            
            # 下单
            result = self.trader.buy(
                security=stock_code,
                price=round(slippage_price, 2),
                amount=actual_shares
            )
            
            if result:
                trade = {
                    'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'action': 'BUY',
                    'stock_code': stock_code,
                    'price': slippage_price,
                    'shares': actual_shares,
                    'amount': actual_shares * slippage_price,
                    'commission': actual_shares * slippage_price * self.commission_rate,
                    'slippage_cost': actual_shares * (slippage_price - price),
                    'status': 'SUCCESS'
                }
                self.trade_history.append(trade)
                self.cash -= actual_shares * slippage_price * (1 + self.commission_rate)
                self._refresh_positions()
                return {'success': True, 'trade': trade}
            else:
                return {'success': False, 'reason': '下单失败'}
                
        except Exception as e:
            logger.error(f"[买入] {stock_code} 失败: {e}")
            return {'success': False, 'reason': str(e)}
    
    def sell(self, stock_code: str, price: float, shares: int) -> dict:
        """
        卖出股票
        :param stock_code: 股票代码
        :param price: 卖出价格
        :param shares: 卖出股数
        :return: 交易结果
        """
        if not self.connected or not self.trader:
            return {'success': False, 'reason': '未连接券商'}
        
        try:
            # 计算滑点价格
            slippage_price = self.calculate_slippage(price, 'SELL')
            
            # 实际卖出股数
            actual_shares = min(shares, self.positions.get(stock_code, {}).get('shares', 0))
            
            if actual_shares <= 0:
                return {'success': False, 'reason': f'{stock_code} 持仓不足或无持仓'}
            
            logger.info(f"[卖出] {stock_code} {actual_shares}股 @ {slippage_price:.2f}元 (滑点后)")
            
            # 下单
            result = self.trader.sell(
                security=stock_code,
                price=round(slippage_price, 2),
                amount=actual_shares
            )
            
            if result:
                # 计算盈亏
                cost_price = self.positions.get(stock_code, {}).get('cost_price', price)
                pnl = (slippage_price - cost_price) * actual_shares
                pnl_pct = ((slippage_price - cost_price) / cost_price * 100) if cost_price > 0 else 0
                
                trade = {
                    'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'action': 'SELL',
                    'stock_code': stock_code,
                    'price': slippage_price,
                    'shares': actual_shares,
                    'amount': actual_shares * slippage_price,
                    'commission': actual_shares * slippage_price * self.commission_rate,
                    'stamp_tax': actual_shares * slippage_price * self.stamp_tax_rate,
                    'pnl': round(pnl, 2),
                    'pnl_pct': round(pnl_pct, 2),
                    'slippage_cost': actual_shares * (price - slippage_price),
                    'status': 'SUCCESS'
                }
                self.trade_history.append(trade)
                self.cash += actual_shares * slippage_price * (1 - self.commission_rate - self.stamp_tax_rate)
                self._refresh_positions()
                return {'success': True, 'trade': trade}
            else:
                return {'success': False, 'reason': '下单失败'}
                
        except Exception as e:
            logger.error(f"[卖出] {stock_code} 失败: {e}")
            return {'success': False, 'reason': str(e)}
    
    def cancel_all(self):
        """全部撤单"""
        if not self.trader:
            return False
        try:
            entrusts = self.trader.entrust
            for entrust in entrusts:
                if entrust['成交数量'] == '0':  # 未成交
                    self.trader.cancel_entrust(entrust['委托编号'])
            logger.info("全部撤单成功")
            return True
        except Exception as e:
            logger.error(f"撤单失败: {e}")
            return False
    
    def get_portfolio(self) -> dict:
        """获取投资组合"""
        self._refresh_positions()
        self._get_balance()
        
        total_value = self.cash
        positions_detail = []
        for code, pos in self.positions.items():
            total_value += pos['market_value']
            positions_detail.append({
                'stock_code': code,
                'shares': pos['shares'],
                'cost_price': pos['cost_price'],
                'current_price': pos['current_price'],
                'market_value': pos['market_value'],
                'pnl': pos['pnl'],
                'pnl_pct': round((pos['current_price'] - pos['cost_price']) / pos['cost_price'] * 100, 2) if pos['cost_price'] > 0 else 0
            })
        
        return {
            'total_assets': total_value,
            'cash': self.cash,
            'market_value': total_value - self.cash,
            'positions_count': len(self.positions),
            'positions': positions_detail,
            'nav': total_value / self.initial_cash if self.initial_cash > 0 else 1.0,
            'total_return': (total_value - self.initial_cash) / self.initial_cash * 100 if self.initial_cash > 0 else 0
        }
    
    def disconnect(self):
        """断开连接"""
        if self.trader:
            self.trader.quit()
            self.connected = False
            logger.info("实盘交易器已断开")

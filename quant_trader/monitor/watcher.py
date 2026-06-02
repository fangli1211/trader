"""
盯盘模块
实时行情监控 + 告警推送
"""
import pandas as pd
import time
from datetime import datetime
from config.config import Config


class Monitor:
    """盯盘监控器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.watchlist = {}  # 自选股列表 {stock_code: {'name': str, 'buy_price': float, 'sell_price': float}}
        self.alerts = []  # 告警记录
        self.price_cache = {}  # 价格缓存
    
    def add_watchlist(self, stock_code: str, name: str = "", buy_price: float = 0, sell_price: float = 0):
        """添加到自选股"""
        self.watchlist[stock_code] = {
            'name': name,
            'buy_price': buy_price,
            'sell_price': sell_price,
            'current_price': None,
            'pct_change': None
        }
    
    def remove_watchlist(self, stock_code: str):
        """从自选股移除"""
        if stock_code in self.watchlist:
            del self.watchlist[stock_code]
    
    def check_alerts(self, stock_code: str, current_price: float, volume: float = None):
        """检查告警条件"""
        if stock_code not in self.watchlist:
            return
        
        alert_info = self.watchlist[stock_code]
        alert_info['current_price'] = current_price
        
        alerts = []
        
        # 价格告警
        if alert_info['buy_price'] > 0 and current_price <= alert_info['buy_price']:
            alerts.append({
                'type': 'BUY_ALERT',
                'stock_code': stock_code,
                'stock_name': alert_info['name'],
                'message': f"价格触及买入价 {alert_info['buy_price']:.2f} 元",
                'price': current_price,
                'timestamp': datetime.now()
            })
        
        if alert_info['sell_price'] > 0 and current_price >= alert_info['sell_price']:
            alerts.append({
                'type': 'SELL_ALERT',
                'stock_code': stock_code,
                'stock_name': alert_info['name'],
                'message': f"价格触及卖出价 {alert_info['sell_price']:.2f} 元",
                'price': current_price,
                'timestamp': datetime.now()
            })
        
        # 涨跌幅告警
        pct_change = alert_info['pct_change']
        if pct_change is not None:
            if pct_change >= 7.0:
                alerts.append({
                    'type': 'HIGH_VOLATILITY',
                    'stock_code': stock_code,
                    'stock_name': alert_info['name'],
                    'message': f"今日涨幅 {pct_change:.2f}%，接近涨停",
                    'price': current_price,
                    'timestamp': datetime.now()
                })
            elif pct_change <= -7.0:
                alerts.append({
                    'type': 'LOW_VOLATILITY',
                    'stock_code': stock_code,
                    'stock_name': alert_info['name'],
                    'message': f"今日跌幅 {pct_change:.2f}%，接近跌停",
                    'price': current_price,
                    'timestamp': datetime.now()
                })
        
        # 记录告警
        self.alerts.extend(alerts)
        for alert in alerts:
            print(f"[告警] {alert['message']}")
        
        return alerts
    
    def get_watchlist_status(self, prices: dict = None) -> dict:
        """获取自选股状态"""
        status = {}
        for stock_code, info in self.watchlist.items():
            if prices and stock_code in prices:
                current_price = prices[stock_code]
                status[stock_code] = {
                    'stock_code': stock_code,
                    'name': info['name'],
                    'current_price': current_price,
                    'buy_price': info['buy_price'],
                    'sell_price': info['sell_price']
                }
            else:
                status[stock_code] = {
                    'stock_code': stock_code,
                    'name': info['name'],
                    'current_price': info['current_price'],
                    'buy_price': info['buy_price'],
                    'sell_price': info['sell_price']
                }
        return status
    
    def get_recent_alerts(self, limit: int = 10) -> list:
        """获取最近告警"""
        return self.alerts[-limit:] if self.alerts else []
    
    def clear_alerts(self):
        """清空告警记录"""
        self.alerts.clear()

"""
数据获取模块
直接用 requests 调用腾讯/东方财富 API（绕过 akshare 的代理问题）
"""
import pandas as pd
from datetime import datetime, timedelta
from core.models import StockDaily, StockInfo
from core.database import SessionLocal
import logging
import requests
import time
import json

logger = logging.getLogger(__name__)


def _parse_tencent_date(date_str):
    """解析腾讯接口日期"""
    return pd.to_datetime(date_str[:10])


class DataFetcher:
    """数据获取器 - 直连腾讯/东方财富"""
    
    def __init__(self):
        self.db = SessionLocal()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
            'Referer': 'https://finance.sina.com.cn/',
        })
        self.session.proxies = {}
    
    def _get_market(self, stock_code: str) -> str:
        """判断沪/深"""
        if stock_code.startswith(('6', '9', '5')):
            return 'sh'
        return 'sz'
    
    def _call_tencent_daily(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """调用腾讯接口获取日线"""
        market = self._get_market(stock_code)
        ts_code = f"{market}{stock_code}"
        
        url = 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get'
        
        # 先试获取近一年数据
        params = {
            'param': f"{ts_code},day,,{end_date[:10]},365,qfq",
        }
        
        resp = self.session.get(url, params=params, timeout=10)
        resp.raise_for_status()
        
        # 腾讯可能是 JSON 或 JSONP
        text = resp.text.strip()
        if text.startswith('var ') and '=' in text:
            text = text[text.index('=') + 1:]
            if text.endswith(';'):
                text = text[:-1]
        
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return pd.DataFrame()
        
        # 提取数据
        stock_data = data.get('data', {}).get(ts_code, {})
        
        # 尝试 qfqday（前复权）或 day（不复权）
        klines = stock_data.get('qfqday') or stock_data.get('day') or stock_data.get('qt', {}).get(ts_code, [])[1:]
        
        if not klines:
            return pd.DataFrame()
        
        rows = []
        for item in klines:
            if not isinstance(item, (list, tuple)):
                continue
            if len(item) >= 6:
                try:
                    rows.append({
                        'date': item[0],
                        'open': float(item[1]),
                        'close': float(item[2]),
                        'high': float(item[3]),
                        'low': float(item[4]),
                        'volume': float(item[5]) if item[5] else 0,
                    })
                except (ValueError, IndexError):
                    continue
        
        if not rows:
            return pd.DataFrame()
        
        df = pd.DataFrame(rows)
        df['date'] = pd.to_datetime(df['date'])
        
        # 计算涨跌幅
        if 'close' in df.columns and len(df) > 1:
            df['pct_change'] = df['close'].pct_change() * 100
        else:
            df['pct_change'] = 0.0
        
        # 计算成交额（用 volume * close * 100，A股每手100股）
        if 'volume' in df.columns and 'close' in df.columns:
            df['amount'] = df['volume'] * df['close'] * 100
        
        df = df.sort_values('date').reset_index(drop=True)
        
        # 过滤日期范围
        if start_date:
            sd = pd.to_datetime(start_date)
            df = df[df['date'] >= sd]
        
        return df
    
    def get_stock_daily(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取单只股票日线数据（腾讯接口）"""
        try:
            end_str = end_date.replace('-', '')[:10]
            start_str = start_date.replace('-', '')[:10] if start_date else ''
            
            df = self._call_tencent_daily(stock_code, start_str, end_str)
            
            if df.empty:
                logger.warning(f'{stock_code} 无数据')
                return pd.DataFrame()
            
            # 保存到数据库
            saved = 0
            for _, row in df.iterrows():
                trade_date = row['date'].date()
                existing = self.db.query(StockDaily).filter_by(
                    stock_code=stock_code,
                    trade_date=trade_date
                ).first()
                
                pct = row.get('pct_change', 0)
                if pd.isna(pct):
                    pct = 0
                
                if existing:
                    existing.open = float(row['open'])
                    existing.high = float(row['high'])
                    existing.low = float(row['low'])
                    existing.close = float(row['close'])
                    existing.volume = float(row['volume'])
                    existing.amount = float(row.get('amount', 0))
                    existing.pct_change = float(pct)
                else:
                    daily = StockDaily(
                        stock_code=stock_code,
                        trade_date=trade_date,
                        open=float(row['open']),
                        high=float(row['high']),
                        low=float(row['low']),
                        close=float(row['close']),
                        volume=float(row['volume']),
                        amount=float(row.get('amount', 0)),
                        pct_change=float(pct)
                    )
                    self.db.add(daily)
                    saved += 1
            
            self.db.commit()
            logger.info(f'✅ {stock_code}: 新增 {saved} 条，共 {len(df)} 条')
            return df
            
        except Exception as e:
            logger.error(f'❌ 获取 {stock_code} 日线数据失败: {e}')
            self.db.rollback()
            return pd.DataFrame()
    
    def get_stock_list(self) -> pd.DataFrame:
        """获取全A股列表（新浪）"""
        try:
            # 新浪股票列表
            resp = self.session.get(
                'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
                'Market_Center.getHQNodeData?page=1&size=100&symbol=shA',
                timeout=10
            )
            
            # 更简单的方式：用腾讯接口获取沪深列表
            items = []
            for market_code, name in [('hs300', '沪深300'), ('zz500', '中证500'), ('zs100', '中证100')]:
                try:
                    url = f'https://stock.gtimg.cn/data/index.php'
                    params = {'appn': 'detail', 'action': 'query', 'code': market_code}
                    r = self.session.get(url, params=params, timeout=10)
                    if 'qq.com' not in r.url:  # 没被重定向
                        pass
                except:
                    pass
            
            # 用东方财富股票列表接口
            url = 'https://push2.eastmoney.com/api/qt/clist/get'
            params = {
                'pn': 1, 'pz': 6000, 'po': 1, 'np': 1,
                'fltt': 2, 'invt': 2,
                'fid': 'f12',
                'fs': 'm:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048',
                'fields': 'f12,f14',
            }
            resp = self.session.get(url, params=params, timeout=10)
            resp.raise_for_status()
            
            data = resp.json()
            if data.get('data') and data['data'].get('diff'):
                items = data['data']['diff']
            
            if not items:
                logger.warning('获取股票列表失败')
                return pd.DataFrame()
            
            df = pd.DataFrame([{
                'stock_code': str(item.get('f12', '')),
                'stock_name': str(item.get('f14', '')),
            } for item in items if item.get('f12')])
            
            # 更新数据库
            self.db.query(StockInfo).delete()
            for _, row in df.iterrows():
                info = StockInfo(
                    stock_code=row['stock_code'],
                    stock_name=row['stock_name']
                )
                self.db.add(info)
            self.db.commit()
            logger.info(f'✅ 更新 {len(df)} 只股票信息')
            return df
            
        except Exception as e:
            logger.error(f'获取股票列表失败: {e}')
            return pd.DataFrame()
    
    def get_stock_realtime(self, stock_code: str) -> pd.DataFrame:
        """获取实时行情（腾讯接口）"""
        try:
            market = self._get_market(stock_code)
            ts_code = f"{market}{stock_code}"
            
            # 腾讯实时行情接口
            url = f'https://qt.gtimg.cn/q={ts_code}'
            resp = self.session.get(url, timeout=10)
            resp.raise_for_status()
            
            text = resp.text
            if 'var data' in text:
                text = text[text.index('var data') + 9:]
                if text.endswith(';'):
                    text = text[:-1]
            
            parts = text.split('~')
            if len(parts) < 35:
                return pd.DataFrame()
            
            result = pd.DataFrame([{
                'stock_code': stock_code,
                'price': float(parts[3]) if parts[3] else 0,
                'open': float(parts[5]) if parts[5] else 0,
                'high': float(parts[33]) if parts[33] else 0,
                'low': float(parts[34]) if parts[34] else 0,
                'volume': float(parts[6]) if parts[6] else 0,
                'amount': float(parts[37]) if len(parts) > 37 and parts[37] else 0,
                'pct_change': float(parts[32]) if len(parts) > 32 and parts[32] else 0,
                'trade_date': datetime.now().strftime('%Y-%m-%d')
            }])
            return result
            
        except Exception as e:
            logger.error(f'获取 {stock_code} 实时行情失败: {e}')
            return pd.DataFrame()
    
    def update_all_stocks_daily(self, start_date: str = None, end_date: str = None):
        """更新所有股票日线数据"""
        try:
            stock_list = self.get_stock_list()
            if stock_list.empty:
                logger.warning('股票列表为空')
                return
            
            if not end_date:
                end_date = datetime.now().strftime("%Y-%m-%d")
            if not start_date:
                start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
            
            # 只更新前 50 只做演示
            for _, stock in stock_list.head(50).iterrows():
                code = stock['stock_code']
                try:
                    self.get_stock_daily(code, start_date, end_date)
                    time.sleep(0.3)
                except Exception as e:
                    logger.warning(f'更新 {code} 失败: {e}')
                    continue
            
            logger.info('日线数据更新完成')
            
        except Exception as e:
            logger.error(f'更新所有股票日线数据失败: {e}')
    
    def close(self):
        """关闭连接"""
        self.db.close()
        self.session.close()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, '/opt/homebrew/lib/python3.14/site-packages')
    
    fetcher = DataFetcher()
    try:
        # 测试获取单只股票
        print("测试获取 600519 (贵州茅台)...")
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
        df = fetcher.get_stock_daily('600519', start_date, end_date)
        print(f"获取到 {len(df)} 条数据")
        if not df.empty:
            print(df.tail(5))
        
        # 测试获取股票列表
        print("\n测试获取股票列表...")
        stock_list = fetcher.get_stock_list()
        print(f"共获取 {len(stock_list)} 只股票")
        if not stock_list.empty:
            print(stock_list.head(5))
    finally:
        fetcher.close()

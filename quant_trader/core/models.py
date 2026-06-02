"""
数据库模型
定义所有数据表结构
"""
from sqlalchemy import Column, String, Float, Integer, DateTime, Text, Date, Boolean, create_engine
from sqlalchemy.orm import declarative_base
from datetime import datetime

Base = declarative_base()


# ==================== 用户系统 ====================

class User(Base):
    """用户表"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)  # 用户名
    password_hash = Column(String(255), nullable=False)  # 密码哈希
    email = Column(String(100))  # 邮箱
    role = Column(String(20), default='user')  # 角色: admin/user
    is_active = Column(Boolean, default=True)  # 是否激活
    created_at = Column(DateTime, default=datetime.now)
    last_login = Column(DateTime)  # 最后登录时间
    
    def __repr__(self):
        return f"<User {self.username}>"


# ==================== 股票数据 ====================

class StockDaily(Base):
    """日线行情表"""
    __tablename__ = 'stock_daily'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False, index=True)
    trade_date = Column(Date, nullable=False, index=True)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Float)
    amount = Column(Float)
    pct_change = Column(Float)
    
    def __repr__(self):
        return f"<StockDaily {self.stock_code} {self.trade_date}>"


class StockInfo(Base):
    """股票基本信息表"""
    __tablename__ = 'stock_info'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), unique=True, nullable=False, index=True)
    stock_name = Column(String(50))
    industry = Column(String(50))
    market_cap = Column(Float)
    list_date = Column(Date)
    status = Column(Integer, default=1)
    
    def __repr__(self):
        return f"<StockInfo {self.stock_code} {self.stock_name}>"


# ==================== 模拟炒股 ====================

class SimAccount(Base):
    """模拟账户表"""
    __tablename__ = 'sim_accounts'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)  # 关联用户
    account_name = Column(String(50), nullable=False)
    initial_cash = Column(Float, nullable=False, default=100000)  # 初始资金
    current_cash = Column(Float, nullable=False, default=100000)  # 当前现金
    created_at = Column(DateTime, default=datetime.now)
    status = Column(Integer, default=1)  # 1-活跃 0-已关闭
    
    def __repr__(self):
        return f"<SimAccount {self.account_name} user:{self.user_id}>"


class SimPosition(Base):
    """模拟持仓表"""
    __tablename__ = 'sim_positions'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, nullable=False, index=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(50))
    shares = Column(Integer, nullable=False)
    cost_price = Column(Float, nullable=False)
    current_price = Column(Float, default=0.0)
    market_value = Column(Float, default=0.0)
    pnl = Column(Float, default=0.0)
    pnl_ratio = Column(Float, default=0.0)
    
    def __repr__(self):
        return f"<SimPosition {self.stock_code} {self.shares}股>"


class TradeLog(Base):
    """交易记录表"""
    __tablename__ = 'trade_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, nullable=False, index=True)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(50))
    trade_type = Column(String(10), nullable=False)  # BUY/SELL
    price = Column(Float, nullable=False)
    shares = Column(Integer, nullable=False)
    amount = Column(Float, nullable=False)
    commission = Column(Float, default=0.0)
    stamp_tax = Column(Float, default=0.0)
    trade_date = Column(DateTime, default=datetime.now)
    note = Column(Text)
    
    def __repr__(self):
        return f"<TradeLog {self.trade_type} {self.stock_code}>"


# ==================== 报告与监控 ====================

class DailyReport(Base):
    """每日复盘报告表"""
    __tablename__ = 'daily_reports'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    report_date = Column(Date, nullable=False, index=True)
    account_id = Column(Integer)
    total_assets = Column(Float)
    cash = Column(Float)
    market_value = Column(Float)
    daily_pnl = Column(Float)
    daily_pnl_ratio = Column(Float)
    total_pnl = Column(Float)
    total_pnl_ratio = Column(Float)
    report_content = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<DailyReport {self.report_date}>"


class MarketSentiment(Base):
    """市场情绪表"""
    __tablename__ = 'market_sentiment'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    report_date = Column(Date, nullable=False, index=True)
    macro_score = Column(Float)
    policy_score = Column(Float)
    sentiment_score = Column(Float)
    capital_score = Column(Float)
    composite_score = Column(Float)
    summary = Column(Text)
    
    def __repr__(self):
        return f"<MarketSentiment {self.report_date}>"


# ==================== 选股与策略 ====================

class StockSelection(Base):
    """智能选股结果表"""
    __tablename__ = 'stock_selections'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(50))
    strategy = Column(String(50))  # 触发策略
    score = Column(Float, default=0.0)  # 综合评分
    reason = Column(Text)  # 推荐理由
    trade_date = Column(Date, nullable=False, index=True)
    status = Column(Integer, default=1)  # 1-待观察 2-已买入 3-已卖出
    created_at = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<StockSelection {self.stock_code} strategy:{self.strategy}>"


class Watchlist(Base):
    """自选股池"""
    __tablename__ = 'watchlist'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(50))
    group = Column(String(50), default='default', index=True)  # 分组: default/value/growth
    note = Column(Text)  # 备注
    added_at = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<Watchlist {self.stock_code} group:{self.group}>"


class Strategy(Base):
    """策略配置表"""
    __tablename__ = 'strategies'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    name = Column(String(50), nullable=False)  # 策略名称
    type = Column(String(20), nullable=False)  # ma_cross/macd/rsi/boll/momentum
    params = Column(Text)  # JSON 参数配置
    is_active = Column(Boolean, default=True)  # 是否启用
    created_at = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<Strategy {self.name}>"


def init_db(engine):
    """初始化数据库表"""
    Base.metadata.create_all(engine)
    print("数据库表初始化完成")


# 创建引擎（默认配置，先试 MySQL，失败用 SQLite）
from sqlalchemy import create_engine

DEFAULT_DB_URL = "mysql+pymysql://root:123456@192.168.65.1:3306/quant_trader?charset=utf8mb4"
try:
    default_engine = create_engine(DEFAULT_DB_URL, echo=False)
    init_db(default_engine)
except Exception:
    SQLITE_URL = "sqlite:///quant_trader_local.db"
    default_engine = create_engine(SQLITE_URL, echo=False)
    init_db(default_engine)

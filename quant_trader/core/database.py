"""
数据库连接模块
基于 SQLAlchemy + MySQL
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config.config import Config

config = Config()

# 获取数据库配置
db_config = config.database

# 构建数据库连接字符串
DATABASE_URL = (
    f"mysql+pymysql://{db_config.get('user', 'root')}:"
    f"{db_config.get('password', '')}@"
    f"{db_config.get('host', 'localhost')}:{db_config.get('port', 3306)}/"
    f"{db_config.get('database', 'quant_trader')}?charset=utf8mb4"
)

# 创建引擎（MySQL失败则自动切换到SQLite）
try:
    engine = create_engine(DATABASE_URL, echo=False, pool_recycle=3600)
    engine.execute("SELECT 1")
    print("✅ 使用 MySQL 数据库")
except Exception:
    SQLITE_URL = "sqlite:///quant_trader_local.db"
    engine = create_engine(SQLITE_URL, echo=False)
    print("⚠️ MySQL不可用，切换到SQLite本地数据库")

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 基类
Base = declarative_base()


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_session():
    """获取数据库会话（同步调用）"""
    return SessionLocal()


def get_engine():
    """获取数据库引擎"""
    return engine

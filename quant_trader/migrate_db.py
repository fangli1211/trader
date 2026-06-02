"""
数据库迁移脚本
创建用户系统所需的新表
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.database import get_engine
from core.models import User, StockSelection, Strategy
from sqlalchemy import inspect

def migrate():
    """执行数据库迁移"""
    engine = get_engine()
    inspector = inspect(engine)
    
    # 检查是否已存在用户表
    tables = inspector.get_table_names()
    
    if 'users' in tables:
        print("✅ 用户表已存在")
    else:
        from sqlalchemy import Column, String, DateTime, Boolean, Integer
        from sqlalchemy.orm import declarative_base
        from datetime import datetime
        
        Base = declarative_base()
        
        class User(Base):
            __tablename__ = 'users'
            id = Column(Integer, primary_key=True, autoincrement=True)
            username = Column(String(50), unique=True, nullable=False, index=True)
            password_hash = Column(String(255), nullable=False)
            email = Column(String(100))
            role = Column(String(20), default='user')
            is_active = Column(Boolean, default=True)
            created_at = Column(DateTime, default=datetime.now)
            last_login = Column(DateTime)
        
        User.__table__.create(engine, checkfirst=True)
        print("✅ 用户表创建完成")
    
    if 'stock_selections' in tables:
        print("✅ 选股结果表已存在")
    else:
        from sqlalchemy import Text, Date
        
        class StockSelection(Base):
            __tablename__ = 'stock_selections'
            id = Column(Integer, primary_key=True, autoincrement=True)
            user_id = Column(Integer, nullable=False, index=True)
            stock_code = Column(String(10), nullable=False, index=True)
            stock_name = Column(String(50))
            strategy = Column(String(50))
            score = Column(Float, default=0.0)
            reason = Column(Text)
            trade_date = Column(Date, nullable=False, index=True)
            status = Column(Integer, default=1)
            created_at = Column(DateTime, default=datetime.now)
        
        StockSelection.__table__.create(engine, checkfirst=True)
        print("✅ 选股结果表创建完成")
    
    if 'strategies' in tables:
        print("✅ 策略表已存在")
    else:
        class Strategy(Base):
            __tablename__ = 'strategies'
            id = Column(Integer, primary_key=True, autoincrement=True)
            user_id = Column(Integer, nullable=False, index=True)
            name = Column(String(50), nullable=False)
            type = Column(String(20), nullable=False)
            params = Column(Text)
            is_active = Column(Boolean, default=True)
            created_at = Column(DateTime, default=datetime.now)
        
        Strategy.__table__.create(engine, checkfirst=True)
        print("✅ 策略表创建完成")
    
    print("\n🎉 数据库迁移完成！")

if __name__ == '__main__':
    migrate()

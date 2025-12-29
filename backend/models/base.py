#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据模型基类
定义通用的数据模型和数据库操作
"""

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import QueuePool
import yaml
import logging

# 创建基类
Base = declarative_base()

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self, config_path="config/database.yaml"):
        """初始化数据库管理器"""
        self.config = self._load_config(config_path)
        self.engines = {}
        self.sessions = {}
        self.logger = logging.getLogger(__name__)
        
        # 初始化主数据库连接
        self._init_primary_database()
    
    def _load_config(self, config_path):
        """加载数据库配置"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logging.error(f"加载数据库配置失败: {e}")
            raise
    
    def _init_primary_database(self):
        """初始化主数据库连接"""
        db_config = self.config['primary_database']
        
        # 构建连接字符串
        connection_string = (
            f"postgresql://{db_config['username']}:{db_config['password']}"
            f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
        )
        
        # 创建引擎
        engine = create_engine(
            connection_string,
            poolclass=QueuePool,
            pool_size=db_config.get('pool_size', 10),
            max_overflow=db_config.get('max_overflow', 20),
            pool_timeout=db_config.get('pool_timeout', 30),
            pool_recycle=db_config.get('pool_recycle', 3600),
            pool_pre_ping=db_config.get('pool_pre_ping', True),
            echo=db_config.get('echo', False)
        )
        
        self.engines['primary'] = engine
        
        # 创建会话工厂
        session_factory = sessionmaker(bind=engine)
        self.sessions['primary'] = scoped_session(session_factory)
        
        self.logger.info("主数据库连接初始化完成")
    
    def get_session(self, db_name='primary'):
        """获取数据库会话"""
        if db_name not in self.sessions:
            raise ValueError(f"数据库连接 {db_name} 不存在")
        return self.sessions[db_name]()
    
    def get_engine(self, db_name='primary'):
        """获取数据库引擎"""
        if db_name not in self.engines:
            raise ValueError(f"数据库引擎 {db_name} 不存在")
        return self.engines[db_name]
    
    def create_all_tables(self):
        """创建所有表"""
        try:
            Base.metadata.create_all(self.engines['primary'])
            self.logger.info("数据库表创建完成")
        except Exception as e:
            self.logger.error(f"创建数据库表失败: {e}")
            raise

# 全局数据库管理器实例
db_manager = DatabaseManager()

class BaseModel(Base):
    """基础模型类"""
    __abstract__ = True
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    def to_dict(self):
        """转换为字典"""
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[column.name] = value
        return result
    
    def save(self, session=None):
        """保存对象"""
        if session is None:
            session = db_manager.get_session()
        
        try:
            session.add(self)
            session.commit()
            return self
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def delete(self, session=None):
        """软删除对象"""
        if session is None:
            session = db_manager.get_session()
        
        try:
            self.is_deleted = True
            self.updated_at = datetime.utcnow()
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    @classmethod
    def get_by_id(cls, id, session=None):
        """根据ID获取对象"""
        if session is None:
            session = db_manager.get_session()
        
        try:
            return session.query(cls).filter(
                cls.id == id,
                cls.is_deleted == False
            ).first()
        finally:
            session.close()
    
    @classmethod
    def get_all(cls, session=None, limit=None, offset=None):
        """获取所有对象"""
        if session is None:
            session = db_manager.get_session()
        
        try:
            query = session.query(cls).filter(cls.is_deleted == False)
            
            if offset:
                query = query.offset(offset)
            if limit:
                query = query.limit(limit)
                
            return query.all()
        finally:
            session.close()
    
    @classmethod
    def count(cls, session=None):
        """统计记录数"""
        if session is None:
            session = db_manager.get_session()
        
        try:
            return session.query(cls).filter(cls.is_deleted == False).count()
        finally:
            session.close()

class User(BaseModel):
    """用户模型"""
    __tablename__ = 'users'
    
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100))
    department = Column(String(50))
    role = Column(String(20), default='viewer')  # admin, analyst, viewer
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime)
    preferences = Column(JSON)

class Dashboard(BaseModel):
    """仪表板模型"""
    __tablename__ = 'dashboards'
    
    name = Column(String(100), nullable=False)
    description = Column(Text)
    category = Column(String(50))
    owner_id = Column(Integer, nullable=False)
    is_public = Column(Boolean, default=False)
    config = Column(JSON)  # 仪表板配置
    layout = Column(JSON)  # 布局配置
    
class Chart(BaseModel):
    """图表模型"""
    __tablename__ = 'charts'
    
    name = Column(String(100), nullable=False)
    description = Column(Text)
    chart_type = Column(String(50), nullable=False)  # line, bar, pie, etc.
    data_source = Column(String(100))
    query = Column(Text)
    config = Column(JSON)  # 图表配置
    dashboard_id = Column(Integer)
    owner_id = Column(Integer, nullable=False)

class DataSource(BaseModel):
    """数据源模型"""
    __tablename__ = 'data_sources'
    
    name = Column(String(100), nullable=False)
    description = Column(Text)
    source_type = Column(String(50), nullable=False)  # database, file, api
    connection_config = Column(JSON)
    schema_info = Column(JSON)
    is_active = Column(Boolean, default=True)
    owner_id = Column(Integer, nullable=False)

class Report(BaseModel):
    """报表模型"""
    __tablename__ = 'reports'
    
    name = Column(String(100), nullable=False)
    description = Column(Text)
    report_type = Column(String(50))  # tableau, custom
    file_path = Column(String(255))
    tableau_workbook_id = Column(String(100))
    parameters = Column(JSON)
    schedule = Column(JSON)  # 调度配置
    owner_id = Column(Integer, nullable=False)

class UserPermission(BaseModel):
    """用户权限模型"""
    __tablename__ = 'user_permissions'
    
    user_id = Column(Integer, nullable=False)
    resource_type = Column(String(50), nullable=False)  # dashboard, chart, report
    resource_id = Column(Integer, nullable=False)
    permission = Column(String(20), nullable=False)  # read, write, admin

class AuditLog(BaseModel):
    """审计日志模型"""
    __tablename__ = 'audit_logs'
    
    user_id = Column(Integer)
    action = Column(String(50), nullable=False)
    resource_type = Column(String(50))
    resource_id = Column(Integer)
    details = Column(JSON)
    ip_address = Column(String(45))
    user_agent = Column(String(255))
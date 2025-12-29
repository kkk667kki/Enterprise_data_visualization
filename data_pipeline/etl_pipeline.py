#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ETL数据处理管道
从各种数据源提取、转换和加载数据到数据仓库
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
import yaml
import logging
from typing import Dict, List, Any, Optional
import schedule
import time
import threading

class ETLPipeline:
    """ETL数据处理管道"""
    
    def __init__(self, config_path: str = "config/database.yaml"):
        """初始化ETL管道"""
        self.config = self._load_config(config_path)
        self.engines = {}
        self.logger = logging.getLogger(__name__)
        
        # 初始化数据库连接
        self._init_database_connections()
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logging.error(f"加载配置文件失败: {e}")
            raise
    
    def _init_database_connections(self):
        """初始化数据库连接"""
        try:
            # 主数据库连接
            primary_config = self.config['primary_database']
            primary_url = (
                f"postgresql://{primary_config['username']}:{primary_config['password']}"
                f"@{primary_config['host']}:{primary_config['port']}/{primary_config['database']}"
            )
            self.engines['primary'] = create_engine(primary_url)
            
            # 数据仓库连接
            dwh_config = self.config['data_warehouse']
            dwh_url = (
                f"postgresql://{dwh_config['username']}:{dwh_config['password']}"
                f"@{dwh_config['host']}:{dwh_config['port']}/{dwh_config['database']}"
            )
            self.engines['warehouse'] = create_engine(dwh_url)
            
            # 源数据库连接
            for db_name, db_config in self.config['source_databases'].items():
                if db_config['type'] == 'postgresql':
                    db_url = (
                        f"postgresql://{db_config['username']}:{db_config['password']}"
                        f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                    )
                elif db_config['type'] == 'mysql':
                    db_url = (
                        f"mysql+pymysql://{db_config['username']}:{db_config['password']}"
                        f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
                    )
                else:
                    self.logger.warning(f"不支持的数据库类型: {db_config['type']}")
                    continue
                
                self.engines[db_name] = create_engine(db_url)
            
            self.logger.info("数据库连接初始化完成")
            
        except Exception as e:
            self.logger.error(f"初始化数据库连接失败: {e}")
            raise
    
    def extract_sales_data(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """提取销售数据"""
        try:
            if not end_date:
                end_date = datetime.now().strftime('%Y-%m-%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            
            # 从销售系统提取订单数据
            query = """
            SELECT 
                o.id as order_id,
                o.customer_id,
                o.order_date,
                o.total_amount,
                o.status,
                o.payment_method,
                o.created_at,
                c.full_name as customer_name,
                c.email as customer_email,
                c.region as customer_region,
                c.city as customer_city
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            WHERE o.order_date BETWEEN %(start_date)s AND %(end_date)s
            """
            
            df_orders = pd.read_sql(
                query, 
                self.engines['sales_db'],
                params={'start_date': start_date, 'end_date': end_date}
            )
            
            # 提取订单明细数据
            order_ids = df_orders['order_id'].tolist()
            if order_ids:
                placeholders = ','.join(['%s'] * len(order_ids))
                detail_query = f"""
                SELECT 
                    oi.order_id,
                    oi.product_id,
                    oi.quantity,
                    oi.unit_price,
                    oi.total_amount as item_total,
                    p.product_name,
                    p.category,
                    p.brand
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id IN ({placeholders})
                """
                
                df_items = pd.read_sql(detail_query, self.engines['sales_db'], params=order_ids)
                
                # 合并订单和明细数据
                df_sales = df_orders.merge(df_items, on='order_id', how='left')
            else:
                df_sales = df_orders
            
            self.logger.info(f"提取销售数据完成，共 {len(df_sales)} 条记录")
            return df_sales
            
        except Exception as e:
            self.logger.error(f"提取销售数据失败: {e}")
            raise
    
    def extract_financial_data(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """提取财务数据"""
        try:
            if not end_date:
                end_date = datetime.now().strftime('%Y-%m-%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            
            query = """
            SELECT 
                ft.id as transaction_id,
                ft.transaction_date,
                ft.transaction_type,
                ft.category,
                ft.amount,
                ft.description,
                ft.reference_id,
                ft.created_at,
                acc.account_name,
                acc.account_type
            FROM financial_transactions ft
            JOIN accounts acc ON ft.account_id = acc.id
            WHERE ft.transaction_date BETWEEN %(start_date)s AND %(end_date)s
            """
            
            df_financial = pd.read_sql(
                query,
                self.engines['finance_db'],
                params={'start_date': start_date, 'end_date': end_date}
            )
            
            self.logger.info(f"提取财务数据完成，共 {len(df_financial)} 条记录")
            return df_financial
            
        except Exception as e:
            self.logger.error(f"提取财务数据失败: {e}")
            raise
    
    def extract_customer_data(self) -> pd.DataFrame:
        """提取客户数据"""
        try:
            query = """
            SELECT 
                c.id as customer_id,
                c.full_name,
                c.email,
                c.phone,
                c.birth_date,
                c.gender,
                c.region,
                c.city,
                c.registration_date,
                c.last_login_date,
                c.status,
                c.customer_level,
                c.created_at,
                c.updated_at,
                COALESCE(cs.total_orders, 0) as total_orders,
                COALESCE(cs.total_spent, 0) as total_spent,
                COALESCE(cs.avg_order_value, 0) as avg_order_value,
                COALESCE(cs.last_order_date, c.registration_date) as last_order_date
            FROM customers c
            LEFT JOIN (
                SELECT 
                    customer_id,
                    COUNT(*) as total_orders,
                    SUM(total_amount) as total_spent,
                    AVG(total_amount) as avg_order_value,
                    MAX(order_date) as last_order_date
                FROM orders
                WHERE status = 'completed'
                GROUP BY customer_id
            ) cs ON c.id = cs.customer_id
            WHERE c.status = 'active'
            """
            
            df_customers = pd.read_sql(query, self.engines['crm_db'])
            
            self.logger.info(f"提取客户数据完成，共 {len(df_customers)} 条记录")
            return df_customers
            
        except Exception as e:
            self.logger.error(f"提取客户数据失败: {e}")
            raise
    
    def transform_sales_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """转换销售数据"""
        try:
            # 数据清洗
            df_clean = df.copy()
            
            # 处理空值
            df_clean['customer_name'] = df_clean['customer_name'].fillna('Unknown')
            df_clean['customer_region'] = df_clean['customer_region'].fillna('Unknown')
            df_clean['product_name'] = df_clean['product_name'].fillna('Unknown Product')
            df_clean['category'] = df_clean['category'].fillna('Other')
            
            # 数据类型转换
            df_clean['order_date'] = pd.to_datetime(df_clean['order_date'])
            df_clean['total_amount'] = pd.to_numeric(df_clean['total_amount'], errors='coerce')
            df_clean['quantity'] = pd.to_numeric(df_clean['quantity'], errors='coerce')
            df_clean['unit_price'] = pd.to_numeric(df_clean['unit_price'], errors='coerce')
            
            # 计算衍生字段
            df_clean['order_year'] = df_clean['order_date'].dt.year
            df_clean['order_month'] = df_clean['order_date'].dt.month
            df_clean['order_quarter'] = df_clean['order_date'].dt.quarter
            df_clean['order_weekday'] = df_clean['order_date'].dt.dayofweek
            
            # 计算折扣率
            df_clean['discount_rate'] = np.where(
                df_clean['quantity'] * df_clean['unit_price'] > 0,
                1 - (df_clean['item_total'] / (df_clean['quantity'] * df_clean['unit_price'])),
                0
            )
            
            # 客户分类
            df_clean['customer_segment'] = pd.cut(
                df_clean['total_amount'],
                bins=[0, 100, 500, 1000, float('inf')],
                labels=['Low', 'Medium', 'High', 'Premium']
            )
            
            # 添加处理时间戳
            df_clean['etl_processed_at'] = datetime.now()
            
            self.logger.info(f"销售数据转换完成，处理 {len(df_clean)} 条记录")
            return df_clean
            
        except Exception as e:
            self.logger.error(f"转换销售数据失败: {e}")
            raise
    
    def transform_financial_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """转换财务数据"""
        try:
            df_clean = df.copy()
            
            # 数据清洗
            df_clean['amount'] = pd.to_numeric(df_clean['amount'], errors='coerce')
            df_clean['transaction_date'] = pd.to_datetime(df_clean['transaction_date'])
            
            # 计算衍生字段
            df_clean['transaction_year'] = df_clean['transaction_date'].dt.year
            df_clean['transaction_month'] = df_clean['transaction_date'].dt.month
            df_clean['transaction_quarter'] = df_clean['transaction_date'].dt.quarter
            
            # 金额分类
            df_clean['amount_category'] = pd.cut(
                df_clean['amount'].abs(),
                bins=[0, 1000, 10000, 100000, float('inf')],
                labels=['Small', 'Medium', 'Large', 'Very Large']
            )
            
            # 收入支出标记
            df_clean['is_income'] = df_clean['transaction_type'] == 'income'
            df_clean['is_expense'] = df_clean['transaction_type'] == 'expense'
            
            # 添加处理时间戳
            df_clean['etl_processed_at'] = datetime.now()
            
            self.logger.info(f"财务数据转换完成，处理 {len(df_clean)} 条记录")
            return df_clean
            
        except Exception as e:
            self.logger.error(f"转换财务数据失败: {e}")
            raise
    
    def transform_customer_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """转换客户数据"""
        try:
            df_clean = df.copy()
            
            # 数据清洗
            df_clean['birth_date'] = pd.to_datetime(df_clean['birth_date'], errors='coerce')
            df_clean['registration_date'] = pd.to_datetime(df_clean['registration_date'])
            df_clean['last_login_date'] = pd.to_datetime(df_clean['last_login_date'], errors='coerce')
            df_clean['last_order_date'] = pd.to_datetime(df_clean['last_order_date'], errors='coerce')
            
            # 计算年龄
            df_clean['age'] = np.where(
                df_clean['birth_date'].notna(),
                (datetime.now() - df_clean['birth_date']).dt.days // 365,
                None
            )
            
            # 年龄分组
            df_clean['age_group'] = pd.cut(
                df_clean['age'],
                bins=[0, 25, 35, 45, 55, 100],
                labels=['18-24', '25-34', '35-44', '45-54', '55+'],
                right=False
            )
            
            # 客户生命周期天数
            df_clean['customer_lifetime_days'] = (
                datetime.now() - df_clean['registration_date']
            ).dt.days
            
            # 最近活跃天数
            df_clean['days_since_last_order'] = np.where(
                df_clean['last_order_date'].notna(),
                (datetime.now() - df_clean['last_order_date']).dt.days,
                None
            )
            
            # 客户活跃度分类
            df_clean['activity_status'] = np.select([
                df_clean['days_since_last_order'] <= 30,
                df_clean['days_since_last_order'] <= 90,
                df_clean['days_since_last_order'] <= 365,
                df_clean['days_since_last_order'] > 365
            ], [
                'Active',
                'Moderate',
                'Inactive',
                'Dormant'
            ], default='New')
            
            # RFM分析
            df_clean['recency_score'] = pd.qcut(
                df_clean['days_since_last_order'].fillna(0),
                q=5, labels=[5, 4, 3, 2, 1], duplicates='drop'
            )
            
            df_clean['frequency_score'] = pd.qcut(
                df_clean['total_orders'],
                q=5, labels=[1, 2, 3, 4, 5], duplicates='drop'
            )
            
            df_clean['monetary_score'] = pd.qcut(
                df_clean['total_spent'],
                q=5, labels=[1, 2, 3, 4, 5], duplicates='drop'
            )
            
            # 添加处理时间戳
            df_clean['etl_processed_at'] = datetime.now()
            
            self.logger.info(f"客户数据转换完成，处理 {len(df_clean)} 条记录")
            return df_clean
            
        except Exception as e:
            self.logger.error(f"转换客户数据失败: {e}")
            raise
    
    def load_to_warehouse(self, df: pd.DataFrame, table_name: str, 
                         if_exists: str = 'append', chunksize: int = 10000) -> bool:
        """加载数据到数据仓库"""
        try:
            df.to_sql(
                table_name,
                self.engines['warehouse'],
                if_exists=if_exists,
                index=False,
                chunksize=chunksize,
                method='multi'
            )
            
            self.logger.info(f"数据加载完成: {table_name}，共 {len(df)} 条记录")
            return True
            
        except Exception as e:
            self.logger.error(f"加载数据到数据仓库失败: {e}")
            return False
    
    def create_aggregated_tables(self):
        """创建聚合表"""
        try:
            # 日销售汇总表
            daily_sales_query = """
            CREATE TABLE IF NOT EXISTS daily_sales_summary AS
            SELECT 
                order_date,
                customer_region,
                category,
                COUNT(*) as order_count,
                SUM(total_amount) as total_sales,
                AVG(total_amount) as avg_order_value,
                COUNT(DISTINCT customer_id) as unique_customers,
                SUM(quantity) as total_quantity
            FROM fact_sales
            GROUP BY order_date, customer_region, category
            """
            
            # 月度客户汇总表
            monthly_customer_query = """
            CREATE TABLE IF NOT EXISTS monthly_customer_summary AS
            SELECT 
                DATE_TRUNC('month', order_date) as month,
                customer_id,
                customer_region,
                COUNT(*) as order_count,
                SUM(total_amount) as total_spent,
                AVG(total_amount) as avg_order_value,
                MIN(order_date) as first_order_date,
                MAX(order_date) as last_order_date
            FROM fact_sales
            GROUP BY DATE_TRUNC('month', order_date), customer_id, customer_region
            """
            
            # 产品销售汇总表
            product_summary_query = """
            CREATE TABLE IF NOT EXISTS product_sales_summary AS
            SELECT 
                product_id,
                product_name,
                category,
                brand,
                COUNT(*) as order_count,
                SUM(quantity) as total_quantity,
                SUM(item_total) as total_revenue,
                AVG(unit_price) as avg_price,
                COUNT(DISTINCT customer_id) as unique_customers,
                MIN(order_date) as first_sale_date,
                MAX(order_date) as last_sale_date
            FROM fact_sales
            GROUP BY product_id, product_name, category, brand
            """
            
            # 执行聚合查询
            with self.engines['warehouse'].connect() as conn:
                conn.execute(text(daily_sales_query))
                conn.execute(text(monthly_customer_query))
                conn.execute(text(product_summary_query))
                conn.commit()
            
            self.logger.info("聚合表创建完成")
            
        except Exception as e:
            self.logger.error(f"创建聚合表失败: {e}")
            raise
    
    def run_daily_etl(self, target_date: str = None):
        """运行日常ETL流程"""
        try:
            if not target_date:
                target_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            
            self.logger.info(f"开始运行日期 {target_date} 的ETL流程")
            
            # 1. 提取数据
            self.logger.info("步骤1: 提取数据")
            df_sales = self.extract_sales_data(target_date, target_date)
            df_financial = self.extract_financial_data(target_date, target_date)
            df_customers = self.extract_customer_data()
            
            # 2. 转换数据
            self.logger.info("步骤2: 转换数据")
            df_sales_clean = self.transform_sales_data(df_sales)
            df_financial_clean = self.transform_financial_data(df_financial)
            df_customers_clean = self.transform_customer_data(df_customers)
            
            # 3. 加载数据
            self.logger.info("步骤3: 加载数据")
            self.load_to_warehouse(df_sales_clean, 'fact_sales')
            self.load_to_warehouse(df_financial_clean, 'fact_financial')
            self.load_to_warehouse(df_customers_clean, 'dim_customers', if_exists='replace')
            
            # 4. 创建聚合表
            self.logger.info("步骤4: 创建聚合表")
            self.create_aggregated_tables()
            
            self.logger.info(f"ETL流程完成，处理日期: {target_date}")
            
        except Exception as e:
            self.logger.error(f"ETL流程执行失败: {e}")
            raise
    
    def schedule_etl_jobs(self):
        """调度ETL任务"""
        try:
            # 每天凌晨2点运行ETL
            schedule.every().day.at("02:00").do(self.run_daily_etl)
            
            # 每周日凌晨3点运行完整客户数据更新
            schedule.every().sunday.at("03:00").do(self._run_weekly_customer_update)
            
            # 每月1号凌晨4点运行月度汇总
            schedule.every().month.do(self._run_monthly_summary)
            
            self.logger.info("ETL任务调度已设置")
            
            # 运行调度器
            while True:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次
                
        except KeyboardInterrupt:
            self.logger.info("ETL调度器已停止")
        except Exception as e:
            self.logger.error(f"ETL调度器运行失败: {e}")
    
    def _run_weekly_customer_update(self):
        """运行周度客户数据更新"""
        try:
            self.logger.info("开始运行周度客户数据更新")
            df_customers = self.extract_customer_data()
            df_customers_clean = self.transform_customer_data(df_customers)
            self.load_to_warehouse(df_customers_clean, 'dim_customers', if_exists='replace')
            self.logger.info("周度客户数据更新完成")
        except Exception as e:
            self.logger.error(f"周度客户数据更新失败: {e}")
    
    def _run_monthly_summary(self):
        """运行月度汇总"""
        try:
            self.logger.info("开始运行月度汇总")
            self.create_aggregated_tables()
            self.logger.info("月度汇总完成")
        except Exception as e:
            self.logger.error(f"月度汇总失败: {e}")

def start_etl_scheduler():
    """启动ETL调度器"""
    etl = ETLPipeline()
    etl.schedule_etl_jobs()

if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 启动ETL调度器
    start_etl_scheduler()
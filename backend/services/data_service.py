#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据服务
提供数据查询、处理和分析功能
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import text
from typing import Dict, List, Any, Optional
import json
import logging
from ..models.base import db_manager, DataSource, Chart, Dashboard

class DataService:
    """数据服务类"""
    
    def __init__(self):
        """初始化数据服务"""
        self.db_manager = db_manager
        self.logger = logging.getLogger(__name__)
    
    def execute_query(self, query: str, params: Dict = None, data_source: str = 'primary') -> pd.DataFrame:
        """执行SQL查询"""
        try:
            engine = self.db_manager.get_engine(data_source)
            
            if params:
                df = pd.read_sql(text(query), engine, params=params)
            else:
                df = pd.read_sql(text(query), engine)
            
            self.logger.info(f"查询执行成功，返回 {len(df)} 行数据")
            return df
            
        except Exception as e:
            self.logger.error(f"查询执行失败: {e}")
            raise
    
    def get_sales_data(self, start_date: str = None, end_date: str = None) -> Dict[str, Any]:
        """获取销售数据"""
        try:
            # 设置默认日期范围
            if not end_date:
                end_date = datetime.now().strftime('%Y-%m-%d')
            if not start_date:
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            
            # 销售趋势查询
            sales_trend_query = """
            SELECT 
                DATE(order_date) as date,
                COUNT(*) as order_count,
                SUM(total_amount) as total_sales,
                AVG(total_amount) as avg_order_value,
                COUNT(DISTINCT customer_id) as unique_customers
            FROM sales_orders 
            WHERE order_date BETWEEN %(start_date)s AND %(end_date)s
            AND status = 'completed'
            GROUP BY DATE(order_date)
            ORDER BY date
            """
            
            sales_trend = self.execute_query(
                sales_trend_query, 
                {'start_date': start_date, 'end_date': end_date}
            )
            
            # 产品销售排行
            product_ranking_query = """
            SELECT 
                p.product_name,
                p.category,
                SUM(oi.quantity) as total_quantity,
                SUM(oi.total_amount) as total_revenue,
                COUNT(DISTINCT oi.order_id) as order_count
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            JOIN sales_orders so ON oi.order_id = so.id
            WHERE so.order_date BETWEEN %(start_date)s AND %(end_date)s
            AND so.status = 'completed'
            GROUP BY p.id, p.product_name, p.category
            ORDER BY total_revenue DESC
            LIMIT 20
            """
            
            product_ranking = self.execute_query(
                product_ranking_query,
                {'start_date': start_date, 'end_date': end_date}
            )
            
            # 地区销售分布
            region_sales_query = """
            SELECT 
                c.region,
                c.city,
                COUNT(*) as order_count,
                SUM(so.total_amount) as total_sales,
                COUNT(DISTINCT so.customer_id) as unique_customers
            FROM sales_orders so
            JOIN customers c ON so.customer_id = c.id
            WHERE so.order_date BETWEEN %(start_date)s AND %(end_date)s
            AND so.status = 'completed'
            GROUP BY c.region, c.city
            ORDER BY total_sales DESC
            """
            
            region_sales = self.execute_query(
                region_sales_query,
                {'start_date': start_date, 'end_date': end_date}
            )
            
            # 计算汇总指标
            total_sales = sales_trend['total_sales'].sum()
            total_orders = sales_trend['order_count'].sum()
            avg_order_value = total_sales / total_orders if total_orders > 0 else 0
            
            return {
                'summary': {
                    'total_sales': float(total_sales),
                    'total_orders': int(total_orders),
                    'avg_order_value': float(avg_order_value),
                    'date_range': {'start': start_date, 'end': end_date}
                },
                'sales_trend': sales_trend.to_dict('records'),
                'product_ranking': product_ranking.to_dict('records'),
                'region_sales': region_sales.to_dict('records')
            }
            
        except Exception as e:
            self.logger.error(f"获取销售数据失败: {e}")
            raise
    
    def get_financial_data(self, year: int = None, quarter: int = None) -> Dict[str, Any]:
        """获取财务数据"""
        try:
            if not year:
                year = datetime.now().year
            
            # 收入支出趋势
            if quarter:
                # 按季度查询
                start_month = (quarter - 1) * 3 + 1
                end_month = quarter * 3
                date_filter = f"EXTRACT(YEAR FROM transaction_date) = {year} AND EXTRACT(MONTH FROM transaction_date) BETWEEN {start_month} AND {end_month}"
            else:
                # 按年度查询
                date_filter = f"EXTRACT(YEAR FROM transaction_date) = {year}"
            
            financial_trend_query = f"""
            SELECT 
                EXTRACT(MONTH FROM transaction_date) as month,
                transaction_type,
                SUM(amount) as total_amount,
                COUNT(*) as transaction_count
            FROM financial_transactions 
            WHERE {date_filter}
            GROUP BY EXTRACT(MONTH FROM transaction_date), transaction_type
            ORDER BY month, transaction_type
            """
            
            financial_trend = self.execute_query(financial_trend_query)
            
            # 费用分类分析
            expense_category_query = f"""
            SELECT 
                category,
                SUM(amount) as total_amount,
                COUNT(*) as transaction_count,
                AVG(amount) as avg_amount
            FROM financial_transactions 
            WHERE {date_filter}
            AND transaction_type = 'expense'
            GROUP BY category
            ORDER BY total_amount DESC
            """
            
            expense_categories = self.execute_query(expense_category_query)
            
            # 利润分析
            profit_analysis_query = f"""
            SELECT 
                EXTRACT(MONTH FROM transaction_date) as month,
                SUM(CASE WHEN transaction_type = 'income' THEN amount ELSE 0 END) as income,
                SUM(CASE WHEN transaction_type = 'expense' THEN amount ELSE 0 END) as expense,
                SUM(CASE WHEN transaction_type = 'income' THEN amount ELSE -amount END) as profit
            FROM financial_transactions 
            WHERE {date_filter}
            GROUP BY EXTRACT(MONTH FROM transaction_date)
            ORDER BY month
            """
            
            profit_analysis = self.execute_query(profit_analysis_query)
            
            return {
                'financial_trend': financial_trend.to_dict('records'),
                'expense_categories': expense_categories.to_dict('records'),
                'profit_analysis': profit_analysis.to_dict('records'),
                'period': {'year': year, 'quarter': quarter}
            }
            
        except Exception as e:
            self.logger.error(f"获取财务数据失败: {e}")
            raise
    
    def get_customer_analytics(self) -> Dict[str, Any]:
        """获取客户分析数据"""
        try:
            # 客户分布分析
            customer_distribution_query = """
            SELECT 
                age_group,
                gender,
                COUNT(*) as customer_count,
                AVG(total_spent) as avg_spent
            FROM (
                SELECT 
                    c.id,
                    c.gender,
                    CASE 
                        WHEN EXTRACT(YEAR FROM AGE(c.birth_date)) < 25 THEN '18-24'
                        WHEN EXTRACT(YEAR FROM AGE(c.birth_date)) < 35 THEN '25-34'
                        WHEN EXTRACT(YEAR FROM AGE(c.birth_date)) < 45 THEN '35-44'
                        WHEN EXTRACT(YEAR FROM AGE(c.birth_date)) < 55 THEN '45-54'
                        ELSE '55+'
                    END as age_group,
                    COALESCE(SUM(so.total_amount), 0) as total_spent
                FROM customers c
                LEFT JOIN sales_orders so ON c.id = so.customer_id AND so.status = 'completed'
                GROUP BY c.id, c.gender, c.birth_date
            ) customer_stats
            GROUP BY age_group, gender
            ORDER BY age_group, gender
            """
            
            customer_distribution = self.execute_query(customer_distribution_query)
            
            # 客户价值分析（RFM）
            rfm_analysis_query = """
            SELECT 
                customer_id,
                c.full_name,
                c.email,
                MAX(so.order_date) as last_order_date,
                COUNT(so.id) as frequency,
                SUM(so.total_amount) as monetary,
                EXTRACT(DAYS FROM (CURRENT_DATE - MAX(so.order_date))) as recency_days
            FROM customers c
            JOIN sales_orders so ON c.id = so.customer_id
            WHERE so.status = 'completed'
            AND so.order_date >= CURRENT_DATE - INTERVAL '365 days'
            GROUP BY customer_id, c.full_name, c.email
            HAVING COUNT(so.id) > 0
            ORDER BY monetary DESC
            LIMIT 100
            """
            
            rfm_analysis = self.execute_query(rfm_analysis_query)
            
            # 客户留存分析
            retention_query = """
            WITH monthly_customers AS (
                SELECT 
                    DATE_TRUNC('month', order_date) as month,
                    customer_id
                FROM sales_orders
                WHERE status = 'completed'
                AND order_date >= CURRENT_DATE - INTERVAL '12 months'
                GROUP BY DATE_TRUNC('month', order_date), customer_id
            ),
            retention_data AS (
                SELECT 
                    mc1.month as cohort_month,
                    mc2.month as order_month,
                    COUNT(DISTINCT mc1.customer_id) as cohort_size,
                    COUNT(DISTINCT mc2.customer_id) as retained_customers
                FROM monthly_customers mc1
                LEFT JOIN monthly_customers mc2 ON mc1.customer_id = mc2.customer_id 
                    AND mc2.month >= mc1.month
                GROUP BY mc1.month, mc2.month
            )
            SELECT 
                cohort_month,
                order_month,
                cohort_size,
                retained_customers,
                ROUND(retained_customers::DECIMAL / cohort_size * 100, 2) as retention_rate
            FROM retention_data
            WHERE cohort_month IS NOT NULL AND order_month IS NOT NULL
            ORDER BY cohort_month, order_month
            """
            
            retention_analysis = self.execute_query(retention_query)
            
            return {
                'customer_distribution': customer_distribution.to_dict('records'),
                'rfm_analysis': rfm_analysis.to_dict('records'),
                'retention_analysis': retention_analysis.to_dict('records')
            }
            
        except Exception as e:
            self.logger.error(f"获取客户分析数据失败: {e}")
            raise
    
    def get_operational_metrics(self) -> Dict[str, Any]:
        """获取运营指标数据"""
        try:
            # 网站流量分析
            traffic_query = """
            SELECT 
                DATE(visit_date) as date,
                COUNT(*) as page_views,
                COUNT(DISTINCT session_id) as sessions,
                COUNT(DISTINCT user_id) as unique_visitors,
                AVG(session_duration) as avg_session_duration
            FROM web_analytics
            WHERE visit_date >= CURRENT_DATE - INTERVAL '30 days'
            GROUP BY DATE(visit_date)
            ORDER BY date
            """
            
            traffic_data = self.execute_query(traffic_query)
            
            # 转化漏斗分析
            funnel_query = """
            SELECT 
                step_name,
                COUNT(*) as user_count,
                LAG(COUNT(*)) OVER (ORDER BY step_order) as previous_step_count,
                CASE 
                    WHEN LAG(COUNT(*)) OVER (ORDER BY step_order) > 0 
                    THEN ROUND(COUNT(*)::DECIMAL / LAG(COUNT(*)) OVER (ORDER BY step_order) * 100, 2)
                    ELSE 100
                END as conversion_rate
            FROM (
                SELECT 'Visit' as step_name, 1 as step_order, user_id FROM web_analytics WHERE visit_date >= CURRENT_DATE - INTERVAL '7 days'
                UNION ALL
                SELECT 'Product View' as step_name, 2 as step_order, user_id FROM product_views WHERE view_date >= CURRENT_DATE - INTERVAL '7 days'
                UNION ALL
                SELECT 'Add to Cart' as step_name, 3 as step_order, user_id FROM cart_additions WHERE add_date >= CURRENT_DATE - INTERVAL '7 days'
                UNION ALL
                SELECT 'Checkout' as step_name, 4 as step_order, customer_id as user_id FROM sales_orders WHERE order_date >= CURRENT_DATE - INTERVAL '7 days'
                UNION ALL
                SELECT 'Purchase' as step_name, 5 as step_order, customer_id as user_id FROM sales_orders WHERE order_date >= CURRENT_DATE - INTERVAL '7 days' AND status = 'completed'
            ) funnel_steps
            GROUP BY step_name, step_order
            ORDER BY step_order
            """
            
            funnel_data = self.execute_query(funnel_query)
            
            # 产品性能指标
            product_performance_query = """
            SELECT 
                p.product_name,
                p.category,
                COUNT(pv.id) as views,
                COUNT(ca.id) as cart_additions,
                COUNT(oi.id) as purchases,
                CASE 
                    WHEN COUNT(pv.id) > 0 
                    THEN ROUND(COUNT(ca.id)::DECIMAL / COUNT(pv.id) * 100, 2)
                    ELSE 0
                END as view_to_cart_rate,
                CASE 
                    WHEN COUNT(ca.id) > 0 
                    THEN ROUND(COUNT(oi.id)::DECIMAL / COUNT(ca.id) * 100, 2)
                    ELSE 0
                END as cart_to_purchase_rate
            FROM products p
            LEFT JOIN product_views pv ON p.id = pv.product_id AND pv.view_date >= CURRENT_DATE - INTERVAL '30 days'
            LEFT JOIN cart_additions ca ON p.id = ca.product_id AND ca.add_date >= CURRENT_DATE - INTERVAL '30 days'
            LEFT JOIN order_items oi ON p.id = oi.product_id 
                AND EXISTS (SELECT 1 FROM sales_orders so WHERE so.id = oi.order_id AND so.order_date >= CURRENT_DATE - INTERVAL '30 days')
            GROUP BY p.id, p.product_name, p.category
            HAVING COUNT(pv.id) > 0
            ORDER BY purchases DESC
            LIMIT 20
            """
            
            product_performance = self.execute_query(product_performance_query)
            
            return {
                'traffic_data': traffic_data.to_dict('records'),
                'funnel_data': funnel_data.to_dict('records'),
                'product_performance': product_performance.to_dict('records')
            }
            
        except Exception as e:
            self.logger.error(f"获取运营指标失败: {e}")
            raise
    
    def get_chart_data(self, chart_id: int) -> Dict[str, Any]:
        """获取图表数据"""
        try:
            session = self.db_manager.get_session()
            chart = session.query(Chart).filter(Chart.id == chart_id).first()
            
            if not chart:
                raise ValueError(f"图表 {chart_id} 不存在")
            
            # 执行图表查询
            df = self.execute_query(chart.query)
            
            # 根据图表类型处理数据
            chart_config = json.loads(chart.config) if chart.config else {}
            
            result = {
                'chart_id': chart_id,
                'chart_type': chart.chart_type,
                'data': df.to_dict('records'),
                'config': chart_config,
                'updated_at': datetime.now().isoformat()
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"获取图表数据失败: {e}")
            raise
        finally:
            session.close()
    
    def export_data(self, query: str, format: str = 'csv', filename: str = None) -> str:
        """导出数据"""
        try:
            df = self.execute_query(query)
            
            if not filename:
                filename = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            if format.lower() == 'csv':
                filepath = f"exports/{filename}.csv"
                df.to_csv(filepath, index=False, encoding='utf-8')
            elif format.lower() == 'excel':
                filepath = f"exports/{filename}.xlsx"
                df.to_excel(filepath, index=False)
            elif format.lower() == 'json':
                filepath = f"exports/{filename}.json"
                df.to_json(filepath, orient='records', date_format='iso')
            else:
                raise ValueError(f"不支持的导出格式: {format}")
            
            self.logger.info(f"数据导出成功: {filepath}")
            return filepath
            
        except Exception as e:
            self.logger.error(f"数据导出失败: {e}")
            raise
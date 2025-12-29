#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
仪表板API
提供仪表板相关的REST API接口
"""

from flask import Blueprint, request, jsonify, session
from flask_login import login_required, current_user
from datetime import datetime
import json
import logging
from ..models.base import db_manager, Dashboard, Chart, User
from ..services.data_service import DataService

# 创建蓝图
dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/api/dashboard')

# 初始化服务
data_service = DataService()
logger = logging.getLogger(__name__)

@dashboard_bp.route('/list', methods=['GET'])
@login_required
def list_dashboards():
    """获取仪表板列表"""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        category = request.args.get('category')
        
        session_db = db_manager.get_session()
        
        # 构建查询
        query = session_db.query(Dashboard).filter(Dashboard.is_deleted == False)
        
        # 权限过滤：只显示公开的或用户拥有的仪表板
        if current_user.role != 'admin':
            query = query.filter(
                (Dashboard.is_public == True) | 
                (Dashboard.owner_id == current_user.id)
            )
        
        # 分类过滤
        if category:
            query = query.filter(Dashboard.category == category)
        
        # 分页
        total = query.count()
        dashboards = query.offset((page - 1) * per_page).limit(per_page).all()
        
        # 转换为字典
        dashboard_list = []
        for dashboard in dashboards:
            dashboard_dict = dashboard.to_dict()
            
            # 获取所有者信息
            owner = session_db.query(User).filter(User.id == dashboard.owner_id).first()
            dashboard_dict['owner_name'] = owner.full_name if owner else 'Unknown'
            
            # 获取图表数量
            chart_count = session_db.query(Chart).filter(
                Chart.dashboard_id == dashboard.id,
                Chart.is_deleted == False
            ).count()
            dashboard_dict['chart_count'] = chart_count
            
            dashboard_list.append(dashboard_dict)
        
        return jsonify({
            'success': True,
            'data': {
                'dashboards': dashboard_list,
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total': total,
                    'pages': (total + per_page - 1) // per_page
                }
            }
        })
        
    except Exception as e:
        logger.error(f"获取仪表板列表失败: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/<int:dashboard_id>', methods=['GET'])
@login_required
def get_dashboard(dashboard_id):
    """获取仪表板详情"""
    try:
        session_db = db_manager.get_session()
        
        dashboard = session_db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.is_deleted == False
        ).first()
        
        if not dashboard:
            return jsonify({
                'success': False,
                'message': '仪表板不存在'
            }), 404
        
        # 权限检查
        if not dashboard.is_public and dashboard.owner_id != current_user.id and current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '没有访问权限'
            }), 403
        
        # 获取仪表板信息
        dashboard_dict = dashboard.to_dict()
        
        # 获取关联的图表
        charts = session_db.query(Chart).filter(
            Chart.dashboard_id == dashboard_id,
            Chart.is_deleted == False
        ).all()
        
        dashboard_dict['charts'] = [chart.to_dict() for chart in charts]
        
        return jsonify({
            'success': True,
            'data': dashboard_dict
        })
        
    except Exception as e:
        logger.error(f"获取仪表板详情失败: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('', methods=['POST'])
@login_required
def create_dashboard():
    """创建仪表板"""
    try:
        data = request.get_json()
        
        # 验证必填字段
        if not data.get('name'):
            return jsonify({
                'success': False,
                'message': '仪表板名称不能为空'
            }), 400
        
        session_db = db_manager.get_session()
        
        # 创建仪表板
        dashboard = Dashboard(
            name=data['name'],
            description=data.get('description', ''),
            category=data.get('category', 'default'),
            owner_id=current_user.id,
            is_public=data.get('is_public', False),
            config=data.get('config', {}),
            layout=data.get('layout', {})
        )
        
        session_db.add(dashboard)
        session_db.commit()
        
        return jsonify({
            'success': True,
            'data': dashboard.to_dict(),
            'message': '仪表板创建成功'
        })
        
    except Exception as e:
        logger.error(f"创建仪表板失败: {e}")
        session_db.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/<int:dashboard_id>', methods=['PUT'])
@login_required
def update_dashboard(dashboard_id):
    """更新仪表板"""
    try:
        data = request.get_json()
        session_db = db_manager.get_session()
        
        dashboard = session_db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.is_deleted == False
        ).first()
        
        if not dashboard:
            return jsonify({
                'success': False,
                'message': '仪表板不存在'
            }), 404
        
        # 权限检查
        if dashboard.owner_id != current_user.id and current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '没有编辑权限'
            }), 403
        
        # 更新字段
        if 'name' in data:
            dashboard.name = data['name']
        if 'description' in data:
            dashboard.description = data['description']
        if 'category' in data:
            dashboard.category = data['category']
        if 'is_public' in data:
            dashboard.is_public = data['is_public']
        if 'config' in data:
            dashboard.config = data['config']
        if 'layout' in data:
            dashboard.layout = data['layout']
        
        dashboard.updated_at = datetime.utcnow()
        session_db.commit()
        
        return jsonify({
            'success': True,
            'data': dashboard.to_dict(),
            'message': '仪表板更新成功'
        })
        
    except Exception as e:
        logger.error(f"更新仪表板失败: {e}")
        session_db.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/<int:dashboard_id>', methods=['DELETE'])
@login_required
def delete_dashboard(dashboard_id):
    """删除仪表板"""
    try:
        session_db = db_manager.get_session()
        
        dashboard = session_db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.is_deleted == False
        ).first()
        
        if not dashboard:
            return jsonify({
                'success': False,
                'message': '仪表板不存在'
            }), 404
        
        # 权限检查
        if dashboard.owner_id != current_user.id and current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '没有删除权限'
            }), 403
        
        # 软删除
        dashboard.is_deleted = True
        dashboard.updated_at = datetime.utcnow()
        
        # 同时删除关联的图表
        charts = session_db.query(Chart).filter(Chart.dashboard_id == dashboard_id).all()
        for chart in charts:
            chart.is_deleted = True
            chart.updated_at = datetime.utcnow()
        
        session_db.commit()
        
        return jsonify({
            'success': True,
            'message': '仪表板删除成功'
        })
        
    except Exception as e:
        logger.error(f"删除仪表板失败: {e}")
        session_db.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/<int:dashboard_id>/data', methods=['GET'])
@login_required
def get_dashboard_data(dashboard_id):
    """获取仪表板数据"""
    try:
        session_db = db_manager.get_session()
        
        dashboard = session_db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.is_deleted == False
        ).first()
        
        if not dashboard:
            return jsonify({
                'success': False,
                'message': '仪表板不存在'
            }), 404
        
        # 权限检查
        if not dashboard.is_public and dashboard.owner_id != current_user.id and current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '没有访问权限'
            }), 403
        
        # 获取所有图表数据
        charts = session_db.query(Chart).filter(
            Chart.dashboard_id == dashboard_id,
            Chart.is_deleted == False
        ).all()
        
        chart_data = {}
        for chart in charts:
            try:
                chart_data[chart.id] = data_service.get_chart_data(chart.id)
            except Exception as e:
                logger.error(f"获取图表 {chart.id} 数据失败: {e}")
                chart_data[chart.id] = {
                    'error': str(e),
                    'chart_id': chart.id
                }
        
        return jsonify({
            'success': True,
            'data': {
                'dashboard_id': dashboard_id,
                'charts': chart_data,
                'updated_at': datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"获取仪表板数据失败: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/categories', methods=['GET'])
@login_required
def get_categories():
    """获取仪表板分类"""
    try:
        session_db = db_manager.get_session()
        
        # 获取所有分类
        categories = session_db.query(Dashboard.category).filter(
            Dashboard.is_deleted == False,
            Dashboard.category.isnot(None)
        ).distinct().all()
        
        category_list = [cat[0] for cat in categories if cat[0]]
        
        return jsonify({
            'success': True,
            'data': category_list
        })
        
    except Exception as e:
        logger.error(f"获取分类失败: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()

@dashboard_bp.route('/<int:dashboard_id>/clone', methods=['POST'])
@login_required
def clone_dashboard(dashboard_id):
    """克隆仪表板"""
    try:
        session_db = db_manager.get_session()
        
        # 获取原仪表板
        original_dashboard = session_db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.is_deleted == False
        ).first()
        
        if not original_dashboard:
            return jsonify({
                'success': False,
                'message': '仪表板不存在'
            }), 404
        
        # 权限检查
        if not original_dashboard.is_public and original_dashboard.owner_id != current_user.id and current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '没有访问权限'
            }), 403
        
        # 创建新仪表板
        new_dashboard = Dashboard(
            name=f"{original_dashboard.name} (副本)",
            description=original_dashboard.description,
            category=original_dashboard.category,
            owner_id=current_user.id,
            is_public=False,  # 克隆的仪表板默认为私有
            config=original_dashboard.config,
            layout=original_dashboard.layout
        )
        
        session_db.add(new_dashboard)
        session_db.flush()  # 获取新ID
        
        # 克隆关联的图表
        original_charts = session_db.query(Chart).filter(
            Chart.dashboard_id == dashboard_id,
            Chart.is_deleted == False
        ).all()
        
        for original_chart in original_charts:
            new_chart = Chart(
                name=original_chart.name,
                description=original_chart.description,
                chart_type=original_chart.chart_type,
                data_source=original_chart.data_source,
                query=original_chart.query,
                config=original_chart.config,
                dashboard_id=new_dashboard.id,
                owner_id=current_user.id
            )
            session_db.add(new_chart)
        
        session_db.commit()
        
        return jsonify({
            'success': True,
            'data': new_dashboard.to_dict(),
            'message': '仪表板克隆成功'
        })
        
    except Exception as e:
        logger.error(f"克隆仪表板失败: {e}")
        session_db.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session_db.close()
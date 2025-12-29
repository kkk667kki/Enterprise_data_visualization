#!/bin/bash
# 企业数据可视化系统部署脚本

set -e

echo "开始部署企业数据可视化系统..."

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 设置变量
PYTHON_VERSION="3.9"
VENV_DIR="$PROJECT_DIR/venv"
LOG_DIR="$PROJECT_DIR/logs"
DATA_DIR="$PROJECT_DIR/data"

# 检查系统要求
check_requirements() {
    echo "检查系统要求..."
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        echo "错误: 未找到Python3，请先安装Python 3.8+"
        exit 1
    fi
    
    # 检查PostgreSQL
    if ! command -v psql &> /dev/null; then
        echo "警告: 未找到PostgreSQL客户端"
    fi
    
    # 检查系统内存
    MEMORY_GB=$(free -g | awk '/^Mem:/{print $2}')
    if [ "$MEMORY_GB" -lt 4 ]; then
        echo "警告: 系统内存少于4GB，可能影响性能"
    fi
    
    echo "系统要求检查完成"
}

# 安装系统依赖
install_system_dependencies() {
    echo "安装系统依赖..."
    
    # 更新包管理器
    sudo apt update
    
    # 安装基础依赖
    sudo apt install -y \
        python3 \
        python3-pip \
        python3-venv \
        python3-dev \
        postgresql-client \
        libpq-dev \
        build-essential \
        curl \
        wget \
        git \
        nginx \
        supervisor
    
    echo "系统依赖安装完成"
}

# 创建Python虚拟环境
setup_python_environment() {
    echo "设置Python环境..."
    
    # 创建虚拟环境
    if [ ! -d "$VENV_DIR" ]; then
        python3 -m venv $VENV_DIR
    fi
    
    # 激活虚拟环境
    source $VENV_DIR/bin/activate
    
    # 升级pip
    pip install --upgrade pip
    
    # 创建requirements.txt
    cat > $PROJECT_DIR/requirements.txt <<EOF
# Web框架
Flask==2.3.3
Flask-Login==0.6.3
Flask-SQLAlchemy==3.0.5
Flask-Migrate==4.0.5
Flask-CORS==4.0.0

# 数据库
SQLAlchemy==2.0.19
psycopg2-binary==2.9.7
PyMySQL==1.1.0

# 数据处理
pandas==2.0.3
numpy==1.24.3

# 可视化
plotly==5.15.0
matplotlib==3.7.2
seaborn==0.12.2

# Tableau集成
tableauserverclient==0.25

# 任务调度
schedule==1.2.0
APScheduler==3.10.4

# 配置管理
PyYAML==6.0.1
python-decouple==3.8

# HTTP客户端
requests==2.31.0

# 日志处理
loguru==0.7.0

# 开发工具
pytest==7.4.0
black==23.7.0
flake8==6.0.0

# 生产环境
gunicorn==21.2.0
gevent==23.7.0
EOF
    
    # 安装Python依赖
    pip install -r $PROJECT_DIR/requirements.txt
    
    echo "Python环境设置完成"
}

# 设置数据库
setup_database() {
    echo "设置数据库..."
    
    # 检查PostgreSQL是否运行
    if ! sudo systemctl is-active --quiet postgresql; then
        echo "启动PostgreSQL服务..."
        sudo systemctl start postgresql
        sudo systemctl enable postgresql
    fi
    
    # 创建数据库和用户
    sudo -u postgres psql <<EOF
-- 创建数据库用户
CREATE USER dv_user WITH PASSWORD 'dv_password';
CREATE USER dv_readonly WITH PASSWORD 'dv_readonly_password';
CREATE USER dwh_user WITH PASSWORD 'dwh_password';

-- 创建数据库
CREATE DATABASE enterprise_dv OWNER dv_user;
CREATE DATABASE enterprise_dwh OWNER dwh_user;

-- 授权
GRANT ALL PRIVILEGES ON DATABASE enterprise_dv TO dv_user;
GRANT CONNECT ON DATABASE enterprise_dv TO dv_readonly;
GRANT ALL PRIVILEGES ON DATABASE enterprise_dwh TO dwh_user;

-- 退出
\q
EOF
    
    echo "数据库设置完成"
}

# 初始化数据库表
initialize_database() {
    echo "初始化数据库表..."
    
    # 激活虚拟环境
    source $VENV_DIR/bin/activate
    
    # 运行数据库初始化脚本
    cd $PROJECT_DIR
    python -c "
from backend.models.base import db_manager
db_manager.create_all_tables()
print('数据库表创建完成')
"
    
    echo "数据库初始化完成"
}

# 创建目录结构
create_directories() {
    echo "创建目录结构..."
    
    # 创建必要目录
    mkdir -p $LOG_DIR
    mkdir -p $DATA_DIR/exports
    mkdir -p $DATA_DIR/uploads
    mkdir -p $PROJECT_DIR/tableau/workbooks
    mkdir -p $PROJECT_DIR/tableau/extracts
    
    # 设置权限
    chmod 755 $LOG_DIR
    chmod 755 $DATA_DIR
    chmod 755 $PROJECT_DIR/tableau
    
    echo "目录结构创建完成"
}

# 配置Nginx
configure_nginx() {
    echo "配置Nginx..."
    
    # 创建Nginx配置文件
    sudo tee /etc/nginx/sites-available/enterprise-dv <<EOF
server {
    listen 80;
    server_name localhost;
    
    # 静态文件
    location /static/ {
        alias $PROJECT_DIR/frontend/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # 上传文件
    location /uploads/ {
        alias $DATA_DIR/uploads/;
    }
    
    # 导出文件
    location /exports/ {
        alias $DATA_DIR/exports/;
    }
    
    # 应用代理
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        
        # WebSocket支持
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
    }
    
    # 文件上传大小限制
    client_max_body_size 100M;
    
    # 日志
    access_log $LOG_DIR/nginx_access.log;
    error_log $LOG_DIR/nginx_error.log;
}
EOF
    
    # 启用站点
    sudo ln -sf /etc/nginx/sites-available/enterprise-dv /etc/nginx/sites-enabled/
    
    # 删除默认站点
    sudo rm -f /etc/nginx/sites-enabled/default
    
    # 测试配置
    sudo nginx -t
    
    # 重启Nginx
    sudo systemctl restart nginx
    sudo systemctl enable nginx
    
    echo "Nginx配置完成"
}

# 配置Supervisor
configure_supervisor() {
    echo "配置Supervisor..."
    
    # 创建Flask应用配置
    sudo tee /etc/supervisor/conf.d/enterprise-dv-web.conf <<EOF
[program:enterprise-dv-web]
command=$VENV_DIR/bin/gunicorn -w 4 -b 127.0.0.1:5000 --timeout 300 --keep-alive 2 app:app
directory=$PROJECT_DIR
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$LOG_DIR/web.log
stdout_logfile_maxbytes=50MB
stdout_logfile_backups=5
environment=FLASK_ENV=production
EOF
    
    # 创建ETL任务配置
    sudo tee /etc/supervisor/conf.d/enterprise-dv-etl.conf <<EOF
[program:enterprise-dv-etl]
command=$VENV_DIR/bin/python data_pipeline/etl_pipeline.py
directory=$PROJECT_DIR
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$LOG_DIR/etl.log
stdout_logfile_maxbytes=50MB
stdout_logfile_backups=5
EOF
    
    # 重新加载Supervisor配置
    sudo supervisorctl reread
    sudo supervisorctl update
    
    echo "Supervisor配置完成"
}

# 创建Flask应用入口
create_flask_app() {
    echo "创建Flask应用..."
    
    cat > $PROJECT_DIR/app.py <<EOF
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业数据可视化系统 - Flask应用入口
"""

from flask import Flask, render_template, request, jsonify
from flask_login import LoginManager
from flask_cors import CORS
import logging
import os

# 导入蓝图
from backend.api.dashboard_api import dashboard_bp

def create_app():
    """创建Flask应用"""
    app = Flask(__name__, 
                template_folder='frontend/templates',
                static_folder='frontend/static')
    
    # 配置
    app.config['SECRET_KEY'] = 'enterprise-dv-secret-key-change-in-production'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://dv_user:dv_password@localhost/enterprise_dv'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # 启用CORS
    CORS(app)
    
    # 配置日志
    if not app.debug:
        logging.basicConfig(
            filename='logs/app.log',
            level=logging.INFO,
            format='%(asctime)s %(levelname)s %(name)s %(message)s'
        )
    
    # 注册蓝图
    app.register_blueprint(dashboard_bp)
    
    # 主页路由
    @app.route('/')
    def index():
        return render_template('dashboard.html')
    
    # API健康检查
    @app.route('/api/health')
    def health_check():
        return jsonify({'status': 'healthy', 'message': 'Enterprise Data Visualization System is running'})
    
    return app

# 创建应用实例
app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
EOF
    
    chmod +x $PROJECT_DIR/app.py
    
    echo "Flask应用创建完成"
}

# 创建启动脚本
create_startup_scripts() {
    echo "创建启动脚本..."
    
    # 创建启动脚本
    cat > $PROJECT_DIR/start.sh <<'EOF'
#!/bin/bash
# 启动企业数据可视化系统

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "启动企业数据可视化系统..."

# 启动数据库
sudo systemctl start postgresql

# 启动Nginx
sudo systemctl start nginx

# 启动Supervisor管理的服务
sudo supervisorctl start all

echo "系统启动完成！"
echo "访问地址: http://localhost"
EOF
    
    # 创建停止脚本
    cat > $PROJECT_DIR/stop.sh <<'EOF'
#!/bin/bash
# 停止企业数据可视化系统

echo "停止企业数据可视化系统..."

# 停止Supervisor管理的服务
sudo supervisorctl stop all

echo "系统已停止"
EOF
    
    # 创建重启脚本
    cat > $PROJECT_DIR/restart.sh <<'EOF'
#!/bin/bash
# 重启企业数据可视化系统

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "重启企业数据可视化系统..."

# 重启服务
sudo supervisorctl restart all
sudo systemctl restart nginx

echo "系统重启完成！"
EOF
    
    # 设置执行权限
    chmod +x $PROJECT_DIR/start.sh
    chmod +x $PROJECT_DIR/stop.sh
    chmod +x $PROJECT_DIR/restart.sh
    
    echo "启动脚本创建完成"
}

# 设置日志轮转
setup_log_rotation() {
    echo "设置日志轮转..."
    
    sudo tee /etc/logrotate.d/enterprise-dv <<EOF
$LOG_DIR/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 0644 www-data www-data
    postrotate
        supervisorctl restart enterprise-dv-web enterprise-dv-etl
    endscript
}
EOF
    
    echo "日志轮转设置完成"
}

# 验证部署
verify_deployment() {
    echo "验证部署..."
    
    # 检查服务状态
    echo "检查PostgreSQL服务..."
    if systemctl is-active --quiet postgresql; then
        echo "✓ PostgreSQL服务运行正常"
    else
        echo "✗ PostgreSQL服务未运行"
    fi
    
    echo "检查Nginx服务..."
    if systemctl is-active --quiet nginx; then
        echo "✓ Nginx服务运行正常"
    else
        echo "✗ Nginx服务未运行"
    fi
    
    echo "检查Supervisor服务..."
    if systemctl is-active --quiet supervisor; then
        echo "✓ Supervisor服务运行正常"
    else
        echo "✗ Supervisor服务未运行"
    fi
    
    # 检查端口
    echo "检查端口占用..."
    if netstat -tlnp | grep -q ":80 "; then
        echo "✓ 端口80已监听"
    else
        echo "✗ 端口80未监听"
    fi
    
    # 检查Python环境
    echo "检查Python环境..."
    source $VENV_DIR/bin/activate
    if python -c "import flask, pandas, sqlalchemy" 2>/dev/null; then
        echo "✓ Python依赖安装正常"
    else
        echo "✗ Python依赖安装有问题"
    fi
    
    echo "部署验证完成"
}

# 主函数
main() {
    echo "=========================================="
    echo "企业数据可视化系统自动部署脚本"
    echo "=========================================="
    
    check_requirements
    install_system_dependencies
    setup_python_environment
    setup_database
    initialize_database
    create_directories
    create_flask_app
    configure_nginx
    configure_supervisor
    create_startup_scripts
    setup_log_rotation
    verify_deployment
    
    echo ""
    echo "=========================================="
    echo "部署完成！"
    echo "=========================================="
    echo ""
    echo "启动系统: $PROJECT_DIR/start.sh"
    echo "停止系统: $PROJECT_DIR/stop.sh"
    echo "重启系统: $PROJECT_DIR/restart.sh"
    echo ""
    echo "访问地址: http://localhost"
    echo "日志目录: $LOG_DIR"
    echo ""
    echo "数据库信息:"
    echo "  主数据库: enterprise_dv (用户: dv_user)"
    echo "  数据仓库: enterprise_dwh (用户: dwh_user)"
    echo ""
    echo "管理命令:"
    echo "  查看服务状态: sudo supervisorctl status"
    echo "  重启Web服务: sudo supervisorctl restart enterprise-dv-web"
    echo "  查看日志: tail -f $LOG_DIR/web.log"
}

# 执行主函数
main "$@"
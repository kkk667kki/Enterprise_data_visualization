#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tableau集成模块
提供与Tableau Server的集成功能
"""

import requests
import xml.etree.ElementTree as ET
from urllib.parse import urljoin
import json
import logging
from typing import Dict, List, Any, Optional
import base64
import os

class TableauServerClient:
    """Tableau Server客户端"""
    
    def __init__(self, server_url: str, username: str, password: str, site_id: str = ""):
        """
        初始化Tableau Server客户端
        
        Args:
            server_url: Tableau Server URL
            username: 用户名
            password: 密码
            site_id: 站点ID（可选）
        """
        self.server_url = server_url.rstrip('/')
        self.username = username
        self.password = password
        self.site_id = site_id
        self.auth_token = None
        self.site_uuid = None
        self.user_id = None
        
        self.logger = logging.getLogger(__name__)
        
        # API版本
        self.api_version = "3.19"
        self.base_url = f"{self.server_url}/api/{self.api_version}"
    
    def sign_in(self) -> bool:
        """登录到Tableau Server"""
        try:
            url = f"{self.base_url}/auth/signin"
            
            # 构建请求XML
            signin_xml = f"""
            <tsRequest>
                <credentials name='{self.username}' password='{self.password}'>
                    <site contentUrl='{self.site_id}' />
                </credentials>
            </tsRequest>
            """
            
            headers = {
                'Content-Type': 'application/xml',
                'Accept': 'application/xml'
            }
            
            response = requests.post(url, data=signin_xml, headers=headers)
            response.raise_for_status()
            
            # 解析响应
            root = ET.fromstring(response.content)
            credentials = root.find('.//credentials')
            site = root.find('.//site')
            user = root.find('.//user')
            
            if credentials is not None:
                self.auth_token = credentials.get('token')
                
            if site is not None:
                self.site_uuid = site.get('id')
                
            if user is not None:
                self.user_id = user.get('id')
            
            self.logger.info(f"成功登录到Tableau Server: {self.username}")
            return True
            
        except Exception as e:
            self.logger.error(f"登录Tableau Server失败: {e}")
            return False
    
    def sign_out(self) -> bool:
        """登出Tableau Server"""
        try:
            if not self.auth_token:
                return True
                
            url = f"{self.base_url}/auth/signout"
            headers = {
                'X-Tableau-Auth': self.auth_token,
                'Content-Type': 'application/xml'
            }
            
            response = requests.post(url, headers=headers)
            response.raise_for_status()
            
            self.auth_token = None
            self.site_uuid = None
            self.user_id = None
            
            self.logger.info("成功登出Tableau Server")
            return True
            
        except Exception as e:
            self.logger.error(f"登出Tableau Server失败: {e}")
            return False
    
    def get_workbooks(self) -> List[Dict[str, Any]]:
        """获取工作簿列表"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/workbooks"
            headers = {
                'X-Tableau-Auth': self.auth_token,
                'Accept': 'application/xml'
            }
            
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            # 解析XML响应
            root = ET.fromstring(response.content)
            workbooks = []
            
            for workbook in root.findall('.//workbook'):
                workbook_info = {
                    'id': workbook.get('id'),
                    'name': workbook.get('name'),
                    'description': workbook.get('description', ''),
                    'content_url': workbook.get('contentUrl'),
                    'show_tabs': workbook.get('showTabs') == 'true',
                    'size': int(workbook.get('size', 0)),
                    'created_at': workbook.get('createdAt'),
                    'updated_at': workbook.get('updatedAt'),
                    'project': {},
                    'owner': {}
                }
                
                # 获取项目信息
                project = workbook.find('project')
                if project is not None:
                    workbook_info['project'] = {
                        'id': project.get('id'),
                        'name': project.get('name')
                    }
                
                # 获取所有者信息
                owner = workbook.find('owner')
                if owner is not None:
                    workbook_info['owner'] = {
                        'id': owner.get('id'),
                        'name': owner.get('name')
                    }
                
                workbooks.append(workbook_info)
            
            self.logger.info(f"获取到 {len(workbooks)} 个工作簿")
            return workbooks
            
        except Exception as e:
            self.logger.error(f"获取工作簿列表失败: {e}")
            return []
    
    def get_workbook_views(self, workbook_id: str) -> List[Dict[str, Any]]:
        """获取工作簿中的视图列表"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/workbooks/{workbook_id}/views"
            headers = {
                'X-Tableau-Auth': self.auth_token,
                'Accept': 'application/xml'
            }
            
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            # 解析XML响应
            root = ET.fromstring(response.content)
            views = []
            
            for view in root.findall('.//view'):
                view_info = {
                    'id': view.get('id'),
                    'name': view.get('name'),
                    'content_url': view.get('contentUrl'),
                    'created_at': view.get('createdAt'),
                    'updated_at': view.get('updatedAt'),
                    'workbook': {
                        'id': view.find('workbook').get('id') if view.find('workbook') is not None else workbook_id
                    }
                }
                
                views.append(view_info)
            
            self.logger.info(f"获取到 {len(views)} 个视图")
            return views
            
        except Exception as e:
            self.logger.error(f"获取视图列表失败: {e}")
            return []
    
    def get_view_image(self, view_id: str, image_resolution: str = "high") -> Optional[bytes]:
        """获取视图图片"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/views/{view_id}/image"
            headers = {
                'X-Tableau-Auth': self.auth_token
            }
            
            params = {
                'resolution': image_resolution,
                'maxAge': 1  # 缓存时间（分钟）
            }
            
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            self.logger.info(f"成功获取视图图片: {view_id}")
            return response.content
            
        except Exception as e:
            self.logger.error(f"获取视图图片失败: {e}")
            return None
    
    def get_view_pdf(self, view_id: str, page_type: str = "A4", orientation: str = "Portrait") -> Optional[bytes]:
        """获取视图PDF"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/views/{view_id}/pdf"
            headers = {
                'X-Tableau-Auth': self.auth_token
            }
            
            params = {
                'type': page_type,
                'orientation': orientation,
                'maxAge': 1
            }
            
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            
            self.logger.info(f"成功获取视图PDF: {view_id}")
            return response.content
            
        except Exception as e:
            self.logger.error(f"获取视图PDF失败: {e}")
            return None
    
    def publish_workbook(self, workbook_file_path: str, workbook_name: str, 
                        project_id: str, overwrite: bool = False) -> Optional[str]:
        """发布工作簿到Tableau Server"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            if not os.path.exists(workbook_file_path):
                raise Exception(f"工作簿文件不存在: {workbook_file_path}")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/workbooks"
            
            # 构建请求XML
            publish_xml = f"""
            <tsRequest>
                <workbook name='{workbook_name}' showTabs='true'>
                    <project id='{project_id}' />
                </workbook>
            </tsRequest>
            """
            
            # 准备multipart数据
            with open(workbook_file_path, 'rb') as f:
                workbook_data = f.read()
            
            files = {
                'request_payload': ('', publish_xml, 'application/xml'),
                'tableau_workbook': (os.path.basename(workbook_file_path), workbook_data, 'application/octet-stream')
            }
            
            headers = {
                'X-Tableau-Auth': self.auth_token
            }
            
            params = {}
            if overwrite:
                params['overwrite'] = 'true'
            
            response = requests.post(url, files=files, headers=headers, params=params)
            response.raise_for_status()
            
            # 解析响应获取工作簿ID
            root = ET.fromstring(response.content)
            workbook = root.find('.//workbook')
            
            if workbook is not None:
                workbook_id = workbook.get('id')
                self.logger.info(f"成功发布工作簿: {workbook_name} (ID: {workbook_id})")
                return workbook_id
            
            return None
            
        except Exception as e:
            self.logger.error(f"发布工作簿失败: {e}")
            return None
    
    def download_workbook(self, workbook_id: str, file_path: str, include_extract: bool = False) -> bool:
        """下载工作簿"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/workbooks/{workbook_id}/content"
            headers = {
                'X-Tableau-Auth': self.auth_token
            }
            
            params = {}
            if include_extract:
                params['includeExtract'] = 'true'
            
            response = requests.get(url, headers=headers, params=params, stream=True)
            response.raise_for_status()
            
            # 保存文件
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            self.logger.info(f"成功下载工作簿: {file_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"下载工作簿失败: {e}")
            return False
    
    def get_projects(self) -> List[Dict[str, Any]]:
        """获取项目列表"""
        try:
            if not self.auth_token:
                raise Exception("未登录到Tableau Server")
            
            url = f"{self.base_url}/sites/{self.site_uuid}/projects"
            headers = {
                'X-Tableau-Auth': self.auth_token,
                'Accept': 'application/xml'
            }
            
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            # 解析XML响应
            root = ET.fromstring(response.content)
            projects = []
            
            for project in root.findall('.//project'):
                project_info = {
                    'id': project.get('id'),
                    'name': project.get('name'),
                    'description': project.get('description', ''),
                    'content_permissions': project.get('contentPermissions'),
                    'created_at': project.get('createdAt'),
                    'updated_at': project.get('updatedAt')
                }
                
                projects.append(project_info)
            
            self.logger.info(f"获取到 {len(projects)} 个项目")
            return projects
            
        except Exception as e:
            self.logger.error(f"获取项目列表失败: {e}")
            return []

class TableauEmbedding:
    """Tableau嵌入功能"""
    
    def __init__(self, server_url: str, site_id: str = ""):
        """初始化Tableau嵌入"""
        self.server_url = server_url.rstrip('/')
        self.site_id = site_id
    
    def generate_embed_code(self, view_url: str, width: int = 800, height: int = 600, 
                          toolbar: bool = True, tabs: bool = True) -> str:
        """生成嵌入代码"""
        
        # 构建嵌入URL
        embed_url = f"{self.server_url}/views/{view_url}"
        
        # 构建参数
        params = []
        if not toolbar:
            params.append(":toolbar=no")
        if not tabs:
            params.append(":tabs=no")
        
        if params:
            embed_url += "?" + "&".join(params)
        
        # 生成iframe代码
        embed_code = f"""
        <div class='tableauPlaceholder' style='position: relative'>
            <noscript>
                <a href='#'>
                    <img alt='Dashboard' src='{embed_url}' style='border: none' />
                </a>
            </noscript>
            <object class='tableauViz' style='display:none;'>
                <param name='host_url' value='{self.server_url}/' />
                <param name='embed_code_version' value='3' />
                <param name='site_root' value='{self.site_id}' />
                <param name='name' value='{view_url}' />
                <param name='tabs' value='{"yes" if tabs else "no"}' />
                <param name='toolbar' value='{"yes" if toolbar else "no"}' />
                <param name='static_image' value='{embed_url}' />
                <param name='animate_transition' value='yes' />
                <param name='display_static_image' value='yes' />
                <param name='display_spinner' value='yes' />
                <param name='display_overlay' value='yes' />
                <param name='display_count' value='yes' />
                <param name='language' value='zh-CN' />
            </object>
        </div>
        
        <script type='text/javascript'>
            var divElement = document.getElementById('viz{hash(view_url)}');
            var vizElement = divElement.getElementsByTagName('object')[0];
            vizElement.style.width='{width}px';
            vizElement.style.height='{height}px';
            var scriptElement = document.createElement('script');
            scriptElement.src = '{self.server_url}/javascripts/api/viz_v1.js';
            vizElement.parentNode.insertBefore(scriptElement, vizElement);
        </script>
        """
        
        return embed_code
    
    def generate_trusted_ticket(self, username: str, target_site: str = "", 
                              client_ip: str = None) -> Optional[str]:
        """生成可信票据（需要配置可信认证）"""
        try:
            url = f"{self.server_url}/trusted"
            
            data = {
                'username': username,
                'target_site': target_site or self.site_id
            }
            
            if client_ip:
                data['client_ip'] = client_ip
            
            response = requests.post(url, data=data)
            
            if response.status_code == 200:
                ticket = response.text.strip()
                if ticket != '-1':
                    return ticket
            
            return None
            
        except Exception as e:
            logging.error(f"生成可信票据失败: {e}")
            return None
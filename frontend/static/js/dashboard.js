/**
 * 企业数据可视化系统 - 前端JavaScript
 */

// 全局变量
let charts = {};
let currentSection = 'overview';

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    initializeCharts();
    setupEventListeners();
    loadInitialData();
});

/**
 * 初始化图表
 */
function initializeCharts() {
    // 销售趋势图表
    charts.salesTrend = echarts.init(document.getElementById('salesTrendChart'));
    
    // 产品分类饼图
    charts.categoryPie = echarts.init(document.getElementById('categoryPieChart'));
    
    // 地区销售图表
    charts.region = echarts.init(document.getElementById('regionChart'));
    
    // 客户增长图表
    charts.customerGrowth = echarts.init(document.getElementById('customerGrowthChart'));
    
    // 详细销售图表
    charts.detailedSales = echarts.init(document.getElementById('detailedSalesChart'));
    
    // 销售渠道图表
    charts.channel = echarts.init(document.getElementById('channelChart'));
    
    // 窗口大小改变时重新调整图表
    window.addEventListener('resize', function() {
        Object.values(charts).forEach(chart => {
            if (chart && typeof chart.resize === 'function') {
                chart.resize();
            }
        });
    });
}

/**
 * 设置事件监听器
 */
function setupEventListeners() {
    // 侧边栏导航
    document.querySelectorAll('.sidebar .nav-link').forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            
            // 移除所有active类
            document.querySelectorAll('.sidebar .nav-link').forEach(l => l.classList.remove('active'));
            
            // 添加active类到当前链接
            this.classList.add('active');
            
            // 获取目标section
            const section = this.getAttribute('data-section');
            showSection(section);
        });
    });
    
    // 移动端侧边栏切换
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('sidebar');
    
    if (sidebarToggle) {
        sidebarToggle.addEventListener('click', function() {
            sidebar.classList.toggle('show');
        });
    }
    
    // 点击主内容区域时隐藏侧边栏（移动端）
    document.querySelector('.main-content').addEventListener('click', function() {
        if (window.innerWidth <= 768) {
            sidebar.classList.remove('show');
        }
    });
}

/**
 * 显示指定section
 */
function showSection(sectionName) {
    // 隐藏所有section
    document.querySelectorAll('.content-section').forEach(section => {
        section.style.display = 'none';
    });
    
    // 显示目标section
    const targetSection = document.getElementById(`${sectionName}-section`);
    if (targetSection) {
        targetSection.style.display = 'block';
        currentSection = sectionName;
        
        // 更新面包屑
        updateBreadcrumb(sectionName);
        
        // 根据section加载相应数据
        loadSectionData(sectionName);
    }
}

/**
 * 更新面包屑导航
 */
function updateBreadcrumb(sectionName) {
    const sectionNames = {
        'overview': '概览仪表板',
        'sales': '销售分析',
        'financial': '财务报表',
        'customer': '客户分析',
        'operational': '运营指标',
        'tableau': 'Tableau报表',
        'settings': '系统设置'
    };
    
    document.getElementById('currentSection').textContent = sectionNames[sectionName] || sectionName;
}

/**
 * 加载初始数据
 */
function loadInitialData() {
    loadOverviewData();
}

/**
 * 根据section加载数据
 */
function loadSectionData(sectionName) {
    switch(sectionName) {
        case 'overview':
            loadOverviewData();
            break;
        case 'sales':
            loadSalesData();
            break;
        case 'financial':
            loadFinancialData();
            break;
        case 'customer':
            loadCustomerData();
            break;
        case 'operational':
            loadOperationalData();
            break;
        default:
            console.log(`Loading data for ${sectionName}...`);
    }
}

/**
 * 加载概览数据
 */
async function loadOverviewData() {
    try {
        showLoading();
        
        // 模拟API调用
        const response = await fetch('/api/dashboard/overview');
        const data = await response.json();
        
        if (data.success) {
            updateMetricCards(data.data.summary);
            updateSalesTrendChart(data.data.sales_trend);
            updateCategoryPieChart(data.data.category_distribution);
            updateRegionChart(data.data.region_sales);
            updateCustomerGrowthChart(data.data.customer_growth);
        } else {
            showError('加载概览数据失败: ' + data.message);
        }
    } catch (error) {
        console.error('加载概览数据失败:', error);
        // 使用模拟数据
        loadMockOverviewData();
    } finally {
        hideLoading();
    }
}

/**
 * 加载模拟概览数据
 */
function loadMockOverviewData() {
    // 更新指标卡片
    updateMetricCards({
        total_sales: 12580000,
        total_orders: 8650,
        avg_order_value: 1454.33,
        customer_count: 5420
    });
    
    // 销售趋势数据
    const salesTrendData = generateMockSalesTrend();
    updateSalesTrendChart(salesTrendData);
    
    // 产品分类数据
    const categoryData = [
        { name: '电子产品', value: 4500000 },
        { name: '服装鞋帽', value: 3200000 },
        { name: '家居用品', value: 2800000 },
        { name: '食品饮料', value: 1580000 },
        { name: '其他', value: 500000 }
    ];
    updateCategoryPieChart(categoryData);
    
    // 地区销售数据
    const regionData = [
        { region: '华东', sales: 4200000 },
        { region: '华南', sales: 3100000 },
        { region: '华北', sales: 2800000 },
        { region: '华中', sales: 1500000 },
        { region: '西南', sales: 980000 }
    ];
    updateRegionChart(regionData);
    
    // 客户增长数据
    const customerGrowthData = generateMockCustomerGrowth();
    updateCustomerGrowthChart(customerGrowthData);
}

/**
 * 生成模拟销售趋势数据
 */
function generateMockSalesTrend() {
    const data = [];
    const today = new Date();
    
    for (let i = 29; i >= 0; i--) {
        const date = new Date(today);
        date.setDate(date.getDate() - i);
        
        data.push({
            date: date.toISOString().split('T')[0],
            sales: Math.floor(Math.random() * 500000) + 200000,
            orders: Math.floor(Math.random() * 300) + 100
        });
    }
    
    return data;
}

/**
 * 生成模拟客户增长数据
 */
function generateMockCustomerGrowth() {
    const data = [];
    const months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'];
    
    let baseCustomers = 1000;
    months.forEach(month => {
        baseCustomers += Math.floor(Math.random() * 500) + 200;
        data.push({
            month: month,
            customers: baseCustomers
        });
    });
    
    return data;
}

/**
 * 更新指标卡片
 */
function updateMetricCards(data) {
    document.getElementById('totalSales').textContent = formatCurrency(data.total_sales);
    document.getElementById('totalOrders').textContent = formatNumber(data.total_orders);
    document.getElementById('avgOrderValue').textContent = formatCurrency(data.avg_order_value);
    document.getElementById('customerCount').textContent = formatNumber(data.customer_count);
}

/**
 * 更新销售趋势图表
 */
function updateSalesTrendChart(data) {
    const dates = data.map(item => item.date);
    const sales = data.map(item => item.sales);
    const orders = data.map(item => item.orders);
    
    const option = {
        title: {
            text: '30天销售趋势',
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'cross'
            },
            formatter: function(params) {
                let result = params[0].axisValue + '<br/>';
                params.forEach(param => {
                    const value = param.seriesName === '销售额' ? 
                        formatCurrency(param.value) : 
                        formatNumber(param.value);
                    result += `${param.marker}${param.seriesName}: ${value}<br/>`;
                });
                return result;
            }
        },
        legend: {
            data: ['销售额', '订单数'],
            bottom: 10
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLabel: {
                formatter: function(value) {
                    return value.split('-').slice(1).join('/');
                }
            }
        },
        yAxis: [
            {
                type: 'value',
                name: '销售额',
                position: 'left',
                axisLabel: {
                    formatter: function(value) {
                        return formatCurrency(value, true);
                    }
                }
            },
            {
                type: 'value',
                name: '订单数',
                position: 'right',
                axisLabel: {
                    formatter: '{value}'
                }
            }
        ],
        series: [
            {
                name: '销售额',
                type: 'line',
                yAxisIndex: 0,
                data: sales,
                smooth: true,
                lineStyle: {
                    width: 3
                },
                areaStyle: {
                    opacity: 0.3
                },
                itemStyle: {
                    color: '#3498db'
                }
            },
            {
                name: '订单数',
                type: 'line',
                yAxisIndex: 1,
                data: orders,
                smooth: true,
                lineStyle: {
                    width: 3
                },
                itemStyle: {
                    color: '#e74c3c'
                }
            }
        ]
    };
    
    charts.salesTrend.setOption(option);
}

/**
 * 更新产品分类饼图
 */
function updateCategoryPieChart(data) {
    const option = {
        title: {
            text: '产品分类销售占比',
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'item',
            formatter: '{a} <br/>{b}: {c} ({d}%)'
        },
        legend: {
            orient: 'vertical',
            left: 'left',
            top: 'middle'
        },
        series: [
            {
                name: '销售额',
                type: 'pie',
                radius: ['40%', '70%'],
                center: ['60%', '50%'],
                avoidLabelOverlap: false,
                label: {
                    show: false,
                    position: 'center'
                },
                emphasis: {
                    label: {
                        show: true,
                        fontSize: '18',
                        fontWeight: 'bold'
                    }
                },
                labelLine: {
                    show: false
                },
                data: data.map(item => ({
                    name: item.name,
                    value: item.value
                })),
                itemStyle: {
                    borderRadius: 5,
                    borderColor: '#fff',
                    borderWidth: 2
                }
            }
        ],
        color: ['#3498db', '#e74c3c', '#f39c12', '#27ae60', '#9b59b6']
    };
    
    charts.categoryPie.setOption(option);
}

/**
 * 更新地区销售图表
 */
function updateRegionChart(data) {
    const regions = data.map(item => item.region);
    const sales = data.map(item => item.sales);
    
    const option = {
        title: {
            text: '地区销售分布',
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'shadow'
            },
            formatter: function(params) {
                return `${params[0].axisValue}<br/>${params[0].marker}销售额: ${formatCurrency(params[0].value)}`;
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: regions,
            axisTick: {
                alignWithLabel: true
            }
        },
        yAxis: {
            type: 'value',
            axisLabel: {
                formatter: function(value) {
                    return formatCurrency(value, true);
                }
            }
        },
        series: [
            {
                name: '销售额',
                type: 'bar',
                barWidth: '60%',
                data: sales,
                itemStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: '#3498db' },
                        { offset: 1, color: '#2980b9' }
                    ]),
                    borderRadius: [4, 4, 0, 0]
                },
                emphasis: {
                    itemStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: '#5dade2' },
                            { offset: 1, color: '#3498db' }
                        ])
                    }
                }
            }
        ]
    };
    
    charts.region.setOption(option);
}

/**
 * 更新客户增长图表
 */
function updateCustomerGrowthChart(data) {
    const months = data.map(item => item.month);
    const customers = data.map(item => item.customers);
    
    const option = {
        title: {
            text: '客户增长趋势',
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'normal'
            }
        },
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                return `${params[0].axisValue}<br/>${params[0].marker}客户数: ${formatNumber(params[0].value)}`;
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: months,
            boundaryGap: false
        },
        yAxis: {
            type: 'value',
            axisLabel: {
                formatter: '{value}'
            }
        },
        series: [
            {
                name: '客户数',
                type: 'line',
                data: customers,
                smooth: true,
                lineStyle: {
                    width: 3,
                    color: '#27ae60'
                },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(39, 174, 96, 0.3)' },
                        { offset: 1, color: 'rgba(39, 174, 96, 0.1)' }
                    ])
                },
                itemStyle: {
                    color: '#27ae60'
                },
                symbol: 'circle',
                symbolSize: 6
            }
        ]
    };
    
    charts.customerGrowth.setOption(option);
}

/**
 * 加载销售数据
 */
async function loadSalesData() {
    try {
        showLoading();
        
        const dateRange = document.getElementById('salesDateRange').value;
        
        // 模拟API调用
        const response = await fetch(`/api/dashboard/sales?range=${dateRange}`);
        const data = await response.json();
        
        if (data.success) {
            updateDetailedSalesChart(data.data.detailed_sales);
            updateProductRankingTable(data.data.product_ranking);
            updateChannelChart(data.data.channel_distribution);
        } else {
            showError('加载销售数据失败: ' + data.message);
        }
    } catch (error) {
        console.error('加载销售数据失败:', error);
        // 使用模拟数据
        loadMockSalesData();
    } finally {
        hideLoading();
    }
}

/**
 * 加载模拟销售数据
 */
function loadMockSalesData() {
    // 详细销售图表数据
    const detailedSalesData = generateMockDetailedSales();
    updateDetailedSalesChart(detailedSalesData);
    
    // 产品排行数据
    const productRanking = [
        { rank: 1, name: 'iPhone 15 Pro', category: '电子产品', quantity: 1250, revenue: 12500000, orders: 1250 },
        { rank: 2, name: 'MacBook Pro', category: '电子产品', quantity: 800, revenue: 16000000, orders: 800 },
        { rank: 3, name: '运动鞋', category: '服装鞋帽', quantity: 2100, revenue: 630000, orders: 2100 },
        { rank: 4, name: '咖啡机', category: '家居用品', quantity: 450, revenue: 1350000, orders: 450 },
        { rank: 5, name: '护肤套装', category: '美妆个护', quantity: 1800, revenue: 540000, orders: 1800 }
    ];
    updateProductRankingTable(productRanking);
    
    // 销售渠道数据
    const channelData = [
        { name: '线上商城', value: 6500000 },
        { name: '实体店铺', value: 3200000 },
        { name: '第三方平台', value: 2880000 }
    ];
    updateChannelChart(channelData);
}

/**
 * 生成模拟详细销售数据
 */
function generateMockDetailedSales() {
    const data = [];
    const categories = ['电子产品', '服装鞋帽', '家居用品', '食品饮料'];
    const today = new Date();
    
    for (let i = 29; i >= 0; i--) {
        const date = new Date(today);
        date.setDate(date.getDate() - i);
        
        const dayData = {
            date: date.toISOString().split('T')[0],
            categories: {}
        };
        
        categories.forEach(category => {
            dayData.categories[category] = Math.floor(Math.random() * 200000) + 50000;
        });
        
        data.push(dayData);
    }
    
    return data;
}

/**
 * 更新详细销售图表
 */
function updateDetailedSalesChart(data) {
    const dates = data.map(item => item.date);
    const categories = ['电子产品', '服装鞋帽', '家居用品', '食品饮料'];
    const colors = ['#3498db', '#e74c3c', '#f39c12', '#27ae60'];
    
    const series = categories.map((category, index) => ({
        name: category,
        type: 'line',
        stack: 'Total',
        data: data.map(item => item.categories[category] || 0),
        smooth: true,
        lineStyle: {
            width: 2
        },
        areaStyle: {
            opacity: 0.6
        },
        itemStyle: {
            color: colors[index]
        }
    }));
    
    const option = {
        title: {
            text: '分类销售趋势对比',
            left: 'center'
        },
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'cross'
            }
        },
        legend: {
            data: categories,
            bottom: 10
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLabel: {
                formatter: function(value) {
                    return value.split('-').slice(1).join('/');
                }
            }
        },
        yAxis: {
            type: 'value',
            axisLabel: {
                formatter: function(value) {
                    return formatCurrency(value, true);
                }
            }
        },
        series: series
    };
    
    charts.detailedSales.setOption(option);
}

/**
 * 更新产品排行表格
 */
function updateProductRankingTable(data) {
    const tbody = document.querySelector('#productRankingTable tbody');
    
    tbody.innerHTML = data.map(item => `
        <tr>
            <td><span class="badge bg-primary">${item.rank}</span></td>
            <td>${item.name}</td>
            <td>${item.category}</td>
            <td>${formatNumber(item.quantity)}</td>
            <td>${formatCurrency(item.revenue)}</td>
            <td>${formatNumber(item.orders)}</td>
        </tr>
    `).join('');
}

/**
 * 更新销售渠道图表
 */
function updateChannelChart(data) {
    const option = {
        title: {
            text: '销售渠道分布',
            left: 'center',
            textStyle: {
                fontSize: 14
            }
        },
        tooltip: {
            trigger: 'item',
            formatter: '{a} <br/>{b}: {c} ({d}%)'
        },
        series: [
            {
                name: '销售额',
                type: 'pie',
                radius: '70%',
                data: data,
                emphasis: {
                    itemStyle: {
                        shadowBlur: 10,
                        shadowOffsetX: 0,
                        shadowColor: 'rgba(0, 0, 0, 0.5)'
                    }
                },
                label: {
                    formatter: '{b}\n{d}%'
                }
            }
        ],
        color: ['#3498db', '#e74c3c', '#f39c12']
    };
    
    charts.channel.setOption(option);
}

/**
 * 工具函数
 */

// 格式化货币
function formatCurrency(amount, short = false) {
    if (short) {
        if (amount >= 10000) {
            return (amount / 10000).toFixed(1) + '万';
        }
        return amount.toLocaleString();
    }
    return '¥' + amount.toLocaleString();
}

// 格式化数字
function formatNumber(num) {
    return num.toLocaleString();
}

// 显示加载状态
function showLoading() {
    // 可以添加全局加载指示器
    console.log('Loading...');
}

// 隐藏加载状态
function hideLoading() {
    console.log('Loading complete');
}

// 显示错误信息
function showError(message) {
    alert('错误: ' + message);
}

// 刷新数据
function refreshData() {
    loadSectionData(currentSection);
    showNotification('数据已刷新', 'success');
}

// 导出数据
function exportData() {
    showNotification('导出功能开发中...', 'info');
}

// 显示通知
function showNotification(message, type = 'info') {
    // 创建通知元素
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} position-fixed`;
    notification.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
    notification.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
        ${message}
    `;
    
    document.body.appendChild(notification);
    
    // 3秒后自动移除
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// 加载财务数据（占位符）
function loadFinancialData() {
    console.log('Loading financial data...');
}

// 加载客户数据（占位符）
function loadCustomerData() {
    console.log('Loading customer data...');
}

// 加载运营数据（占位符）
function loadOperationalData() {
    console.log('Loading operational data...');
}
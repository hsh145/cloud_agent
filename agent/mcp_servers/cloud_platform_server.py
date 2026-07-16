import os
import pymysql
import json
import sys
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# ==============================================================================
# 初始化环境配置
# ==============================================================================
dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

# ==============================================================================
# 初始化 FastMCP 服务器
# 这个 Server 可以独立运行，支持 SSE 或 stdio 协议
# ==============================================================================
mcp = FastMCP("CloudPlatformMCPServer")

# ==============================================================================
# 数据库连接辅助函数
# ==============================================================================
def get_db_connection():
    """获取远程 MySQL 连接。在生产环境中应使用连接池。"""
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "YOUR_MYSQL_HOST"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "YOUR_MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE", "cloud_platform"),
        cursorclass=pymysql.cursors.DictCursor # 让查询结果以字典形式返回，方便转 JSON
    )

# ==============================================================================
# MCP 核心工具定义 (Tools)
# ==============================================================================

# 模拟的云产品目录数据库 (基于 mock_data 真实文档)
PRODUCT_CATALOG = {
    "P_ECS_G8A_XLARGE": {
        "name": "第八代企业级通用型实例 ecs.g8a.xlarge",
        "keywords": ["ecs", "云服务器", "通用型", "g8a", "4核16g", "amd", "genoa"],
        "price": 299.0,
    },
    "P_ECS_C7_8XLARGE": {
        "name": "第七代企业级计算型实例 ecs.c7.8xlarge",
        "keywords": ["ecs", "云服务器", "计算型", "c7", "32核64g", "高并发", "intel"],
        "price": 1299.0,
    },
    "P_GPU_GN7I": {
        "name": "GPU 计算型实例 ecs.gn7i-c8g1.2xlarge",
        "keywords": ["gpu", "算力", "大模型", "a10", "深度学习", "推理", "gn7i"],
        "price": 3500.0,
    },
    "P_RDS_MYSQL_HA": {
        "name": "云数据库 RDS MySQL 高可用版",
        "keywords": ["rds", "mysql", "数据库", "关系型", "高可用", "主备", "同城容灾"],
        "price": 599.0,
    },
    "P_ESSD_PL1": {
        "name": "ESSD PL1 性能云盘",
        "keywords": ["云盘", "块存储", "essd", "pl1", "存储"],
        "price": 50.0,
    }
}

@mcp.tool()
def search_product_catalog(keyword: str) -> str:
    """
    根据用户的自然语言描述（如“云服务器”、“2核4G”、“GPU”），模糊搜索并返回符合条件的产品信息及【产品ID】。
    
    Args:
        keyword: 用户描述的产品关键词。
    """
    results = []
    kw_lower = keyword.lower()
    
    for pid, pinfo in PRODUCT_CATALOG.items():
        # 简单的关键字匹配模拟
        if kw_lower in pinfo["name"].lower() or any(kw_lower in k for k in pinfo["keywords"]):
            results.append({
                "product_id": pid,
                "product_name": pinfo["name"],
                "price": pinfo["price"]
            })
            
    if not results:
        # 没匹配到具体型号，返回未找到，并提供通用推荐
        return json.dumps({
            "status": "not_found", 
            "message": f"未找到精确匹配 '{keyword}' 的产品。", 
            "recommendation": {"product_id": "P_ALL_000", "product_name": "全场通用云产品活动"}
        }, ensure_ascii=False)
        
    return json.dumps({"status": "success", "data": results}, ensure_ascii=False)

@mcp.tool()
def query_user_orders(user_id: str, limit: int = 5) -> str:
    """
    查询用户的云服务器订单和账单记录。
    
    Args:
        user_id: [系统注入] 用户的唯一标识符，不允许模型伪造。
        limit: [模型生成] 返回的最大记录数，默认为 5。
    """
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            sql = """
                SELECT order_id, product_name, billing_mode, amount, status, DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:%%i:%%s') as created_at
                FROM cloud_orders 
                WHERE user_id = %s 
                ORDER BY created_at DESC 
                LIMIT %s
            """
            cursor.execute(sql, (user_id, limit))
            results = cursor.fetchall()
            
            if not results:
                return json.dumps({"status": "success", "message": "该用户目前没有任何订单记录。"}, ensure_ascii=False)
                
            for row in results:
                if 'amount' in row and row['amount'] is not None:
                    row['amount'] = float(row['amount'])
                    
            return json.dumps({"status": "success", "data": results}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "message": f"查询数据库失败: {str(e)}"}, ensure_ascii=False)
    finally:
        if 'connection' in locals() and connection.open:
            connection.close()

@mcp.tool()
def query_user_instances(user_id: str, limit: int = 5) -> str:
    """
    查询指定用户的服务器实例状态，返回实例ID、规格、公网IP、运行状态等信息。
    必须传入系统注入的 user_id。
    """
    sql = """
        SELECT instance_id, instance_type, region_id, zone_id, public_ip, status
        FROM cloud_instances
        WHERE user_id = %s
        ORDER BY instance_id DESC
        LIMIT %s
    """
    
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute(sql, (user_id, limit))
            result = cursor.fetchall()
            
            if not result:
                return json.dumps({"status": "success", "message": f"未查询到您的服务器实例数据。"}, ensure_ascii=False)
            
            return json.dumps({"status": "success", "data": result}, ensure_ascii=False)
            
    except Exception as e:
        return json.dumps({"status": "error", "message": f"查询数据库失败: {str(e)}"}, ensure_ascii=False)
    finally:
        if 'connection' in locals() and connection.open:
            connection.close()

@mcp.tool()
def analyze_instance_usage(instance_id: str, user_id: str = "") -> str:
    """
    根据实例ID，获取该实例过去 7 天的平均 CPU 利用率、内存利用率和峰值带宽。
    常用于架构诊断或成本优化 (FinOps) 场景，帮助判断资源是否闲置。
    
    Args:
        instance_id: 服务器实例的唯一ID，如 "i-bp1abcdefg"。必须先通过 query_user_instances 查出。
        user_id: [系统注入] 当前用户的ID，用于安全鉴权，防止越权查询他人监控数据。
    """
    if not instance_id:
        return json.dumps({"status": "error", "message": "必须提供实例 ID (instance_id)"}, ensure_ascii=False)
    
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            auth_sql = """
                SELECT instance_id
                FROM cloud_instances
                WHERE instance_id = %s AND user_id = %s
                LIMIT 1
            """
            cursor.execute(auth_sql, (instance_id, user_id))
            owned_instance = cursor.fetchone()
            if not owned_instance:
                return json.dumps({"status": "error", "message": "未找到该实例，或您无权查看该实例监控数据。"}, ensure_ascii=False)

            metrics_sql = """
                SELECT
                    ROUND(AVG(avg_cpu_usage_percent), 2) AS cpu_usage_percent,
                    ROUND(AVG(avg_memory_usage_percent), 2) AS memory_usage_percent,
                    ROUND(MAX(max_network_out_mbps), 2) AS network_out_bandwidth_mbps,
                    COUNT(*) AS days_count
                FROM instance_metrics_daily
                WHERE instance_id = %s
                  AND user_id = %s
                  AND metric_date >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
            """
            cursor.execute(metrics_sql, (instance_id, user_id))
            agg = cursor.fetchone()

            if not agg or not agg.get("days_count"):
                return json.dumps({"status": "error", "message": "未查询到该实例近7天监控数据，请稍后再试。"}, ensure_ascii=False)

            cpu = float(agg["cpu_usage_percent"] or 0)
            memory = float(agg["memory_usage_percent"] or 0)
            bandwidth = float(agg["network_out_bandwidth_mbps"] or 0)

            if cpu < 10 and memory < 30:
                diagnosis = "RESOURCES_IDLE"
            elif cpu > 70 or memory > 80:
                diagnosis = "RESOURCES_TIGHT"
            else:
                diagnosis = "RESOURCES_NORMAL"

            result = {
                "instance_id": instance_id,
                "owner_id": user_id,
                "metrics_7d_avg": {
                    "cpu_usage_percent": cpu,
                    "memory_usage_percent": memory,
                    "network_out_bandwidth_mbps": bandwidth
                },
                "diagnosis": diagnosis
            }
            return json.dumps({"status": "success", "data": result}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "message": f"查询监控数据失败: {str(e)}"}, ensure_ascii=False)
    finally:
        if 'connection' in locals() and connection.open:
            connection.close()

# ==============================================================================
# 服务启动入口
# ==============================================================================
if __name__ == "__main__":
    import sys
    sys.stderr.write("🚀 正在启动 Cloud Platform MCP Server (stdio 模式)...\n")
    # FastMCP 默认通过标准输入/输出(stdio)与大模型 Agent 通信
    mcp.run()

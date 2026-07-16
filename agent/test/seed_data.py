"""
MySQL 测试数据生成脚本。
运行前确保 MySQL 已启动，.env 里填好 MYSQL 配置。
用法：python test/seed_data.py
"""

import os
import sys
import random
import json
from datetime import datetime, timedelta
from decimal import Decimal

# 将父目录添加到导入路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv
dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

import pymysql
from pymysql.cursors import DictCursor

# ============================================================
# 数据库连接
# ============================================================
def get_conn():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "cloud_platform"),
        cursorclass=DictCursor,
    )

# ============================================================
# 建表
# ============================================================
DDL = """
CREATE TABLE IF NOT EXISTS cloud_orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL UNIQUE,
    user_id VARCHAR(64) NOT NULL,
    product_name VARCHAR(128) NOT NULL,
    billing_mode VARCHAR(32) NOT NULL COMMENT '包年包月/按量计费',
    amount DECIMAL(12,2) NOT NULL,
    status VARCHAR(16) NOT NULL COMMENT 'Paid/Expired/Refunded',
    created_at DATETIME NOT NULL,
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cloud_instances (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    instance_id VARCHAR(64) NOT NULL UNIQUE,
    user_id VARCHAR(64) NOT NULL,
    instance_type VARCHAR(64) NOT NULL,
    region_id VARCHAR(32) NOT NULL,
    zone_id VARCHAR(32) NOT NULL,
    public_ip VARCHAR(16),
    status VARCHAR(16) NOT NULL COMMENT 'Running/Stopped/Expired',
    INDEX idx_user_id (user_id),
    INDEX idx_instance_id (instance_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS instance_metrics_daily (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    instance_id VARCHAR(64) NOT NULL,
    user_id VARCHAR(64) NOT NULL,
    metric_date DATE NOT NULL,
    avg_cpu_usage_percent DECIMAL(5,2) NOT NULL,
    avg_memory_usage_percent DECIMAL(5,2) NOT NULL,
    max_network_out_mbps DECIMAL(8,2) NOT NULL,
    INDEX idx_instance_user (instance_id, user_id),
    INDEX idx_metric_date (metric_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

# ============================================================
# 测试数据
# ============================================================
USERS = ["user_1001", "user_1002", "user_1003"]

PRODUCTS = [
    ("ecs.g8a.xlarge", "ECS 第八代通用型", "包年包月", 299.00),
    ("ecs.c7.8xlarge", "ECS 第七代计算型", "包年包月", 1299.00),
    ("ecs.gn7i-c8g1.2xlarge", "GPU 计算型", "按量计费", 3500.00),
    ("rds.mysql.ha", "RDS MySQL 高可用版", "包年包月", 599.00),
    ("oss.standard", "OSS 标准存储", "按量计费", 89.00),
    ("ecs.g7.xlarge", "ECS 第七代通用型", "包年包月", 459.00),
    ("slb.std", "SLB 负载均衡", "按量计费", 178.00),
    ("nat.gw.small", "NAT 网关", "按量计费", 129.00),
]

INSTANCE_TYPES = [
    ("ecs.g8a.xlarge", "cn-beijing", "cn-beijing-a"),
    ("ecs.c7.8xlarge", "cn-beijing", "cn-beijing-b"),
    ("ecs.gn7i-c8g1.2xlarge", "cn-shanghai", "cn-shanghai-a"),
    ("ecs.g7.xlarge", "cn-hangzhou", "cn-hangzhou-b"),
    ("ecs.g8a.xlarge", "cn-beijing", "cn-beijing-a"),
    ("ecs.c7.8xlarge", "cn-shanghai", "cn-shanghai-b"),
    ("ecs.g7.xlarge", "cn-beijing", "cn-beijing-a"),
]

ORDERS_STATUS = ["Paid", "Paid", "Paid", "Expired", "Refunded"]

def random_ip():
    return f"{random.randint(10, 200)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"

def seed():
    conn = get_conn()
    cursor = conn.cursor()

    # 1. 建表
    print("📦 建表...")
    for stmt in DDL.split(";"):
        stmt = stmt.strip()
        if stmt:
            cursor.execute(stmt)

    # 2. 清空旧数据
    for tbl in ["cloud_orders", "cloud_instances", "instance_metrics_daily"]:
        cursor.execute(f"TRUNCATE TABLE {tbl}")

    # 3. 生成订单 (每个用户 5-8 条)
    print("📋 生成订单数据...")
    order_count = 0
    for uid in USERS:
        num_orders = random.randint(5, 8)
        for i in range(num_orders):
            prod = random.choice(PRODUCTS)
            order_id = f"ord_{uid}_{int(datetime.now().timestamp())}_{i}"
            days_ago = random.randint(0, 90)
            created = datetime.now() - timedelta(days=days_ago)
            amount = prod[3] * random.choice([1, 1, 1, 2, 3, 6, 12])
            status = random.choice(ORDERS_STATUS)
            cursor.execute(
                "INSERT INTO cloud_orders (order_id, user_id, product_name, billing_mode, amount, status, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (order_id, uid, prod[1], prod[2], amount, status, created)
            )
            order_count += 1
    print(f"   ✅ 生成 {order_count} 条订单")

    # 4. 生成实例 (每个用户 2-4 台)
    print("🖥️ 生成实例数据...")
    instance_count = 0
    for uid in USERS:
        num_instances = random.randint(2, 4)
        for i in range(num_instances):
            it = random.choice(INSTANCE_TYPES)
            inst_id = f"i-{uid[-4:]}{instance_count:04d}"
            status = random.choice(["Running", "Running", "Running", "Stopped", "Expired"])
            cursor.execute(
                "INSERT INTO cloud_instances (instance_id, user_id, instance_type, region_id, zone_id, public_ip, status) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (inst_id, uid, it[0], it[1], it[2], random_ip(), status)
            )
            instance_count += 1
    print(f"   ✅ 生成 {instance_count} 条实例")

    # 5. 生成监控数据 (每个实例近 30 天)
    print("📊 生成监控数据...")
    metrics_count = 0
    cursor.execute("SELECT instance_id, user_id FROM cloud_instances WHERE status = 'Running'")
    running_instances = cursor.fetchall()
    for inst in running_instances:
        for day_offset in range(30):
            d = datetime.now() - timedelta(days=day_offset)
            # 模拟不同实例的负载特征
            base_cpu = random.uniform(2, 95)
            base_mem = random.uniform(10, 90)
            base_net = random.uniform(0.5, 200)

            # 有些实例闲置 (CPU < 10)
            if random.random() < 0.25:
                base_cpu = random.uniform(1, 8)
                base_mem = random.uniform(5, 25)
                base_net = random.uniform(0.1, 5)

            cursor.execute(
                "INSERT INTO instance_metrics_daily (instance_id, user_id, metric_date, avg_cpu_usage_percent, avg_memory_usage_percent, max_network_out_mbps) VALUES (%s, %s, %s, %s, %s, %s)",
                (inst["instance_id"], inst["user_id"], d, round(base_cpu, 2), round(base_mem, 2), round(base_net, 2))
            )
            metrics_count += 1
    print(f"   ✅ 生成 {metrics_count} 条监控数据")

    conn.commit()
    cursor.close()
    conn.close()
    print("\n🎉 测试数据生成完成！")
    print("=" * 40)
    print("用户列表：", USERS)
    print("每个用户有 5-8 条订单记录")
    print("每个用户有 2-4 台实例")
    print("每台运行中的实例有 30 天监控数据")
    print("=" * 40)

if __name__ == "__main__":
    seed()

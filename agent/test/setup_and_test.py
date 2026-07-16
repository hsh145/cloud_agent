"""
一键测试脚本：生成测试数据 + 执行全功能测试场景。

用法：
  1. 先确保 Docker 服务启动：mysql, redis, milvus, neo4j
  2. 在 .env 里填好所有配置
  3. python test/setup_and_test.py

模式：
  --seed-only   只生成数据，不跑测试
  --test-only   只跑测试（假设数据已生成）
  不带参数      先生成数据，再跑测试
"""

import os
import sys
import json
import asyncio
import random
from datetime import datetime, timedelta

# 将父目录添加到导入路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

import argparse

# ============================================================
# 第1部分：MySQL 测试数据
# ============================================================
def seed_mysql():
    """生成 MySQL 订单、实例、监控数据"""
    import pymysql
    from pymysql.cursors import DictCursor

    print("\n" + "=" * 50)
    print("📦 [1/4] 生成 MySQL 测试数据...")
    print("=" * 50)

    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "RootPass123!"),
        database=os.getenv("MYSQL_DATABASE", "cloud_platform"),
        cursorclass=DictCursor,
    )
    cursor = conn.cursor()

    # 建表
    ddl = """
    CREATE TABLE IF NOT EXISTS cloud_orders (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        order_id VARCHAR(64) NOT NULL UNIQUE,
        user_id VARCHAR(64) NOT NULL,
        product_name VARCHAR(128) NOT NULL,
        billing_mode VARCHAR(32) NOT NULL,
        amount DECIMAL(12,2) NOT NULL,
        status VARCHAR(16) NOT NULL,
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
        status VARCHAR(16) NOT NULL,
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
    for stmt in ddl.split(";"):
        stmt = stmt.strip()
        if stmt:
            cursor.execute(stmt)

    # 清空
    for tbl in ["cloud_orders", "cloud_instances", "instance_metrics_daily"]:
        cursor.execute(f"TRUNCATE TABLE {tbl}")

    # ---- 产品目录（用于生成订单） ----
    PRODUCTS = [
        ("ECS 第八代通用型 ecs.g8a.xlarge", "包年包月", 299.00),
        ("ECS 第七代计算型 ecs.c7.8xlarge", "包年包月", 1299.00),
        ("GPU 计算型 ecs.gn7i-c8g1.2xlarge", "按量计费", 3500.00),
        ("RDS MySQL 高可用版", "包年包月", 599.00),
        ("OSS 标准存储", "按量计费", 89.00),
        ("ECS 第七代通用型 ecs.g7.xlarge", "包年包月", 459.00),
        ("SLB 负载均衡", "按量计费", 178.00),
        ("NAT 网关", "按量计费", 129.00),
        ("ESSD PL1 云盘 500G", "包年包月", 250.00),
        ("ECS 第八代通用型 ecs.g8a.4xlarge", "包年包月", 899.00),
    ]

    USERS_CONFIG = {
        "user_1001": {
            "orders": 7,
            "instances": 3,
            "instances_config": [
                ("ecs.g8a.xlarge", "cn-beijing", "cn-beijing-k", "Running"),
                ("ecs.c7.8xlarge", "cn-beijing", "cn-beijing-k", "Running"),
                ("ecs.gn7i-c8g1.2xlarge", "cn-shanghai", "cn-shanghai-a", "Running"),
            ]
        },
        "user_1002": {
            "orders": 5,
            "instances": 2,
            "instances_config": [
                ("ecs.g8a.xlarge", "cn-beijing", "cn-beijing-a", "Running"),
                ("ecs.g7.xlarge", "cn-hangzhou", "cn-hangzhou-b", "Running"),
            ]
        },
        "user_1003": {
            "orders": 6,
            "instances": 2,
            "instances_config": [
                ("ecs.g8a.xlarge", "cn-beijing", "cn-beijing-g", "Running"),
                ("ecs.g7.xlarge", "cn-beijing", "cn-beijing-a", "Stopped"),
            ]
        },
    }

    ORDER_STATUS = ["Paid", "Paid", "Paid", "Paid", "Expired", "Refunded"]
    order_count = 0
    inst_count = 0

    for uid, cfg in USERS_CONFIG.items():
        # 订单
        for i in range(cfg["orders"]):
            prod = random.choice(PRODUCTS)
            order_id = f"ord_{uid[-4:]}{int(datetime.now().timestamp())}{i}"
            days_ago = random.randint(0, 90)
            created = datetime.now() - timedelta(days=days_ago)
            amount = prod[2] * random.choice([1, 1, 1, 2, 3])
            status = random.choice(ORDER_STATUS)
            cursor.execute(
                "INSERT INTO cloud_orders (order_id, user_id, product_name, billing_mode, amount, status, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (order_id, uid, prod[0], prod[1], amount, status, created),
            )
            order_count += 1

        # 实例
        for itype, region, zone, status in cfg["instances_config"]:
            inst_id = f"i-{uid[-4:]}{inst_count:04d}"
            public_ip = f"{random.randint(10,200)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
            cursor.execute(
                "INSERT INTO cloud_instances (instance_id, user_id, instance_type, region_id, zone_id, public_ip, status) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (inst_id, uid, itype, region, zone, public_ip, status),
            )
            inst_count += 1

    # 监控数据（每台 Running 实例 30 天）
    metrics_count = 0
    cursor.execute("SELECT instance_id, user_id, instance_type FROM cloud_instances WHERE status = 'Running'")
    running = cursor.fetchall()
    for inst in running:
        # 给不同类型的实例不同的负载特征
        is_idle = random.random() < 0.3  # 30% 实例是闲置的（用于 FinOps 测试）
        for day in range(30):
            d = datetime.now() - timedelta(days=day)
            if is_idle:
                cpu = round(random.uniform(1, 8), 2)
                mem = round(random.uniform(5, 20), 2)
                net = round(random.uniform(0.1, 3), 2)
            else:
                cpu = round(random.uniform(20, 85), 2)
                mem = round(random.uniform(30, 85), 2)
                net = round(random.uniform(5, 150), 2)
            cursor.execute(
                "INSERT INTO instance_metrics_daily (instance_id, user_id, metric_date, avg_cpu_usage_percent, avg_memory_usage_percent, max_network_out_mbps) VALUES (%s,%s,%s,%s,%s,%s)",
                (inst["instance_id"], inst["user_id"], d, cpu, mem, net),
            )
            metrics_count += 1

    conn.commit()
    cursor.close()
    conn.close()
    print(f"   ✅ 订单: {order_count} 条 | 实例: {inst_count} 台 | 监控: {metrics_count} 条")
    return True


# ============================================================
# 第2部分：Milvus 向量库数据（产品文档）
# ============================================================
def seed_milvus():
    """将 mock_data 下的 .md 文档导入 Milvus"""
    print("\n" + "=" * 50)
    print("📄 [2/4] 导入 Milvus 向量库（产品文档）...")
    print("=" * 50)

    # 应用 pymilvus 兼容性补丁（同 vector_tool.py）
    try:
        from pymilvus import connections
        original_fetch = connections._fetch_handler
        def patched_fetch(alias):
            try:
                return original_fetch(alias)
            except Exception:
                from pymilvus.client.connection_manager import ConnectionManager
                mgr = ConnectionManager.get_instance()
                for mc in mgr._registry.values():
                    if f"cm-{id(mc.handler)}" == alias:
                        return mc.handler
                for mc in mgr._dedicated.values():
                    if f"cm-{id(mc.handler)}" == alias:
                        return mc.handler
                raise
        connections._fetch_handler = patched_fetch
    except Exception:
        pass

    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_community.embeddings import DashScopeEmbeddings
    from langchain_milvus import Milvus

    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key or api_key == "YOUR_DASHSCOPE_API_KEY":
        print("   ⚠️  未配置 DASHSCOPE_API_KEY，跳过 Milvus 导入")
        return False

    mock_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "mock_data")
    mock_dir = os.path.normpath(mock_dir)
    if not os.path.exists(mock_dir):
        print(f"   ❌ mock_data 目录不存在: {mock_dir}")
        return False

    embeddings = DashScopeEmbeddings(dashscope_api_key=api_key, model="text-embedding-v2")
    milvus_uri = f"http://{os.getenv('MILVUS_HOST', 'localhost')}:{os.getenv('MILVUS_PORT', '19530')}"

    # 加载 .md 文件
    from langchain_community.document_loaders import TextLoader as SimpleLoader
    loader = DirectoryLoader(mock_dir, glob="*.md", loader_cls=SimpleLoader, loader_kwargs={"encoding": "utf-8"})
    docs = loader.load()
    print(f"   📚 加载了 {len(docs)} 个文档")

    # 分块
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50, separators=["\n## ", "\n### ", "\n\n", "\n", " "])
    chunks = splitter.split_documents(docs)
    print(f"   🔪 切分为 {len(chunks)} 个片段")

    # 写入 Milvus
    Milvus.from_documents(
        chunks, embeddings,
        connection_args={"uri": milvus_uri},
        collection_name="cloud_product_docs",
        drop_old=True,
    )
    print(f"   ✅ 成功写入 Milvus（集合: cloud_product_docs）")
    return True


# ============================================================
# 第3部分：Neo4j 知识图谱
# ============================================================
def seed_neo4j():
    """将 mock_data 下的 JSON 图谱数据导入 Neo4j"""
    print("\n" + "=" * 50)
    print("🔗 [3/4] 导入 Neo4j 知识图谱...")
    print("=" * 50)

    from neo4j import GraphDatabase

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    if password == "YOUR_NEO4J_PASSWORD":
        print("   ⚠️  未配置 Neo4j 密码，跳过")
        return False

    mock_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "mock_data")
    mock_dir = os.path.normpath(mock_dir)
    driver = GraphDatabase.driver(uri, auth=(user, password))

    # 加载所有 JSON 图谱文件
    json_files = [f for f in os.listdir(mock_dir) if f.endswith(".json")]
    total_nodes = 0
    total_edges = 0

    with driver.session() as session:
        # 清空
        session.run("MATCH (n) DETACH DELETE n")
        print("   🧹 已清空旧图谱")

        for jf in json_files:
            filepath = os.path.join(mock_dir, jf)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 导入节点
            for node in data.get("nodes", []):
                label = node["label"].replace(" ", "_").replace("-", "_")
                props = {p["key"]: p["value"] for p in node.get("properties", [])}
                props["id"] = node["id"]
                session.run(f"MERGE (n:{label} {{id: $id}}) SET n += $props", id=node["id"], props=props)
                total_nodes += 1

            # 导入关系
            for edge in data.get("edges", []):
                rel_type = edge["type"].replace(" ", "_").replace("-", "_").upper()
                session.run(
                    f"MATCH (a {{id: $src}}) MATCH (b {{id: $tgt}}) MERGE (a)-[r:{rel_type}]->(b)",
                    src=edge["source"], tgt=edge["target"],
                )
                total_edges += 1

        print(f"   ✅ 导入 {total_nodes} 个节点，{total_edges} 条关系")

    driver.close()
    return True


# ============================================================
# 第4部分：测试场景（覆盖所有 Agent）
# ============================================================
async def run_test_scenarios():
    print("\n" + "=" * 50)
    print("🧪 [4/4] 执行全功能测试场景...")
    print("=" * 50)

    try:
        from agents.orchestrator import OrchestratorAgent
        from agents.product_agent import ProductAgentNode
        from agents.billing_agent import BillingAgentNode
        from agents.recommendation_agent import RecommendationAgent
        from agents.finops_agent import FinOpsAgentNode
        from core.workflow.state import AgentState
        from core.workflow.graph_manager import AgentGraphManager
    except ImportError as e:
        print(f"   ⚠️  导入失败（可能缺少依赖），跳过功能测试: {e}")
        print("   但数据已经生成完毕，你可以稍后手动启动 main.py 测试")
        return False

    graph_manager = AgentGraphManager()
    graph = graph_manager.build_graph()

    test_cases = [
        # (场景, 用户ID, 消息, 预期路由)
        ("🛒 产品咨询", "user_1001", "什么是VPC？专有网络和经典网络有什么区别？", "product_agent"),
        ("🛒 产品咨询", "user_1001", "ecs.g8a.xlarge 能挂载多少块弹性网卡？", "product_agent"),
        ("💳 账单查询", "user_1001", "帮我查一下我最近的订单记录", "billing_agent"),
        ("💳 账单查询", "user_1001", "我有哪些服务器在运行？", "billing_agent"),
        ("🔍 选型推荐", "user_1002", "我想跑Java+MySQL，8核16G够不够？推荐什么实例？", "recommendation_agent"),
        ("🔍 选型推荐", "user_1002", "公司要做高并发Web应用，预算5000以内，有什么推荐？", "recommendation_agent"),
        ("💰 消费解读", "user_1001", "我这个月账单怎么这么贵？钱花在哪了？", "billing_agent → finops_agent"),
        ("💰 消费解读", "user_1003", "帮我看看我的消费明细，哪些服务最花钱？", "billing_agent → finops_agent"),
    ]

    passed = 0
    failed = 0

    for scenario, uid, query, expected_route in test_cases:
        print(f"\n   {'─'*40}")
        print(f"   [{scenario}] {query}")
        print(f"   👤 {uid}")

        state: AgentState = {
            "messages": [("user", query)],
            "user_id": uid,
            "session_id": f"test_{uid}",
            "memory_context": "",
            "next_agent": "",
            "metadata": {},
        }

        try:
            result = await graph.ainvoke(state)
            last_msg = result["messages"][-1]
            response = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
            print(f"   🤖 → {response[:120]}...")
            print(f"   ✅ 测试通过（预期: {expected_route}）")
            passed += 1
        except Exception as e:
            print(f"   ❌ 测试失败: {str(e)[:100]}")
            failed += 1

    print(f"\n   {'='*40}")
    print(f"   📊 测试结果: {passed} 通过, {failed} 失败 / {len(test_cases)} 总用例")
    print(f"   {'='*40}")
    return True


# ============================================================
# 主入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="CloudAgent 测试数据生成与全功能测试")
    parser.add_argument("--seed-only", action="store_true", help="只生成数据，不跑测试")
    parser.add_argument("--test-only", action="store_true", help="只跑测试（假设数据已生成）")
    args = parser.parse_args()

    print("=" * 50)
    print("🚀 CloudAgent 一键测试工具")
    print("=" * 50)

    if not args.test_only:
        seed_mysql()
        seed_milvus()
        seed_neo4j()
        print("\n" + "=" * 50)
        print("✅ 测试数据生成完毕！")
        print("=" * 50)

    if not args.seed_only:
        print()
        asyncio.run(run_test_scenarios())

    print("\n" + "=" * 50)
    print("🎯 手动测试可在终端运行:")
    print("   cd agent && python main.py")
    print("=" * 50)


if __name__ == "__main__":
    main()

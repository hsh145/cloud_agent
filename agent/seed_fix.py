"""
修复脚本 v2 — 直接用 MilvusClient 写入向量数据（绕过 langchain_milvus 连接问题）。
"""
import os, sys, json
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / '.env')

def seed_milvus_direct():
    """用 MilvusClient + DashScopeEmbeddings 直接写库"""
    print("\n" + "=" * 50)
    print("Milvus 向量库（MilvusClient 直写）...")
    print("=" * 50)

    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key or api_key == "YOUR_DASHSCOPE_API_KEY":
        print("  DASHSCOPE_API_KEY 未配置，跳过")
        return False

    mock_dir = ROOT / "mock_data"
    if not mock_dir.exists():
        print(f"  mock_data 不存在: {mock_dir}")
        return False

    # 1. 读文档
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    loader = DirectoryLoader(str(mock_dir), glob="*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"})
    docs = loader.load()
    print(f"  加载 {len(docs)} 个文档")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500, chunk_overlap=50,
        separators=["\n## ", "\n### ", "\n\n", "\n", " "]
    )
    chunks = splitter.split_documents(docs)
    print(f"  切分为 {len(chunks)} 个片段")

    # 2. 生成 embeddings
    from langchain_community.embeddings import DashScopeEmbeddings
    embeddings = DashScopeEmbeddings(dashscope_api_key=api_key, model="text-embedding-v2")

    texts = [c.page_content for c in chunks]
    metas = [c.metadata for c in chunks]
    print(f"  调用 embedding 模型生成向量（{len(texts)} 条）...")
    vectors = embeddings.embed_documents(texts)
    dim = len(vectors[0])
    print(f"  向量维度: {dim}")

    # 3. 用 MilvusClient 写入
    from pymilvus import MilvusClient
    client = MilvusClient(uri="http://127.0.0.1:19530")

    # 删旧集重建
    if "cloud_product_docs" in client.list_collections():
        client.drop_collection("cloud_product_docs")
        print("  已删除旧集合 cloud_product_docs")

    client.create_collection(
        collection_name="cloud_product_docs",
        dimension=dim,
        metric_type="IP",
        auto_id=True,
    )
    print("  已创建新集合 cloud_product_docs")

    # 插入
    data = []
    for i, (vec, meta, txt) in enumerate(zip(vectors, metas, texts)):
        data.append({
            "vector": vec,
            "text": txt,
            "source": meta.get("source", ""),
        })
        # 分批提交
        if len(data) >= 20:
            client.insert("cloud_product_docs", data)
            data = []

    if data:
        client.insert("cloud_product_docs", data)

    # 建索引（加速搜索）
    from pymilvus import IndexParams, IndexType, MetricType
    idx = IndexParams(
        field_name="vector",
        index_type=IndexType.IVF_FLAT,
        metric_type=MetricType.IP,
        params={"nlist": 128}
    )
    client.create_index("cloud_product_docs", idx)
    client.close()
    print(f"  成功写入 {len(chunks)} 条向量到 cloud_product_docs")
    return True


def seed_neo4j():
    """修复 Neo4j 写入"""
    print("\n" + "=" * 50)
    print("Neo4j 知识图谱...")
    print("=" * 50)

    mock_dir = ROOT / "mock_data"
    json_files = sorted(mock_dir.glob("*.json"))
    if not json_files:
        print("  mock_data 下没有 JSON 文件，跳过")
        return False

    from neo4j import GraphDatabase
    uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:17687")
    password = os.getenv("NEO4J_PASSWORD", "")
    if password == "YOUR_NEO4J_PASSWORD":
        print("  Neo4j 密码未配置，跳过")
        return False

    driver = GraphDatabase.driver(uri, auth=("neo4j", password))
    total_nodes = 0
    total_edges = 0

    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
        print("  已清空旧图谱")

        for jf in json_files:
            with open(jf, "r", encoding="utf-8") as f:
                data = json.load(f)

            for node in data.get("nodes", []):
                label = node["label"].replace(" ", "_").replace("-", "_")
                props = {p["key"]: p["value"] for p in node.get("properties", [])}
                props["id"] = node["id"]
                session.run(f"MERGE (n:{label} {{id: $id}}) SET n += $props", id=node["id"], props=props)
                total_nodes += 1

            for edge in data.get("edges", []):
                rel_type = edge["type"].replace(" ", "_").replace("-", "_").upper()
                session.run(
                    f"MATCH (a {{id: $src}}) MATCH (b {{id: $tgt}}) MERGE (a)-[r:{rel_type}]->(b)",
                    src=edge["source"], tgt=edge["target"],
                )
                total_edges += 1

            print(f"  {jf.name}: {len(data.get('nodes',[]))} nodes, {len(data.get('edges',[]))} edges")

        print(f"  总计: {total_nodes} nodes, {total_edges} edges")

    driver.close()
    return True


def verify():
    print("\n" + "=" * 50)
    print("验证...")
    print("=" * 50)

    from pymilvus import MilvusClient
    client = MilvusClient(uri="http://127.0.0.1:19530")
    print(f"  Milvus collections: {client.list_collections()}")
    if "cloud_product_docs" in client.list_collections():
        n = client.query("cloud_product_docs", output_fields=["count(*)"], limit=1)
        print(f"  cloud_product_docs stats ok")
    client.close()

    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://127.0.0.1:17687"),
        auth=("neo4j", os.getenv("NEO4J_PASSWORD", ""))
    )
    with driver.session() as session:
        result = session.run("MATCH (n) RETURN count(n) AS cnt")
        print(f"  Neo4j 总节点数: {result.single()['cnt']}")
    driver.close()

    print("\nAll done!")


if __name__ == "__main__":
    seed_milvus_direct()
    seed_neo4j()
    verify()

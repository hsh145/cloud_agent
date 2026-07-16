import os
import re
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import tool

# 加载环境变量
dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

# 全局单例
_graph_driver = None
_graph_llm = None


def _get_driver():
    global _graph_driver
    if _graph_driver is not None:
        return _graph_driver
    from neo4j import GraphDatabase
    uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:17687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "Neo4j123!")
    _graph_driver = GraphDatabase.driver(uri, auth=(user, password))
    print("  Neo4j driver initialized")
    return _graph_driver


def _get_llm():
    global _graph_llm
    if _graph_llm is not None:
        return _graph_llm
    _graph_llm = ChatOpenAI(
        api_key=os.getenv("DASHSCOPE_API_KEY"),
        model=os.getenv("MODEL", "qwen-plus"),
        base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        temperature=0,
    )
    return _graph_llm


def _extract_keywords(query: str) -> list[str]:
    lower_query = query.lower()
    tokens = re.findall(r"[a-z0-9._-]+", lower_query)
    cn_tokens = re.findall(r"[一-鿿]{2,}", query)
    keywords = []
    for token in tokens + cn_tokens:
        if len(token.strip()) >= 2 and token not in keywords:
            keywords.append(token.strip())
    if not keywords:
        keywords.append(lower_query[:20] if lower_query else "ecs")
    return keywords[:10]


def _build_schema_text(driver) -> str:
    """轻量获取图 schema（无需 APOC）"""
    with driver.session() as session:
        labels = [r["label"] for r in session.run("CALL db.labels()")]
        rel_types = [r["relationshipType"] for r in session.run("CALL db.relationshipTypes()")]

        # 取部分节点标签的属性示例
        prop_lines = []
        for lbl in sorted(labels)[:15]:  # 取前15个标签
            row = session.run(f"MATCH (n:`{lbl}`) RETURN properties(n) AS props LIMIT 1").single()
            if row and row["props"]:
                keys = list(row["props"].keys())[:8]
                prop_lines.append(f"  - [{lbl}]: {keys}")

    return (
        f"Node labels ({len(labels)}): {labels[:20]}...\n"
        f"Relationship types ({len(rel_types)}): {rel_types[:30]}...\n"
        f"Sample properties:\n" + "\n".join(prop_lines)
    )


def query_graph_llm(query: str) -> str:
    """先用关键词精确匹配，再让 LLM 解释结果"""
    driver = _get_driver()
    keywords = _extract_keywords(query)

    # 构建关键词匹配 WHERE 子句
    or_clauses = []
    for k in keywords:
        or_clauses.append(
            f"toLower(coalesce(n.id, '')) CONTAINS toLower('{k}') "
            f"OR toLower(coalesce(n.name, '')) CONTAINS toLower('{k}')"
        )
    kw_where = " OR ".join(or_clauses)

    # 找到匹配的节点，取出它和它的关系
    match_cypher = f"""
    MATCH (n)
    WHERE {kw_where}
    OPTIONAL MATCH (n)-[r]-(connected)
    RETURN labels(n) AS node_labels, n.id AS node_id,
           n.name AS node_name,
           properties(n) AS node_props,
           collect(DISTINCT {{rel: type(r), target_id: connected.id, target_labels: labels(connected)}}) AS connections
    LIMIT 5
    """
    try:
        with driver.session() as session:
            raw = session.run(match_cypher).data()
    except Exception as e:
        return f"[Error] Query failed: {e}"

    if not raw:
        return ""

    # 用 LLM 整理为自然语言回答
    llm = _get_llm()
    explain_prompt = PromptTemplate.from_template("""
You are a cloud product expert. Below are results from a cloud product knowledge graph.
Explain them in Chinese as a clear, professional answer to the user's question.

User question: {query}

Graph results:
{results}

Instructions:
- Focus on answering the user's specific question
- Include specific numbers and configuration details from the graph
- If the data shows limits (e.g., ENI count, bandwidth, vCPU), state them clearly
- Do NOT mention "knowledge graph" or "graph query" — just give the answer
- If the results don't fully answer the question, still report what you found
""")
    answer = (explain_prompt | llm).invoke({
        "query": query,
        "results": str(raw)
    }).content
    return answer


def _fallback_graph_keyword_search(query: str) -> str:
    """原始全文本关键词检索（不用 APOC）"""
    driver = _get_driver()
    keywords = _extract_keywords(query)

    where_clauses = []
    for k in keywords:
        where_clauses.append(
            f"toLower(coalesce(n.id, '')) CONTAINS '{k}' "
            f"OR toLower(coalesce(n.name, '')) CONTAINS '{k}' "
            f"OR toLower(coalesce(n.description, '')) CONTAINS '{k}'"
        )
    node_where = " OR ".join(where_clauses)

    node_cypher = f"""
    MATCH (n)
    WHERE {node_where}
    RETURN labels(n) AS labels, coalesce(n.id, n.name, '') AS node_key, properties(n) AS props
    LIMIT 8
    """

    rel_where_clauses = []
    for k in keywords:
        rel_where_clauses.append(
            f"toLower(coalesce(a.id, '')) CONTAINS '{k}' "
            f"OR toLower(coalesce(a.name, '')) CONTAINS '{k}' "
            f"OR toLower(coalesce(b.id, '')) CONTAINS '{k}' "
            f"OR toLower(coalesce(b.name, '')) CONTAINS '{k}'"
        )
    rel_where = " OR ".join(rel_where_clauses)

    rel_cypher = f"""
    MATCH (a)-[r]->(b)
    WHERE {rel_where}
    RETURN labels(a) AS from_labels, coalesce(a.id, a.name, '') AS from_node,
           type(r) AS rel, labels(b) AS to_labels, coalesce(b.id, b.name, '') AS to_node
    LIMIT 8
    """

    try:
        with driver.session() as session:
            nodes = session.run(node_cypher).data()
            relations = session.run(rel_cypher).data()
    except Exception as exc:
        return f""

    if not nodes and not relations:
        return ""

    parts = ["[Knowledge Graph] Keyword search results:"]
    if nodes:
        parts.append("Nodes:")
        for row in nodes:
            labels = ",".join(row.get("labels", []))
            node_key = row.get("node_key", "")
            props = row.get("props", {})
            parts.append(f"  [{labels}] {node_key} {props}")
    if relations:
        parts.append("Relations:")
        for row in relations:
            from_labels = ",".join(row.get("from_labels", []))
            to_labels = ",".join(row.get("to_labels", []))
            parts.append(
                f"  [{from_labels}] {row.get('from_node', '')} "
                f"-[{row.get('rel', '')}]-> "
                f"[{to_labels}] {row.get('to_node', '')}"
            )
    return "\n".join(parts)


@tool
def query_knowledge_graph(query: str) -> str:
    """
    查询云产品知识图谱。
    当用户询问云产品的架构、包含关系、配置限制（例如：ecs.g8a.xlarge能挂载几块网卡？北京可用区有哪些实例？退款有什么限制？）时，使用此工具。
    输入参数 query 必须是明确的自然语言查询句子。
    """
    # 第1步：LLM 驱动的关键词 → 关系查询
    result = query_graph_llm(query)
    if result:
        return result

    # 第2步：降级到文本关键词搜索
    fallback = _fallback_graph_keyword_search(query)
    if fallback and "not found" not in fallback.lower():
        return fallback

    return "The knowledge graph does not contain information relevant to this question."

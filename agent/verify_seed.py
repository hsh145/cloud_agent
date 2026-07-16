"""验证 Milvus + Neo4j 数据"""
from pymilvus import MilvusClient

mc = MilvusClient(uri='http://127.0.0.1:19530')
print('Milvus collections:', mc.list_collections())
if 'cloud_product_docs' in mc.list_collections():
    print('  cloud_product_docs EXISTS')
mc.close()

from neo4j import GraphDatabase
driver = GraphDatabase.driver('bolt://127.0.0.1:17687', auth=('neo4j', 'Neo4j123!'))
with driver.session() as session:
    r = session.run('MATCH (n) RETURN count(n) AS total').single()
    print('Neo4j total nodes:', r['total'])
driver.close()
print('Both OK')

"""Neo4j 种子数据写入"""
import json, os
from dotenv import load_dotenv
from pathlib import Path
from neo4j import GraphDatabase

load_dotenv(Path(__file__).parent / '.env')

uri = os.getenv('NEO4J_URI', 'bolt://127.0.0.1:17687')
pw = os.getenv('NEO4J_PASSWORD', 'Neo4j123!')
print('Neo4j:', uri)

driver = GraphDatabase.driver(uri, auth=('neo4j', pw))
mock_dir = Path(__file__).parent / 'mock_data'
total_n, total_e = 0, 0

with driver.session() as session:
    session.run('MATCH (n) DETACH DELETE n')
    print('Cleared')
    for jf in sorted(mock_dir.glob('*.json')):
        with open(jf, encoding='utf-8') as f:
            data = json.load(f)
        for node in data.get('nodes', []):
            label = node['label'].replace(' ','_').replace('-','_')
            props = {p['key']:p['value'] for p in node.get('properties',[])}
            props['id'] = node['id']
            session.run(f'MERGE (n:{label} {{id: $id}}) SET n += $props', id=node['id'], props=props)
            total_n += 1
        for edge in data.get('edges', []):
            rel = edge['type'].replace(' ','_').replace('-','_').upper()
            session.run(f'MATCH (a {{id: $src}}) MATCH (b {{id: $tgt}}) MERGE (a)-[r:{rel}]->(b)', src=edge['source'], tgt=edge['target'])
            total_e += 1
        print(f'  {jf.name}: ok')

print(f'Total: {total_n} nodes, {total_e} edges')
driver.close()

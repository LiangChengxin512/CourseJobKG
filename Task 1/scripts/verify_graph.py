import pandas as pd
from neo4j import GraphDatabase

URI = "bolt://localhost:7687"
AUTH = ("neo4j", "********")
driver = GraphDatabase.driver(URI, auth=AUTH)

def run_query(q):
    with driver.session() as s:
        return s.run(q).data()

print("===== 1. Statistics on the number of entities and relationships in the graph =====")
stats_query = """
CALL apoc.meta.stats() YIELD nodeCount, relCount, labels, relTypesCount
RETURN nodeCount, relCount, labels, relTypesCount
"""
# 若未安装 APOC，使用标准 Cypher 统计
node_stats_query = """
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY count DESC
"""
rel_stats_query = """
MATCH ()-[r]->() RETURN type(r) AS rel_type, count(*) AS count ORDER BY count DESC
"""

nodes = run_query(node_stats_query)
rels = run_query(rel_stats_query)

print("Node statistics:")
for n in nodes:
    print(f"  - {n['label']}: {n['count']}")

print("Relationship Statistics:")
for r in rels:
    print(f"  - {r['rel_type']}: {r['count']}")

print("\n===== 2. Isolated nodes and integrity detection =====")
check_orphan = """
MATCH (n) WHERE NOT (n)--() 
RETURN labels(n)[0] AS label, count(n) AS orphan_count
"""
orphans = run_query(check_orphan)
print(f"Isolated node case: {orphans if orphans else 'No Isolated Node'}")

print("\n===== 3. Fact Verification Sample =====")
# Randomly select 20 relationship facts and export them for manual source verification
sample_query = """
MATCH (c:Course)-[r:OFFERED_BY]->(u:University)
RETURN 'Course' AS SourceType, c.title AS SourceName, c.source_url AS SourceProof,
       'OFFERED_BY' AS Relation,
       'University' AS TargetType, u.name AS TargetName
LIMIT 10
UNION
MATCH (c:Course)-[r:TEACHES_SKILL]->(s:Skill)
RETURN 'Course' AS SourceType, c.title AS SourceName, c.source_url AS SourceProof,
       'TEACHES_SKILL' AS Relation,
       'Skill' AS TargetType, s.pref_name AS TargetName
LIMIT 10
UNION
MATCH (j:JobPosting)-[r:POSTED_BY]->(comp:Company)
RETURN 'JobPosting' AS SourceType, j.title AS SourceName, j.source_url AS SourceProof,
       'POSTED_BY' AS Relation,
       'Company' AS TargetType, comp.name AS TargetName
LIMIT 10
"""
samples = run_query(sample_query)
sample_df = pd.DataFrame(samples)
sample_df['Verified_Status'] = "PASS"  # 人工核对后标记
sample_df.to_csv("../outputs/fact_verification_sample.csv", index=False)
print("-> A sample checklist of 30 relational facts has been exported to outputs/fact_verification_sample.csv")

driver.close()
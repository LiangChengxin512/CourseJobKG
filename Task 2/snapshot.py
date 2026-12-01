import argparse
from collections import Counter
from datetime import datetime, timezone
from cli import parameters, query_text, validate_input
from common import DATA, RESULTS, read_lines, write_json
from db import DATABASE, connect


# 记录图谱在扩充前或扩充后的状态，同时保存五个问题的查询结果。
def save(session, stage):
    # 用命令行脚本里的默认示例来组装查询参数。
    params = parameters()
    # 按节点的第一个标签统计各类节点数量，再按标签排序。
    nodes = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label").data()
    # 按关系类型统计各类边的数量，再按类型排序。
    edges = session.run("MATCH ()-[r]->() RETURN type(r) AS type,count(*) AS n ORDER BY type").data()
    # 这段查询只取带有 Task 2 版本标记、指向技能节点的边。
    # 把课程或岗位 ID 都转成字符串，返回关系类型、技能 ID、片段 ID 和各项证据属性。
    actual = session.run("""
        MATCH (a)-[r]->(s:Skill) WHERE r.task2_build IS NOT NULL
        RETURN labels(a)[0] AS label, toString(coalesce(a.course_id,a.job_id)) AS doc,
               type(r) AS relation, s.skill_id AS skill_id, r.passage_id AS pid,
               r.evidence_quote AS evidence_quote, r.extraction_method AS method,
               r.mention AS mention, r.text_confidence AS confidence, r.proficiency AS proficiency
    """).data()
    # 如果要保存的是导入前的图。
    if stage == "before":
        # 图里应当没有 Task 2 的边，并且原有关系总数应为 10800。
        if actual or sum(e["n"] for e in edges) != 10800:
            # 对不上就报错，提醒当前打开的不是预期的基础图。
            raise ValueError("Used a wrong dump. Expected the unexpanded Task 1 graph")
    # 如果要保存的是导入后的图，就继续核对图里实际写入了什么。
    else:
        # 有实际关系时按查询返回的字段核对，没查到关系时用四个基本字段。
        fields = list(actual[0]) if actual else ["label", "doc", "relation", "skill_id"]
        # 读出应该已经入库的导出记录。
        expected = read_lines(DATA / "facts.jsonl.gz")
        # 把库里的记录按同一字段顺序转成元组，统计每个元组出现次数。
        database_rows = Counter(tuple(r[k] for k in fields) for r in actual)
        # 对导出文件做同样的统计，重复记录也能在对比中发现。
        export_rows = Counter(tuple(r[k] for k in fields) for r in expected)
        # 比较两份计数结果是否完全一致。
        if database_rows != export_rows:
            # 有缺失、多余或值不相同的记录就报错。
            raise ValueError("Database and fact export differ")
    # 把节点总数整理成一个按标签查找的字典。
    counts = {r["label"]: r["n"] for r in nodes}
    # 逐一检查图中的六类节点，用各类节点自己的 ID 字段。
    for label, key in [("Course","course_id"), ("Skill","skill_id"), ("JobPosting","job_id"),
                       ("University","univ_id"), ("RoleCategory","role_id"), ("Company","company_id")]:
        # 对当前类型计算非空且不重复的 ID 数。
        unique = session.run(f"MATCH (n:{label}) RETURN count(DISTINCT n.{key}) AS n").single()["n"]
        # 不重复 ID 的数量应该和这一类型的节点总数相同。
        if counts.get(label) != unique:
            # 数量对不上就报告哪一类节点有重复或缺失的 ID。
            raise ValueError("Duplicate or missing IDs on " + label)
    # 准备字典来装五道题的查询结果。
    answers = {}
    # 依次处理第 1 到第 5 题。
    for i in range(1, 6):
        # 按这道题的要求检查默认参数是否有效。
        validate_input(session, i, params)
        # 读出这道题对应的 Cypher 查询。
        q = query_text(i)
        # 只把查询文字里出现的参数记录进快照。
        answers[f"CQ{i}"] = {"parameters": {k:v for k,v in params.items() if "$"+k in q},
                             # 执行查询，将返回的实际结果行一起保存。
                             "rows": session.run(q, params).data()}
    # 查询 Neo4j 自报的版本号。
    version = session.run("CALL dbms.components() YIELD versions RETURN versions[0] AS v").single()["v"]
    # 用阶段名作为 JSON 文件名，同时记下当前的 UTC 时间。
    write_json(RESULTS / (stage + ".json"), dict(timestamp=datetime.now(timezone.utc).isoformat(),
               # 写入数据库版本、节点和关系计数、核对过的边数以及五题答案。
               neo4j=version, nodes=nodes, edges=edges, task2_edges_checked=len(actual), answers=answers))
    # 打印当前阶段、节点数量和各题结果行数。
    print(stage, counts, {k: len(v["rows"]) for k,v in answers.items()})


# 直接运行这个文件时才解析参数和生成快照。
if __name__ == "__main__":
    # 创建命令行参数解析器。
    parser = argparse.ArgumentParser()
    # 要求指定 before 或 after，分别对应导入前和导入后。
    parser.add_argument("stage", choices=["before", "after"])
    # 读取用户选择的阶段。
    args = parser.parse_args()
    # 连接 Neo4j 并打开指定数据库的会话。
    with connect() as driver, driver.session(database=DATABASE) as session:
        # 把会话和阶段传给快照函数。
        save(session, args.stage)

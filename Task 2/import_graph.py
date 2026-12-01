import hashlib
import json
from collections import defaultdict
from common import DATA, read_lines
from db import DATABASE, connect

TYPES = {"Course": ("course_id", {"TEACHES_SKILL", "REQUIRES_SKILL"}),
         "JobPosting": ("job_id", {"REQUIRES_SKILL", "PREFERS_SKILL"})}


# 在一次写入事务里，把抽取结果整理成节点和关系，批量写进图数据库。
def load(tx, facts, catalog, digest):
    # 限定在已有 Task 1 基礎的副本執行；同一個交易失敗時一併回復。
    # 统计基础图中岗位归属角色的关系数。
    count = tx.run("MATCH (:JobPosting)-[r:BELONGS_TO_ROLE]->(:RoleCategory) RETURN count(r) AS n").single()["n"]
    # 本项目预期 Task 1 的基础图里有 2000 条这类关系。
    if count != 2000:
        # 数量对不上就停止，并提示先恢复基础图。
        raise ValueError("Expected the 2,000 Task 1 job-role links. Restore the Task 1 baseline first.")
    # 取出库中已经登记过的 Task 2 导出版本，重复值只保留一次。
    versions = tx.run("MATCH ()-[r]->() WHERE r.task2_build IS NOT NULL "
                      "RETURN collect(DISTINCT r.task2_build) AS versions").single()["versions"]
    # 已有 Task 2 版本时，只允许使用相同版本再次导入。
    if versions and versions != [digest]:
        # 版本不同就中止，避免把两批结果混写到同一个基础图里。
        raise ValueError("Different Task 2 export already loaded. Start with a fresh Task 1 copy.")
    # 建一个字典，把端点类型和关系类型相同的记录放在一组。
    grouped = defaultdict(list)
    # 逐条处理准备导入的关系。
    for f in facts:
        # 拿到来源节点的标签，以及这条边的关系类型。
        label, rel = f["label"], f["relation"]
        # 检查这种来源和关系的组合是否在允许列表里。
        if label not in TYPES or rel not in TYPES[label][1]:
            # 组合无效就报错，事务会撤回。
            raise ValueError("Invalid endpoint or relationship")
        # 用技能 ID 从目录查出标准名称和分类等信息。
        s = catalog[f["skill_id"]]
        # 岗位 ID 转为整数以配合库里的类型，课程 ID 保持原样。
        grouped[label, rel].append(dict(f, doc=int(f["doc"]) if label == "JobPosting" else f["doc"],
                                        # 把技能名称、类别和别名附到待导入的这条记录上。
                                        name=s["name"], category=s["category"], aliases=s["aliases"],
                                        # 同时附上分类体系引用，后面用它核对技能身份。
                                        uri=s["taxonomy_ref"]))
    # 逐组导入，同组使用同样的节点标签和关系类型。
    for (label, rel), rows in grouped.items():
        # 根据来源类型选择岗位 ID 或课程 ID 作为查找字段。
        key = TYPES[label][0]
        # 查询先用 UNWIND 把一批参数拆成一行一行，再按 ID 匹配已有的课程或岗位。
        # 按技能 ID 匹配或创建技能节点。新建时填首选名、类别和分类引用。
        # 只有技能的分类引用一致才往下走，再更新显示名和别名，并匹配或创建关系。
        # 在边上写入版本、抽取方法、原文、技能写法及原文位置，方便追查证据。
        # 沿用已有的来源和置信度，另外单独记录本次证据分数和技能等级。
        # 用断言类型标明边来自课程标签还是正文，最后返回处理到的关系行数。
        query = f"""
        UNWIND $rows AS row
        MATCH (parent:{label} {{{key}: row.doc}})
        MERGE (s:Skill {{skill_id: row.skill_id}})
        ON CREATE SET s.pref_name=row.name, s.category=row.category, s.taxonomy_ref=row.uri
        WITH parent, s, row WHERE s.taxonomy_ref=row.uri
        SET s.display_name=row.name, s.aliases=row.aliases
        MERGE (parent)-[r:{rel}]->(s)
        SET r.task2_build=$digest, r.extraction_method=row.method,
            r.evidence_quote=row.evidence_quote, r.mention=row.mention,
            r.passage_id=row.pid, r.field=row.field, r.start=row.start,
            r.source=coalesce(r.source, CASE row.method WHEN 'tag_dictionary'
                     THEN 'coursera_tags_normalized' ELSE 'task2_text' END),
            r.confidence=coalesce(r.confidence,row.confidence), r.text_confidence=row.confidence,
            r.proficiency=row.proficiency,
            r.assertion=CASE row.method WHEN 'tag_dictionary' THEN 'derived_from_tag'
                         ELSE 'text_supported' END
        RETURN count(r) AS n
        """
        # 每 400 条分成一批，依次提交给同一个事务。
        for i in range(0, len(rows), 400):
            # 从这组记录中取出当前批次。
            batch = rows[i:i + 400]
            # 执行查询并取回数据库报告的关系行数。
            n = tx.run(query, rows=batch, digest=digest).single()["n"]
            # 返回数和提交数不同，说明有记录没有按预期处理。
            if n != len(batch):
                # 抛出错误并回滚，提示检查来源、技能身份或重复边。
                raise ValueError("Missing source, conflicting skill identity or duplicate edge")


# 读取导出文件并写入配置所指的 Neo4j 数据库。
def main():
    # 当前判断只允许库名为 neo4j，其他库名会退出。
    if DATABASE != "neo4j":
        # 库名不符时显示代码里写好的退出提示。
        raise SystemExit("Use a dedicated database named task2. See Steps.")
    # 读取准备入库的关系和证据。
    facts = read_lines(DATA / "facts.jsonl.gz")
    # 读入技能目录的所有记录。
    catalog_rows = read_lines(DATA / "catalog.jsonl")
    # 把目录改成按技能 ID 查找的字典。
    catalog = {s["skill_id"]: s for s in catalog_rows}
    # 對解壓後的內容計算雜湊，重跑 gzip 的時間戳記不會改變版本。
    # 将目录和关系一起转成 JSON，键按固定顺序排列，并直接保留中文字符。
    payload = json.dumps([catalog_rows, facts], ensure_ascii=False, sort_keys=True)
    # 对这些实际内容算 SHA-256，得到本次导出的版本号。
    digest = hashlib.sha256(payload.encode()).hexdigest()
    # 打开驱动和指定数据库的会话，用完后自动关闭。
    with connect() as driver, driver.session(database=DATABASE) as session:
        # 把导入交给一个写事务处理，任意一批报错都能整体撤回。
        session.execute_write(load, facts, catalog, digest)
    # 打印导出的关系条数和本次导入版本。
    print("Imported", len(facts), "facts. Build", digest)


# 直接运行这个文件时才执行导入。
if __name__ == "__main__":
    # 调用主函数读取文件并写入图数据库。
    main()

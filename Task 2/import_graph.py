import hashlib
import json
from collections import defaultdict
from common import DATA, read_lines
from db import DATABASE, connect

TYPES = {"Course": ("course_id", {"TEACHES_SKILL", "REQUIRES_SKILL"}),
         "JobPosting": ("job_id", {"REQUIRES_SKILL", "PREFERS_SKILL"})}


def load(tx, facts, catalog, digest):
    # 限定在已有 Task 1 基礎的副本執行；同一個交易失敗時一併回復。
    count = tx.run("MATCH (:JobPosting)-[r:BELONGS_TO_ROLE]->(:RoleCategory) RETURN count(r) AS n").single()["n"]
    if count != 2000:
        raise ValueError("Expected the 2,000 Task 1 job-role links. Restore the Task 1 baseline first.")
    versions = tx.run("MATCH ()-[r]->() WHERE r.task2_build IS NOT NULL "
                      "RETURN collect(DISTINCT r.task2_build) AS versions").single()["versions"]
    if versions and versions != [digest]:
        raise ValueError("Different Task 2 export already loaded. Start with a fresh Task 1 copy.")
    grouped = defaultdict(list)
    for f in facts:
        label, rel = f["label"], f["relation"]
        if label not in TYPES or rel not in TYPES[label][1]:
            raise ValueError("Invalid endpoint or relationship")
        s = catalog[f["skill_id"]]
        grouped[label, rel].append(dict(f, doc=int(f["doc"]) if label == "JobPosting" else f["doc"],
                                        name=s["name"], category=s["category"], aliases=s["aliases"],
                                        uri=s["taxonomy_ref"]))
    for (label, rel), rows in grouped.items():
        key = TYPES[label][0]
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
        for i in range(0, len(rows), 400):
            batch = rows[i:i + 400]
            n = tx.run(query, rows=batch, digest=digest).single()["n"]
            if n != len(batch):
                raise ValueError("Missing source, conflicting skill identity or duplicate edge")


def main():
    if DATABASE != "task2":
        raise SystemExit("Use a dedicated database named task2. See Steps.")
    facts = read_lines(DATA / "facts.jsonl.gz")
    catalog_rows = read_lines(DATA / "catalog.jsonl")
    catalog = {s["skill_id"]: s for s in catalog_rows}
    # 對解壓後的內容計算雜湊，重跑 gzip 的時間戳記不會改變版本。
    payload = json.dumps([catalog_rows, facts], ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    with connect() as driver, driver.session(database=DATABASE) as session:
        session.execute_write(load, facts, catalog, digest)
    print("Imported", len(facts), "facts. Build", digest)


if __name__ == "__main__":
    main()

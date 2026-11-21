import argparse
from collections import Counter
from datetime import datetime, timezone
from cli import parameters, query_text, validate_input
from common import DATA, RESULTS, read_lines, write_json
from db import DATABASE, connect


def save(session, stage):
    params = parameters()
    nodes = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label").data()
    edges = session.run("MATCH ()-[r]->() RETURN type(r) AS type,count(*) AS n ORDER BY type").data()
    actual = session.run("""
        MATCH (a)-[r]->(s:Skill) WHERE r.task2_build IS NOT NULL
        RETURN labels(a)[0] AS label, toString(coalesce(a.course_id,a.job_id)) AS doc,
               type(r) AS relation, s.skill_id AS skill_id, r.passage_id AS pid,
               r.evidence_quote AS evidence_quote, r.extraction_method AS method,
               r.mention AS mention, r.text_confidence AS confidence, r.proficiency AS proficiency
    """).data()
    if stage == "before":
        if actual or sum(e["n"] for e in edges) != 10800:
            raise ValueError("Used a wrong dump. Expected the unexpanded Task 1 graph")
    else:
        fields = list(actual[0]) if actual else ["label", "doc", "relation", "skill_id"]
        expected = read_lines(DATA / "facts.jsonl.gz")
        database_rows = Counter(tuple(r[k] for k in fields) for r in actual)
        export_rows = Counter(tuple(r[k] for k in fields) for r in expected)
        if database_rows != export_rows:
            raise ValueError("Database and fact export differ")
    counts = {r["label"]: r["n"] for r in nodes}
    for label, key in [("Course","course_id"), ("Skill","skill_id"), ("JobPosting","job_id"),
                       ("University","univ_id"), ("RoleCategory","role_id"), ("Company","company_id")]:
        unique = session.run(f"MATCH (n:{label}) RETURN count(DISTINCT n.{key}) AS n").single()["n"]
        if counts.get(label) != unique:
            raise ValueError("Duplicate or missing IDs on " + label)
    answers = {}
    for i in range(1, 6):
        validate_input(session, i, params)
        q = query_text(i)
        answers[f"CQ{i}"] = {"parameters": {k:v for k,v in params.items() if "$"+k in q},
                             "rows": session.run(q, params).data()}
    version = session.run("CALL dbms.components() YIELD versions RETURN versions[0] AS v").single()["v"]
    write_json(RESULTS / (stage + ".json"), dict(timestamp=datetime.now(timezone.utc).isoformat(),
               neo4j=version, nodes=nodes, edges=edges, task2_edges_checked=len(actual), answers=answers))
    print(stage, counts, {k: len(v["rows"]) for k,v in answers.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["before", "after"])
    args = parser.parse_args()
    with connect() as driver, driver.session(database=DATABASE) as session:
        save(session, args.stage)

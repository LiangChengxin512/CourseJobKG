import argparse
import json

from common import DATA, ROOT, read_lines
from db import DATABASE, connect

DEFAULT_JOB = 3886457142
DEFAULT_ROLE = "role_data_eng"
DEFAULT_COURSES = ["c_sql_data_science", "c_scala_spark_big_data"]
QUESTIONS = [
    "Find courses for a job and their recorded prerequisites",
    "Find skill gaps for someone who knows Python and SQL",
    "Rank the five most required skills for a role",
    "Match completed courses to jobs at 80 percent coverage",
    "Find beginner courses that prepare for an advanced course",
]


def query_text(cq):
    return (ROOT / "queries" / f"CQ{cq}.cypher").read_text(encoding="utf-8")


def skill_id(name):
    for s in read_lines(DATA / "catalog.jsonl"):
        if name == s["skill_id"] or name.casefold() in {a.casefold() for a in [s["name"], *s["aliases"]]}:
            return s["skill_id"]
    raise ValueError("Unknown skill: " + name)


def parameters(job=DEFAULT_JOB, role=DEFAULT_ROLE, known=("Python", "SQL"), courses=DEFAULT_COURSES):
    return dict(job_id=job, role_id=role, known_skills=[skill_id(k) for k in known], courses=courses)


def validate_input(session, cq, params):
    if cq in (1, 2):
        ok = session.run("MATCH (j:JobPosting {job_id:$job_id}) RETURN j.job_id", params).single()
        if not ok:
            raise ValueError("Job ID is absent from the Task 1 graph.")
    if cq == 3:
        ok = session.run("MATCH (r:RoleCategory {role_id:$role_id}) RETURN r.role_id", params).single()
        if not ok:
            raise ValueError("Unknown role ID. See clean_roles.csv.")
    if cq == 4:
        found = session.run("MATCH (c:Course) WHERE c.course_id IN $courses "
                            "RETURN collect(c.course_id) AS ids", params).single()["ids"]
        missing = set(params["courses"]) - set(found)
        if missing:
            raise ValueError("Unknown course IDs: " + ", ".join(sorted(missing)))


def trace(session, doc, skill):
    label, key = ("JobPosting", "job_id") if doc.isdigit() else ("Course", "course_id")
    q = f"""
    MATCH (a:{label} {{{key}: $doc}})-[r]->(s:Skill {{skill_id:$skill}})
    RETURN a.title AS source, a.source_url AS source_url, type(r) AS relation,
           s.skill_id AS skill_id, s.taxonomy_ref AS taxonomy_ref, r.source AS origin,
           r.extraction_method AS method, r.passage_id AS passage_id, r.mention AS mention,
           r.text_confidence AS evidence_grade, r.proficiency AS proficiency,
           r.evidence_quote AS evidence_quote
    ORDER BY relation
    """
    return session.run(q, doc=int(doc) if doc.isdigit() else doc, skill=skill_id(skill)).data()


def main():
    parser = argparse.ArgumentParser(description="Course and job knowledge graph")
    parser.add_argument("command", nargs="?", choices=["1", "2", "3", "4", "5", "trace"])
    parser.add_argument("--job", type=int, default=DEFAULT_JOB)
    parser.add_argument("--role", default=DEFAULT_ROLE)
    parser.add_argument("--known", nargs="*", default=["Python", "SQL"])
    parser.add_argument("--courses", nargs="+", default=DEFAULT_COURSES)
    parser.add_argument("--limit", type=int, default=5, help="Display at most this many rows; 0 shows all")
    parser.add_argument("--cypher", action="store_true", help="Print the query and its parameters")
    parser.add_argument("--doc", help="Source ID for trace")
    parser.add_argument("--skill", help="Catalog name or ID for trace")
    args = parser.parse_args()
    if not args.command:
        for n, question in enumerate(QUESTIONS, 1):
            print(f"{n}. {question}")
        args.command = input("Choose question [1-5]: ").strip()
    if args.command not in ["1", "2", "3", "4", "5", "trace"] or args.limit < 0:
        parser.error("Choose 1 to 5 or trace, and a non-negative limit.")
    if args.command == "trace" and not (args.doc and args.skill):
        parser.error("trace requires --doc and --skill.")
    with connect() as driver, driver.session(database=DATABASE) as session:
        if args.command == "trace":
            rows = trace(session, args.doc, args.skill)
        else:
            cq = int(args.command)
            params = parameters(args.job, args.role, args.known, args.courses)
            validate_input(session, cq, params)
            query = query_text(cq)
            if args.cypher:
                print(query, json.dumps({k: v for k, v in params.items() if "$" + k in query}))
            rows = session.run(query, params).data()
            if cq == 2 and not rows:
                count = session.run("MATCH (:JobPosting {job_id:$job_id})-[r:REQUIRES_SKILL]->(:Skill) "
                                    "RETURN count(r) AS total", params).single()["total"]
                if count:
                    print("The known skills cover all recorded requirements.")
                else:
                    print("This job has no recorded required skills. Its gap is unknown.")
    visible = rows[:args.limit] if args.limit else rows
    print(f"{len(rows)} result rows. Showing {len(visible)}.")
    for row in visible:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc))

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


# 按题号读取对应的 Cypher 查询文件。
def query_text(cq):
    # 拼出查询文件的路径，用 UTF-8 读出文件里的全部文字。
    return (ROOT / "queries" / f"CQ{cq}.cypher").read_text(encoding="utf-8")


# 把用户输入的技能名称、别名或 ID 转成字典里的标准 ID。
def skill_id(name):
    # 逐条查技能目录。
    for s in read_lines(DATA / "catalog.jsonl"):
        # 技能 ID 要完全相同，名称和别名则忽略大小写再比。
        if name == s["skill_id"] or name.casefold() in {a.casefold() for a in [s["name"], *s["aliases"]]}:
            # 找到匹配项就返回它的技能 ID。
            return s["skill_id"]
    # 全部找完还没匹配上，就提示这是未知技能。
    raise ValueError("Unknown skill: " + name)


# 把岗位、角色、已会技能和已学课程整理成查询参数。
def parameters(job=DEFAULT_JOB, role=DEFAULT_ROLE, known=("Python", "SQL"), courses=DEFAULT_COURSES):
    # 已会技能先逐个换成技能 ID，其他参数直接放进字典。
    return dict(job_id=job, role_id=role, known_skills=[skill_id(k) for k in known], courses=courses)


# 查数据库确认当前问题需要的岗位、角色或课程确实存在。
def validate_input(session, cq, params):
    # 第 1、2 题都要用岗位 ID。
    if cq in (1, 2):
        # 按岗位 ID 找一个岗位节点，单独取查询返回的这条记录。
        ok = session.run("MATCH (j:JobPosting {job_id:$job_id}) RETURN j.job_id", params).single()
        # 没查到记录就认为岗位不存在。
        if not ok:
            # 抛出错误并说明基础图里没有这个岗位。
            raise ValueError("Job ID is absent from the Task 1 graph.")
    # 第 3 题需要确认角色 ID。
    if cq == 3:
        # 在角色分类节点里按 ID 查找。
        ok = session.run("MATCH (r:RoleCategory {role_id:$role_id}) RETURN r.role_id", params).single()
        # 如果这个角色没查到。
        if not ok:
            # 报错，并提示去清洗后的角色表找有效 ID。
            raise ValueError("Unknown role ID. See clean_roles.csv.")
    # 第 4 题要核对用户输入的一组课程。
    if cq == 4:
        # 一次查出这些课程里能在图中找到的 ID，合成一个列表。
        found = session.run("MATCH (c:Course) WHERE c.course_id IN $courses "
                            "RETURN collect(c.course_id) AS ids", params).single()["ids"]
        # 从输入 ID 集合里减掉查到的集合，剩下的就是缺失项。
        missing = set(params["courses"]) - set(found)
        # 有缺失的课程才报错。
        if missing:
            # 将缺失的 ID 排序后放进错误信息，方便用户修正。
            raise ValueError("Unknown course IDs: " + ", ".join(sorted(missing)))


# 查询指定岗位或课程到某项技能的关系，并把原文证据一起带回。
def trace(session, doc, skill):
    # 全是数字就当岗位 ID，否则当课程 ID，并选出相应的节点标签和 ID 字段。
    label, key = ("JobPosting", "job_id") if doc.isdigit() else ("Course", "course_id")
    # 这段 Cypher 按文档 ID 和技能 ID 找两者之间的边。
    # 返回来源标题和链接、关系类型、技能 ID 和分类引用、抽取方法、原文证据等，最后按关系类型排序。
    q = f"""
    MATCH (a:{label} {{{key}: $doc}})-[r]->(s:Skill {{skill_id:$skill}})
    RETURN a.title AS source, a.source_url AS source_url, type(r) AS relation,
           s.skill_id AS skill_id, s.taxonomy_ref AS taxonomy_ref, r.source AS origin,
           r.extraction_method AS method, r.passage_id AS passage_id, r.mention AS mention,
           r.text_confidence AS evidence_grade, r.proficiency AS proficiency,
           r.evidence_quote AS evidence_quote
    ORDER BY relation
    """
    # 岗位 ID 转成整数，技能名转成目录 ID，然后执行查询并拿到字典列表。
    return session.run(q, doc=int(doc) if doc.isdigit() else doc, skill=skill_id(skill)).data()


# 准备命令行入口，让用户选择题目或追查某条关系的证据。
def main():
    # 创建参数解析器，并设置帮助里的程序介绍。
    parser = argparse.ArgumentParser(description="Course and job knowledge graph")
    # 可以直接输入 1 到 5 的题号，或者用 trace 查证据，也可以先不填。
    parser.add_argument("command", nargs="?", choices=["1", "2", "3", "4", "5", "trace"])
    # 岗位参数按整数读取，省略时用脚本设好的示例岗位。
    parser.add_argument("--job", type=int, default=DEFAULT_JOB)
    # 可以指定角色 ID，省略时用示例角色。
    parser.add_argument("--role", default=DEFAULT_ROLE)
    # 已会技能可以填零个或多个，省略时默认会 Python 和 SQL。
    parser.add_argument("--known", nargs="*", default=["Python", "SQL"])
    # 已学课程参数一旦传入就要至少给一个 ID，省略时使用示例课程。
    parser.add_argument("--courses", nargs="+", default=DEFAULT_COURSES)
    # 默认最多显示五行，设置为 0 则全部显示。
    parser.add_argument("--limit", type=int, default=5, help="Display at most this many rows; 0 shows all")
    # 传入这个开关可以在执行题目查询前打印 Cypher 和用到的参数。
    parser.add_argument("--cypher", action="store_true", help="Print the query and its parameters")
    # trace 用这个参数接收岗位 ID 或课程 ID。
    parser.add_argument("--doc", help="Source ID for trace")
    # trace 用这个参数接收技能名或技能 ID。
    parser.add_argument("--skill", help="Catalog name or ID for trace")
    # 把终端输入解析成后面可读取的参数对象。
    args = parser.parse_args()
    # 如果运行时没有给题号或 trace，就显示交互菜单。
    if not args.command:
        # 遍历问题列表，题号从 1 开始。
        for n, question in enumerate(QUESTIONS, 1):
            # 逐行显示题号和对应的问题。
            print(f"{n}. {question}")
        # 读取用户输入，再去掉输入两端的空白。
        args.command = input("Choose question [1-5]: ").strip()
    # 拦下菜单里不存在的命令，以及小于 0 的显示行数。
    if args.command not in ["1", "2", "3", "4", "5", "trace"] or args.limit < 0:
        # 让参数解析器打印用法和错误，并结束运行。
        parser.error("Choose 1 to 5 or trace, and a non-negative limit.")
    # trace 需要同时指定文档和技能。
    if args.command == "trace" and not (args.doc and args.skill):
        # 缺任意一个就提示该补哪些参数。
        parser.error("trace requires --doc and --skill.")
    # 打开 Neo4j 驱动和指定库的会话，用完后自动关闭。
    with connect() as driver, driver.session(database=DATABASE) as session:
        # 如果用户要追查证据。
        if args.command == "trace":
            # 按给出的文档和技能查询相关关系的详细信息。
            rows = trace(session, args.doc, args.skill)
        # 其他合法命令对应五道问题中的一道。
        else:
            # 把命令里的题号转成整数。
            cq = int(args.command)
            # 将输入整理成数据库查询所用的参数。
            params = parameters(args.job, args.role, args.known, args.courses)
            # 先校验本题要用的 ID，避免拿无效 ID 直接查询。
            validate_input(session, cq, params)
            # 从文件读出本题的 Cypher。
            query = query_text(cq)
            # 看用户有没有打开打印查询的开关。
            if args.cypher:
                # 打印查询文本和查询里出现的参数，省去没用到的参数。
                print(query, json.dumps({k: v for k, v in params.items() if "$" + k in query}))
            # 真正执行查询，取出所有结果行。
            rows = session.run(query, params).data()
            # 第 2 题没有结果时，再查一下岗位本身有没有登记技能要求。
            if cq == 2 and not rows:
                # 数一数这个岗位连出了多少条必备技能关系。
                count = session.run("MATCH (:JobPosting {job_id:$job_id})-[r:REQUIRES_SKILL]->(:Skill) "
                                    "RETURN count(r) AS total", params).single()["total"]
                # 有必备技能关系又查不到缺项，说明已会技能覆盖了图中这些要求。
                if count:
                    # 把覆盖情况告诉用户。
                    print("The known skills cover all recorded requirements.")
                # 如果这个岗位连一条必备技能都没登记。
                else:
                    # 提醒用户目前缺少数据，无法判断技能差距。
                    print("This job has no recorded required skills. Its gap is unknown.")
    # 有显示上限就截取前几条，上限是 0 则保留全部。
    visible = rows[:args.limit] if args.limit else rows
    # 打印实际查到多少行、终端会显示多少行。
    print(f"{len(rows)} result rows. Showing {len(visible)}.")
    # 逐行遍历要展示的结果。
    for row in visible:
        # 每行以 JSON 格式打印，中文等字符直接显示。
        print(json.dumps(row, ensure_ascii=False))


# 直接运行文件时才走命令行入口。
if __name__ == "__main__":
    # 捕捉主流程主动抛出的输入类错误。
    try:
        # 执行命令行交互和查询。
        main()
    # 如果遇到 ValueError，就取出错误消息。
    except ValueError as exc:
        # 用这条消息退出，让用户直接看到错误原因。
        raise SystemExit(str(exc))

import hashlib
import re
from collections import Counter, defaultdict
from common import CLEAN, DATA, EVAL, RAW, ROOT, csv_rows, write_json, write_lines

WORK = ROOT / "work"
FIELDS = {"Course": ["Course Description"], "JobPosting": ["description", "skills_desc"]}


# 把名称整理成可以用来拼 ID 的短字符串。
def slug(text):
    # 先转小写，把连续的非英文字母或数字换成一个下划线，再去掉两端下划线。
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


# 把本项目的技能词表和 ESCO 分类对照起来，做成统一技能目录。
def build_catalog():
    # 找到原始 ESCO 技能表，按它的官方名称存成查找表。
    esco = {r["preferredLabel"]: r for r in csv_rows(next(RAW.rglob("skills_en.csv")))}
    # 读出 Task 1 已有技能 ID 对应的分类引用，方便沿用同一项技能的旧 ID。
    old = {r["skill_id"]: r["taxonomy_ref"] for r in csv_rows(CLEAN / "clean_skills.csv")}
    # 准备列表保存生成的技能目录。
    catalog = []
    # 逐条读取项目准备好的词表。
    for item in csv_rows(DATA / "vocabulary.csv"):
        # 取出项目给这项技能使用的标准名称。
        name = item["name"]
        # 用词表指定的 ESCO 名称查找对应概念。
        ref = esco.get(item["esco_label"])
        # 按竖线拆开词表里的别名，去掉空项和重复项。
        aliases = {a for a in item["aliases"].split("|") if a}
        # 如果找到了对应的 ESCO 条目，就沿用它的分类信息。
        if ref:
            # 拿到这项技能在 ESCO 中的概念链接。
            uri = ref["conceptUri"]
            # 先用 ESCO 的首选名称算出 Task 1 风格的技能 ID。
            skill_id = "sk_" + slug(ref["preferredLabel"])
            # 核对旧 ID 是否刚好指向同一个 ESCO 概念。
            if old.get(skill_id) != uri:
                # 如果没有对应的旧 ID 或旧 ID 指向其他概念，就用概念链接的最后一段生成新 ID。
                skill_id = "esco_" + uri.split("/")[-1]
            # 把 ESCO 首选名也放进可识别的名称里。
            aliases.add(ref["preferredLabel"])
            # 只採用事先核准的等義別名，避免把上位概念當作同義詞。
            # 把 ESCO 的首选名和备选名汇总，后面用来标出哪些已认可写法来自 ESCO。
            esco_forms = set(ref["altLabels"].splitlines()) | {ref["preferredLabel"]}
        # 没查到 ESCO 条目时，判断是配置写错了还是本来就没有映射。
        else:
            # 如果词表里明明填了 ESCO 名称，却找不到对应概念。
            if item["esco_label"]:
                # 报错并显示找不到的那个 ESCO 名称。
                raise ValueError("Missing ESCO concept: " + item["esco_label"])
            # 没有映射要求时，为项目自己的技能生成一个分类引用。
            uri = "coursejob:skill:" + slug(name)
            # 用技能名称生成 Task 2 自己的 ID。
            skill_id = "t2_" + slug(name)
            # 这项技能没有 ESCO 写法，先用空集合表示。
            esco_forms = set()
        # 标准名称已经单独保存，从别名集合里删掉它以免重复。
        aliases.discard(name)
        # 生成一条技能目录记录，放入 ID、标准名和类别。
        catalog.append(dict(skill_id=skill_id, name=name, category=item["category"],
                            # 同时保留分类引用，并把别名排序后写入。
                            taxonomy_ref=uri, aliases=sorted(aliases),
                            # 只标记同时出现在 ESCO 和本项目已接受名称中的写法。
                            esco_forms=sorted(esco_forms & (aliases | {name}))))
    # 对比不同 ID 的数量和记录总数，检查是否有两个技能用了同一 ID。
    if len({r["skill_id"] for r in catalog}) != len(catalog):
        # 如果 ID 重复就报错，避免后续查找时互相覆盖。
        raise ValueError("Duplicate catalog ID")
    # 返回整理完的技能目录。
    return catalog


# 把原始课程和岗位描述切成片段，保留能回到原文的位置。
def source_passages():
    # 循环处理两类输入，每一组指定节点类型、原表、清洗表和 ID 列。
    for label, filename, clean_file, key in [
        # 课程用 Coursera 原表和清洗后的课程表。
        ("Course", "Coursera.csv", "clean_courses.csv", "course_id"),
        # 岗位用招聘原表和清洗后的岗位表。
        ("JobPosting", "postings.csv", "clean_jobs.csv", "job_id"),
    ]:
        # 先把清洗表中的有效记录按 ID 存起来。
        parents = {r[key]: r for r in csv_rows(CLEAN / clean_file)}
        # 用集合记下已经接收过的原始文档 ID。
        seen = set()
        # 找到原表并逐行读取，同时保留从零开始的原始行号。
        for index, row in enumerate(csv_rows(next(RAW.rglob(filename)))):
            # 课程的 ID 要用链接来计算。
            if label == "Course":
                # 取链接的最后一段，整理成与 Task 1 一样的课程 ID。
                doc = "c_" + slug(row["Course URL"].split("/")[-1])
                # 如果课程没进入清洗表，或者课程链接对不上，就不采用这条原文。
                if doc not in parents or row["Course URL"] != parents[doc]["source_url"]:
                    # 跳过这条课程记录。
                    continue
            # 岗位有现成的 ID，走下面这个分支。
            else:
                # 直接读取原表里的岗位 ID。
                doc = row["job_id"]
            # 来源没在清洗表中，或者同一文档已经处理过，都跳过。
            if doc not in parents or doc in seen:
                # 继续读下一条原始记录。
                continue
            # 把这份文档标为已经接收。
            seen.add(doc)
            # 只遍历当前类型指定要提取的文字列。
            for field in FIELDS[label]:
                # 读取这个字段的原始内容。
                value = row[field]
                # 用原始欄位的字元位置切片，保留破損字元與大小寫供逐字核對。
                # 把字段开头的位置 0 作为第一个切点。
                cuts = [0]
                # 把换行、标点后的空白以及部分紧挨着的句子边界当作切分位置。
                for match in re.finditer(r"[\r\n]+|(?<=[.!?;])\s+|(?<=[a-z]\.)(?=[A-Z][a-z])", value):
                    # 把每次匹配开始的位置记为一个切点。
                    cuts.append(match.start())
                # 最后补上字段长度，让末尾文字也能切出来。
                cuts.append(len(value))
                # 把相邻的两个切点配成一组，作为这一段的起点和终点。
                for start, end in zip(cuts, cuts[1:]):
                    # 按起止位置切出原始片段。
                    chunk = value[start:end]
                    # 去掉片段两端的空白，得到实际要保存的引用。
                    quote = chunk.strip()
                    # 如果清理后什么都没有，就不产出片段。
                    if not quote:
                        # 跳过这段空内容。
                        continue
                    # 起点加上左侧被去掉的空白长度，让记录的坐标对准实际引用。
                    start += len(chunk) - len(chunk.lstrip())
                    # 用文档、字段和起点拼出片段 ID，并带上来源类型。
                    yield dict(pid=f"{doc}/{field}/{start}", label=label, doc=doc, field=field,
                               # 保存实际起点、原文、链接，并标记它是不是来自原表前四行。
                               start=start, text=quote, url=parents[doc]["source_url"], first=index < 4)
        # 完成这一类文档后，检查清洗表里的每个 ID 都找过原始记录。
        if seen != set(parents):
            # 缺少来源时，报错并给出缺少多少条。
            raise ValueError(f"Missing {label} source IDs: {len(set(parents) - seen)}")


# 按类别抽取评估片段，并额外选一些片段作为开发样本。
def sample_passages(passages, catalog):
    from extract import CUES, patterns
    # 用技能目录生成名称匹配规则，这里不需要返回的查找表。
    pattern, _ = patterns(catalog)
    # 按类别准备列表，后面每类独立抽样。
    groups = defaultdict(list)
    # 逐段查看可以抽样的原文。
    for p in passages:
        # 跳过来自原表前四行的片段，也跳过长度不在 25 到 420 字符之间的片段。
        if p["first"] or not 25 <= len(p["text"]) <= 420:
            # 这段不参与抽样，继续看下一段。
            continue
        # 先按来源分到课程其他或岗位其他。
        key = "course_other" if p["label"] == "Course" else "job_other"
        # 只有检测到目录里的技能名，才进一步检查关系类别。
        if pattern.search(p["text"]):
            # 按这类来源设定的顺序检查各类关系提示词。
            for kind, cue in CUES[p["label"]]:
                # 看当前类别的提示词能不能在原文里找到。
                if cue.search(p["text"]):
                    # 命中后就用来源类型加上关系类型作为分组名。
                    key = p["label"] + "_" + kind
                    # 找到第一个命中的类别就停止查找。
                    break
            # 如果命中技能名的片段来自岗位技能描述字段。
            if p["field"] == "skills_desc":
                # 用单独的岗位技能描述分组覆盖前面的分组结果。
                key = "skills_desc"
        # 给片段 ID 加上固定前缀再算哈希，用它决定可复现的抽样顺序。
        score = hashlib.sha256(("20261118/" + p["pid"]).encode()).hexdigest()
        # 把排序用的哈希和片段一起放到对应组。
        groups[key].append((score, p))
    # 准备评估样本、开发样本，以及记下已用文档的集合。
    selected, development, used = [], [], set()
    # 按固定顺序从课程和岗位关系类别中抽样。
    for key in ["Course_REQUIRES_SKILL", "Course_TEACHES_SKILL", "JobPosting_REQUIRES_SKILL",
                # 接着处理岗位优先技能、岗位技能描述，以及课程和岗位的其他组。
                "JobPosting_PREFERS_SKILL", "skills_desc", "course_other", "job_other"]:
        # 两个其他组各选 2 个评估片段，其余组各选 4 个。
        n = 2 if key.endswith("other") else 4
        # 准备列表，临时保存当前组挑中的片段。
        chosen = []
        # 对当前组按哈希值排序后依次取片段。
        for _, p in sorted(groups[key], key=lambda pair: pair[0]):
            # 如果这个文档前面已经贡献过片段。
            if p["doc"] in used:
                # 跳过当前片段，让样本分布在不同文档里。
                continue
            # 记下当前选中的片段所对应的文档。
            used.add(p["doc"])
            # 把片段带上分层名称，放进当前组的选中列表。
            chosen.append(dict(p, stratum=key))
            # 每组最多选到评估名额再加两个开发样本。
            if len(chosen) == n + 2:
                # 达到这个数量就停止扫描当前组。
                break
        # 检查这个组的样本能不能填满评估名额。
        if len(chosen) < n:
            # 名额没填够就报出是哪一组数据不足。
            raise ValueError("Too few passages in " + key)
        # 把前 n 条作为评估样本。
        selected.extend(chosen[:n])
        # 剩下的作为额外开发样本。
        development.extend(chosen[n:])
    # 把评估样本和开发样本分别返回。
    return selected, development


# 执行前期准备，生成技能目录、原文切片和抽样文件。
def main():
    # 创建保存工作文件的目录，已存在时直接沿用。
    WORK.mkdir(exist_ok=True)
    # 根据词表和 ESCO 数据生成技能目录。
    catalog = build_catalog()
    # 把技能目录写成 JSONL。
    write_lines(DATA / "catalog.jsonl", catalog)
    # 将原始文档切片并收集成列表，后面可以重复用。
    passages = list(source_passages())
    # 把所有切片写进压缩的工作文件。
    write_lines(WORK / "passages.jsonl.gz", passages)
    # 对所有切片分层抽样，分出评估部分和额外开发部分。
    test, additional = sample_passages(passages, catalog)
    # 单独保存评估片段，后面可以给它们标注和打分。
    write_lines(EVAL / "passages.jsonl", test)
    # 把评估和额外开发片段合起来，交给模型处理。
    write_lines(DATA / "model_passages.jsonl", test + additional)
    # 统计每个原文字段切出了多少段。
    counts = {f: sum(p["field"] == f for p in passages) for f in sum(FIELDS.values(), [])}
    # 按字段统计至少有一个非空片段的不同文档数。
    documents = {f: len({p["doc"] for p in passages if p["field"] == f}) for f in counts}
    # 保存片段数和有内容的文档数。
    write_json(DATA / "coverage.json", dict(passages=counts, nonempty_documents=documents,
               # 同时记录技能目录大小、评估片段数和模型处理片段数。
               catalog_size=len(catalog), evaluation=len(test), model_passages=len(test + additional)))
    # 在终端展示各字段片段数和评估样本的分组数量。
    print(counts, Counter(p["stratum"] for p in test))


# 直接运行该脚本时才生成准备阶段的文件。
if __name__ == "__main__":
    # 调用主函数完成整个准备流程。
    main()

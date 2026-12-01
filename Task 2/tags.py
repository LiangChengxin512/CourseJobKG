import re
from common import CLEAN, DATA, RAW, csv_rows, read_lines, write_lines
from extract import ambiguous, patterns
from prepare import slug


# 从课程自带的技能标签里找课程教授技能的候选关系。
def rows():
    # 把清洗后的课程 ID 对应到原链接，用来核对原始数据属于哪门课。
    courses = {r["course_id"]: r["source_url"] for r in csv_rows(CLEAN / "clean_courses.csv")}
    # 用技能目录建名称到技能 ID 的查找表，这里只取查找表。
    _, names = patterns(read_lines(DATA / "catalog.jsonl"))
    # 用集合记下已经处理的课程 ID。
    seen = set()
    # 找到原始 Coursera 表格，逐条读取课程。
    for course in csv_rows(next(RAW.rglob("Coursera.csv"))):
        # 取出课程的原始链接。
        url = course["Course URL"]
        # 把链接最后一段整理成和清洗数据一致的课程 ID。
        doc = "c_" + slug(url.split("/")[-1])
        # 遇到重复课程，或者 ID 对应的链接与原链接对不上，就跳过。
        if doc in seen or courses.get(doc) != url:
            # 继续处理下一条课程记录。
            continue
        # 把通过核对的课程记为已处理。
        seen.add(doc)
        # 取出原表里整段技能标签文本。
        text = course["Skills"]
        # 兩個以上空白才切欄；尾端分類字串若黏在標籤上便跳過。
        # 只在两个或更多连续空白处拆分，像 Data Science 这样的带空格技能名还能保留。
        for token in re.split(r"\s{2,}", text):
            # 去掉单个标签两端的空白。
            mention = token.strip()
            # 忽略大小写，用整个标签查技能 ID。
            skill_id = names.get(mention.casefold())
            # 标签能在字典里找到，而且结合原文看没有歧义，才生成关系。
            if skill_id and not ambiguous(mention, text):
                # 用 Skills 字段和起始位置 0 定位证据，因为这里用的是整个字段。
                yield dict(pid=doc + "/Skills/0", label="Course", doc=doc, field="Skills",
                           # 随记录保留标签原文、课程链接和匹配到的标签。
                           start=0, evidence_quote=text, source_url=url, mention=mention,
                           # 标成课程教授这项技能，来源记为标签字典。
                           skill_id=skill_id, relation="TEACHES_SKILL", method="tag_dictionary",
                           # 把这条候选记录的状态设为已接受，再交给调用方。
                           status="accepted")


# 直接运行这个文件时才生成候选结果。
if __name__ == "__main__":
    # 逐条取出候选关系，写入压缩的 JSONL 文件。
    write_lines(DATA / "tag_candidates.jsonl.gz", rows())

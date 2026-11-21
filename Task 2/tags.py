import re
from common import CLEAN, DATA, RAW, csv_rows, read_lines, write_lines
from extract import ambiguous, patterns
from prepare import slug


def rows():
    courses = {r["course_id"]: r["source_url"] for r in csv_rows(CLEAN / "clean_courses.csv")}
    _, names = patterns(read_lines(DATA / "catalog.jsonl"))
    seen = set()
    for course in csv_rows(next(RAW.rglob("Coursera.csv"))):
        url = course["Course URL"]
        doc = "c_" + slug(url.split("/")[-1])
        if doc in seen or courses.get(doc) != url:
            continue
        seen.add(doc)
        text = course["Skills"]
        # 兩個以上空白才切欄；尾端分類字串若黏在標籤上便跳過。
        for token in re.split(r"\s{2,}", text):
            mention = token.strip()
            skill_id = names.get(mention.casefold())
            if skill_id and not ambiguous(mention, text):
                yield dict(pid=doc + "/Skills/0", label="Course", doc=doc, field="Skills",
                           start=0, evidence_quote=text, source_url=url, mention=mention,
                           skill_id=skill_id, relation="TEACHES_SKILL", method="tag_dictionary",
                           status="accepted")


if __name__ == "__main__":
    write_lines(DATA / "tag_candidates.jsonl.gz", rows())

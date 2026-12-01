import csv
import hashlib
from collections import defaultdict
from common import DATA, RAW, RESULTS, csv_rows, read_lines, write_json
from prepare import slug


# 检查导出的每条证据能不能在最初的表格里按位置找回来，并准备人工抽查表。
def main():
    # 读取已经导出的全部关系。
    facts = read_lines(DATA / "facts.jsonl.gz")
    # 准备一个字典，每份原文对应一组需要核对的记录。
    by_doc = defaultdict(list)
    # 逐条查看关系记录。
    for f in facts:
        # 按课程或岗位类型加文档 ID 分组，避免不同来源的 ID 混在一起。
        by_doc[f["label"], f["doc"]].append(f)
    # 从零开始统计核对成功的记录数。
    verified = 0
    # 分别处理课程原表和岗位原表。
    for label, name in [("Course", "Coursera.csv"), ("JobPosting", "postings.csv")]:
        # 找到对应的原始文件，从里面逐行读数据。
        for r in csv_rows(next(RAW.rglob(name))):
            # 对课程用链接来确认原文是哪一条。
            if label == "Course":
                # 取出这门课程的原始链接。
                url = r["Course URL"]
                # 从链接最后一段算出清洗后的课程 ID。
                doc = "c_" + slug(url.split("/")[-1])
            # 岗位直接使用原表里的 ID 和链接。
            else:
                # 取出当前岗位的两项定位信息。
                doc, url = r["job_id"], r["job_posting_url"]
            # 找出这份文档需要核对的关系，没有就给空列表。
            items = by_doc.get((label, doc), [])
            # 没有待核对的记录，或者链接对不上，就跳过当前原始行。
            if not items or items[0]["source_url"] != url:
                # 继续找下一条原始记录。
                continue
            # 检查当前文档下的每一条关系。
            for f in items:
                # 取出保存的证据起点和引用原文。
                start, quote = f["start"], f["evidence_quote"]
                # 按起点和引用长度从原字段切一段，核对它与引用完全一样，并确认技能原词在里面。
                if not quote or r[f["field"]][start:start+len(quote)] != quote or f["mention"] not in quote:
                    # 任一项对不上就报错，并给出片段 ID 方便查找。
                    raise ValueError("Source span mismatch: " + f["pid"])
                # 每通过一条就把计数加一。
                verified += 1
            # 这份文档已检查完，从待核对的字典中移除。
            del by_doc[label, doc]
    # 两份原表读完后，看看还有没有找不到出处的文档。
    if by_doc:
        # 如果仍有剩余，报错提醒原始来源没匹配上。
        raise ValueError("Missing raw source documents")
    # 用片段、技能和关系算固定哈希，再按哈希排序取前 60 条供人工抽查。
    sample = sorted(facts, key=lambda f: hashlib.sha256(
        ("audit/" + f["pid"] + f["skill_id"] + f["relation"]).encode()).digest())[:60]
    # 指定抽查表需要展示的出处、技能、关系和证据等列。
    columns = ["pid","source_url","mention","skill_id","relation","method","evidence_quote"]
    # 以 UTF-8 打开人工抽查表的输出文件。
    with (RESULTS / "fact_audit_blank.csv").open("w", newline="", encoding="utf-8") as handle:
        # 在证据列后加上人工结论和备注两列。
        writer = csv.DictWriter(handle, fieldnames=columns + ["human_verdict","review_note"])
        # 先写 CSV 表头。
        writer.writeheader()
        # 把样本写进去，人工结论和备注先留空。
        writer.writerows({k:f[k] for k in columns} for f in sample)
    # 输出已经核实的关系数和证据数。
    write_json(RESULTS / "source_checks.json", dict(facts=verified, exact_raw_slices=verified,
               # 同时记下抽样行数，以及这份抽查还在等人工完成。
               sample_rows=len(sample), sample_status="Awaiting human review"))
    # 在终端打印成功与原始列对照的数量。
    print(verified, "exported quotes and mentions verified against raw columns")


# 直接运行这个文件时才开始核对。
if __name__ == "__main__":
    # 执行核对和抽样导出。
    main()

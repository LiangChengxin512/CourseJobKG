import re
from collections import Counter
from common import DATA, RESULTS, ROOT, read_lines, write_json, write_lines


# 合并规则、模型和课程标签的结果，挑出最后要写进图里的关系。
def main():
    # 按片段 ID 把原文存成字典，后面可以直接找到证据。
    passages = {p["pid"]: p for p in read_lines(ROOT / "work/passages.jsonl.gz")}
    # 读取规则抽取的结果，里面也有被规则拒绝的记录。
    rules = read_lines(DATA / "rules.jsonl.gz")
    # 读取模型输出经过检查后得到的判定记录。
    model = read_lines(DATA / "model_decisions.jsonl")
    # 读取从课程技能标签里找出的候选关系。
    tags = read_lines(DATA / "tag_candidates.jsonl.gz")
    # 把复查要求撤回的记录存成集合，每条用片段、技能和关系类型来定位。
    rejected = {(r["pid"], r["skill_id"], r["relation"])
                for r in read_lines(DATA / "review_decisions.jsonl")}
    # 拿一个集合记录本次确实执行了哪些撤回决定。
    applied = set()
    # 用字典存最终保留的关系，方便按键去重。
    facts = {}
    # 先看规则结果，再看模型结果，所以两边重复时规则先占位置。
    for r in rules + model:
        # 只有状态是 accepted 的记录才有资格进入图里。
        if r["status"] != "accepted":
            # 没通过的直接跳到下一条。
            continue
        # 拼出这条记录对应的复查键。
        decision = r["pid"], r["skill_id"], r["relation"]
        # 查查人工复查有没有要求撤回这条关系。
        if decision in rejected:
            # 记下这次确实命中了这条撤回决定。
            applied.add(decision)
            # 跳过这条记录，不把它加入最终结果。
            continue
        # 用片段 ID 找回它的原始出处和正文。
        p = passages[r["pid"]]
        # 按来源类型、文档 ID、关系类型和技能 ID 区分图里的边。
        key = p["label"], p["doc"], r["relation"], r["skill_id"]
        # 每個三元組只留一條邊。先採規則；同方法取來源順序的第一份證據。
        # 如果这条边还没有证据，就用当前记录。
        if key not in facts:
            # 把原文字段、起始位置、原文和链接补到抽取记录里。
            facts[key] = dict(label=p["label"], doc=p["doc"], field=p["field"], start=p["start"],
                              evidence_quote=p["text"], source_url=p["url"], **r)
    # 对比应撤回的记录和实际撤回的记录，看看有没有漏匹配的决定。
    if applied != rejected:
        # 发现复查决定找不到对应的原始关系，就报错停下来。
        raise ValueError("Review decision does not identify a raw assertion")
    # 接着逐条处理课程技能标签提供的候选关系。
    for r in tags:
        # 用同样的四部分拼出关系键。
        key = r["label"], r["doc"], r["relation"], r["skill_id"]
        # 只用标签补上还没有的边，已有的证据保留。
        facts.setdefault(key, r)
    # 按键排序后取出记录，让输出顺序固定。
    rows = [facts[k] for k in sorted(facts)]
    # 给每一条最终关系补充证据分数和技能等级。
    for r in rows:
        # 信心值代表證據方法的固定等級；沒有明示程度時留空。
        # 根据证据来源给固定分数，数值不是模型算出的概率。
        r["confidence"] = {"rule": 0.8, "llm": 0.6, "tag_dictionary": 0.9}[r["method"]]
        # 在证据里找紧挨技能名称前面的等级词，匹配时忽略大小写。
        level = re.search(r"\b(basic|intermediate|advanced|expert)\s+" + re.escape(r["mention"])
                          + r"(?![\w+#])", r["evidence_quote"], re.I)
        # 只有岗位证据里找到了等级词才填等级，其他情况留空。
        r["proficiency"] = level[1].lower() if level and r["label"] == "JobPosting" else None
    # 把最终关系写成压缩的 JSONL，每行一条。
    write_lines(DATA / "facts.jsonl.gz", rows)
    # 另外输出抽取过程的汇总统计。
    write_json(RESULTS / "extraction.json", dict(
        # 数一数规则的各类判定分别有多少条。
        rule_decisions=Counter(r["status"] for r in rules),
        # 数一数模型的各类判定分别有多少条。
        model_decisions=Counter(r["status"] for r in model),
        # 记录实际撤回了多少条关系、标签提供了多少条候选。
        reviewed_rejections=len(applied), tag_candidates=len(tags),
        # 记录去重后的边数，以及各类证据最终用了多少条。
        unique_edges=len(rows), selected_evidence=Counter(r["method"] for r in rows),
        # 按来源类型加关系类型统计边数。
        edges_by_type=Counter(r["label"] + "." + r["relation"] for r in rows),
        # 用集合去重，算共有多少种技能连到了边上。
        connected_skills=len({r["skill_id"] for r in rows})))
    # 在终端显示最终导出的关系数量。
    print("Exported", len(rows), "unique facts")


# 直接运行这个文件时才进入下面的入口。
if __name__ == "__main__":
    # 调用主函数生成关系文件和统计结果。
    main()

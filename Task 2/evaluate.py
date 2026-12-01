import argparse
from datetime import date
from pathlib import Path
from common import DATA, EVAL, RESULTS, read_lines, write_json, write_lines
from model import ALLOWED


# 把标准答案和预测当成两个集合，计算命中、误报、漏报和评分。
def score_set(gold, predicted):
    # 两个集合都有的条目算命中。
    tp = len(gold & predicted)
    # 只有预测有的是误报，只有标准答案有的是漏报。
    fp, fn = len(predicted - gold), len(gold - predicted)
    # 准备一个小函数统一处理除法和四舍五入。
    def ratio(a, b):
        # 分母不为零时保留四位小数，分母为零就把指标记为空。
        return round(a / b, 4) if b else None
    # 精确率看预测命中了多少，分母是所有预测条目数。
    return dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp+fp),
                # 召回率看标准答案找回了多少，F1 综合命中、误报和漏报。
                recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn))


# 把记录整理成三种能比较的数据，分别对应技能提及、关系和链接到的技能 ID。
def units(rows, passages):
    # 一個提及可以有多種關係；實體提及與圖上的三元組分開計分。
    # 用两个集合去掉重复提及和关系，用一个字典保存每个提及对应的 ID 集合。
    mentions, relations, identities = set(), set(), {}
    # 逐条整理输入记录。
    for row in rows:
        # 取出这条记录来自哪个片段。
        pid = row["pid"]
        # 同一片段里，用忽略大小写的原词来认定是不是同一个提及。
        key = (pid, row["mention"].casefold())
        # 把这个提及记入集合。
        mentions.add(key)
        # 取出这个提及的技能 ID 集合，没有就先建一个空集合。
        ids = identities.setdefault(key, set())
        # 这条记录有技能 ID 才能加入链接结果。
        if row["skill_id"]:
            # 把识别出的技能 ID 加进去。
            ids.add(row["skill_id"])
        # 同时有关系类型和技能 ID 才能算一条关系。
        if row["relation"] and row["skill_id"]:
            # 从片段记录里取回课程或岗位的来源信息。
            p = passages[pid]
            # 因为这里按片段评估，关系里连片段 ID 和来源文档一起记。
            relations.add((pid, p["label"], p["doc"], row["relation"], row["skill_id"]))
    # 把提及、关系和技能 ID 的对应表一起交回去。
    return mentions, relations, identities


# 比较参考答案和预测结果，同时列出错在哪里。
def compare(reference, predicted, passages):
    # 先整理参考答案的提及、关系和链接。
    gm, gr, gi = units(reference, passages)
    # 用同样的方式整理预测结果。
    pm, pr, pi = units(predicted, passages)
    # 只对两边都提到、而且参考答案已给出技能 ID 的词评估链接。
    checked = [k for k in gm & pm if gi[k]]
    # 数一数对齐的词里有多少个在预测中没给 ID。
    unresolved = sum(not pi[k] for k in checked)
    # 两边的技能 ID 集合完全一样才算链接正确。
    correct = sum(gi[k] == pi[k] for k in checked)
    # 分别计算提及和关系的评分，再把链接统计合并到结果里。
    metrics = dict(entities=score_set(gm, pm), relations=score_set(gr, pr),
                   # 记录正确数、参加链接对比的总数和预测未链接的数量。
                   linking=dict(correct=correct, checked=len(checked), unresolved=unresolved,
                                # 用总数减去未链接数和正确数，得到链接错误数。
                                wrong=len(checked)-unresolved-correct,
                                # 另外统计参考答案里有多少提及没给技能 ID。
                                reference_unresolved=sum(not ids for ids in gi.values()),
                                # 再统计预测中所有没给技能 ID 的提及，包括没能对齐的。
                                all_unresolved_proposals=sum(not ids for ids in pi.values())))
    # 用集合差找出多报和漏掉的提及，排序后便于查看。
    errors = dict(extra_mentions=sorted(pm-gm), missed_mentions=sorted(gm-pm),
                  # 对技能关系也分别列出多报和漏掉的条目。
                  extra_relations=sorted(pr-gr), missed_relations=sorted(gr-pr))
    # 返回汇总指标和具体错误。
    return metrics, errors


# 把人工审核版评估结果整理成一份 Markdown 报告。
def reviewed_summary(result):
    # 先放入标题和表格的预设内容。
    lines = ["# Evaluation against the human-checked reference", "",
             "All 24 passages were marked as checked in the supplied reference.", "",
             "| Method | Unit | TP | FP | FN | Precision | Recall | F1 |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    # 遍历各个评估版本及对应的分数。
    for method, scores in result.items():
        # 每个版本分别写提及和关系两行。
        for unit in ("entities", "relations"):
            # 按表头顺序取出命中、误报、漏报和三项分数。
            values = [scores[unit][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1")]
            # 将方法名、评估对象和数值拼成一行 Markdown 表格。
            lines.append("| " + " | ".join(map(str, [method, unit, *values])) + " |")
    # 再按版本逐个写出技能链接的情况。
    for method, scores in result.items():
        # 取出当前版本的链接指标。
        link = scores["linking"]
        # 加一段文字说明链接正确、未链接和链接错误的数量。
        lines.extend(["", f"{method} linked {link['correct']} of {link['checked']} aligned mentions "
                      f"correctly, with {link['unresolved']} unresolved and {link['wrong']} wrong."])
    # 在表格下说明基线、改进版和原文复查版各自对应的实验结果。
    lines.extend(["", "The experimental comparison is baseline versus changed. "
                  "The third view removes the documented source-specific relation errors "
                  "after prediction. Mention proposals are preserved."])
    # 把所有行拼起来，存进人工审核版报告。
    (RESULTS / "reviewed_evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# 读取评估参数，用参考答案给几套抽取结果打分。
def main():
    # 创建命令行参数解析器。
    parser = argparse.ArgumentParser()
    # 允许用户传入已经人工审核的参考答案文件。
    parser.add_argument("--reviewed", help="Path to a completed human review JSONL")
    # 读取终端参数。
    args = parser.parse_args()
    # 把用于评估的原文片段按 ID 存起来。
    passages = {p["pid"]:p for p in read_lines(EVAL / "passages.jsonl")}
    # 有人工审核文件就用指定路径，没指定就用自带的草稿。
    path = Path(args.reviewed) if args.reviewed else EVAL / "reference_draft.jsonl"
    # 读取参考文件里的记录。
    records = read_lines(path)
    # 数量和 ID 集合都要对上，确保每个片段恰好出现一次。
    if len(records) != len(passages) or {a["pid"] for a in records} != set(passages):
        # 有遗漏、重复或多出来的片段就报错。
        raise ValueError("Review every passage exactly once.")
    # 取出技能目录中所有有效技能 ID，后面用来检查答案。
    skills = {s["skill_id"] for s in read_lines(DATA / "catalog.jsonl")}
    # 准备一个列表，收集通过检查的参考条目。
    reference = []
    # 逐个检查参考答案中的片段记录。
    for a in records:
        # 用参考答案里的 ID 找到原始评估片段。
        p = passages[a["pid"]]
        # 对照参考文件中的正文和原片段正文。
        if a["text"] != p["text"]:
            # 两者不一致就报错，指出是哪条原文被改了。
            raise ValueError("The source text was changed: " + a["pid"])
        # 如果用的是人工审核版，就加验审核信息。
        if args.reviewed:
            # 要求明确标成已检查，并且填写了非空的审核人。
            if a.get("checked") is not True or not a.get("reviewer", "").strip():
                # 审核信息没填好就报错，并带上片段 ID。
                raise ValueError("Reviewer and checked=true required for " + a["pid"])
            # 尝试按 ISO 格式解析审核日期，日期不合规则会报错。
            date.fromisoformat(a["review_date"])
        # 处理这个片段下面的每条技能标注。
        for item in a["items"]:
            # 取出原文用词、对应技能 ID 和关系类型。
            mention, skill, rel = item["mention"], item["skill_id"], item["relation"]
            # 原文用词要非空且能在原片段找到，填了 ID 就必须在技能目录里。
            if not mention or mention not in p["text"] or (skill and skill not in skills):
                # 条件不满足时提示这段参考标注无效。
                raise ValueError("Invalid reference span or skill: " + a["pid"])
            # 如果填了关系，就检查有没有技能 ID，以及这种来源能否使用该关系。
            if rel and (not skill or rel not in ALLOWED[p["label"]]):
                # 关系不合法就报错，并给出片段 ID。
                raise ValueError("Invalid reference relation: " + a["pid"])
            # 把片段 ID 和当前标注合成一条参考记录。
            reference.append(dict(pid=a["pid"], **item))
    # 读取规则抽取结果，用于基线对比。
    rules = read_lines(DATA / "rules.jsonl.gz")
    # 读取模型判定结果，用于和规则结果合在一起对比。
    model = read_lines(DATA / "model_decisions.jsonl")
    # 分别准备存每个版本的指标和错误清单的字典。
    result, mistakes = {}, {}
    # 基线只用规则，改进版用规则加模型，分别计算。
    for name, rows in [("baseline", rules), ("changed", rules + model)]:
        # 只选评估片段里的记录，同时保留列出的几种判定状态，方便计算没能判定关系的提及。
        predicted = [r for r in rows if r["pid"] in passages and r["status"] in
                     {"accepted","no supported relation","unresolved identity","ambiguous context"}]
        # 拿筛选后的预测和参考答案比较，保存分数和错误。
        result[name], mistakes[name] = compare(reference, predicted, passages)
        # 将这个版本实际参与计算的预测单独写出来。
        write_lines(EVAL / (name + "_predictions.jsonl"), predicted)
    # 另算複查後的版本；本次只有特定關係被撤回，原本提出的提及仍可供計分。
    # 把人工确定要移除的关系整理成集合，用片段、关系类型和技能 ID 来查。
    excluded = {(r["pid"], r["relation"], r["skill_id"])
                for r in read_lines(DATA / "review_decisions.jsonl")}
    # 准备一个列表收集原文复查后的预测。
    corrected = []
    # 读取上面刚写出的改进版预测，逐条应用撤回决定。
    for r in read_lines(EVAL / "changed_predictions.jsonl"):
        # 看当前预测的关系有没有被人工标记为撤回。
        if (r["pid"], r["relation"], r["skill_id"]) in excluded:
            # 如果被撤回，就清空关系并记录原因，原文词和技能 ID 仍用于评估。
            r = dict(r, relation="", status="relation removed in source review")
        # 把当前记录加入复查后的预测列表。
        corrected.append(r)
    # 用同一套评分方式给复查版算指标和错误。
    result["after_source_review"], mistakes["after_source_review"] = compare(reference, corrected, passages)
    # 依据有没有传入人工审核文件，选择正式或初步结果的文件名前缀。
    stage = "reviewed" if args.reviewed else "preliminary"
    # 把参考文件名、评估状态和各版本分数写入 JSON。
    write_json(RESULTS / (stage + "_metrics.json"), dict(reference=path.name, status=stage, methods=result))
    # 另外写一份 JSON 保存各版本的错误明细。
    write_json(RESULTS / (stage + "_errors.json"), mistakes)
    # 只有使用人工审核文件时才生成正式 Markdown 报告。
    if args.reviewed:
        # 把评估结果交给报告函数。
        reviewed_summary(result)
    # 在终端打印本次评估的状态和分数。
    print(stage, result)


# 直接运行文件时才启动评估。
if __name__ == "__main__":
    # 调用主函数执行读取、校验和评分。
    main()

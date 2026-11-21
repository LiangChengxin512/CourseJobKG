import argparse
from datetime import date
from pathlib import Path
from common import DATA, EVAL, RESULTS, read_lines, write_json, write_lines
from model import ALLOWED


def score_set(gold, predicted):
    tp = len(gold & predicted)
    fp, fn = len(predicted - gold), len(gold - predicted)
    def ratio(a, b):
        return round(a / b, 4) if b else None
    return dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp+fp),
                recall=ratio(tp, tp+fn), f1=ratio(2*tp, 2*tp+fp+fn))


def units(rows, passages):
    # 一個提及可以有多種關係；實體提及與圖上的三元組分開計分。
    mentions, relations, identities = set(), set(), {}
    for row in rows:
        pid = row["pid"]
        key = (pid, row["mention"].casefold())
        mentions.add(key)
        ids = identities.setdefault(key, set())
        if row["skill_id"]:
            ids.add(row["skill_id"])
        if row["relation"] and row["skill_id"]:
            p = passages[pid]
            relations.add((pid, p["label"], p["doc"], row["relation"], row["skill_id"]))
    return mentions, relations, identities


def compare(reference, predicted, passages):
    gm, gr, gi = units(reference, passages)
    pm, pr, pi = units(predicted, passages)
    checked = [k for k in gm & pm if gi[k]]
    unresolved = sum(not pi[k] for k in checked)
    correct = sum(gi[k] == pi[k] for k in checked)
    metrics = dict(entities=score_set(gm, pm), relations=score_set(gr, pr),
                   linking=dict(correct=correct, checked=len(checked), unresolved=unresolved,
                                wrong=len(checked)-unresolved-correct,
                                reference_unresolved=sum(not ids for ids in gi.values()),
                                all_unresolved_proposals=sum(not ids for ids in pi.values())))
    errors = dict(extra_mentions=sorted(pm-gm), missed_mentions=sorted(gm-pm),
                  extra_relations=sorted(pr-gr), missed_relations=sorted(gr-pr))
    return metrics, errors


def reviewed_summary(result):
    lines = ["# Evaluation against the human-checked reference", "",
             "All 24 passages were marked as checked in the supplied reference.", "",
             "| Method | Unit | TP | FP | FN | Precision | Recall | F1 |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for method, scores in result.items():
        for unit in ("entities", "relations"):
            values = [scores[unit][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1")]
            lines.append("| " + " | ".join(map(str, [method, unit, *values])) + " |")
    for method, scores in result.items():
        link = scores["linking"]
        lines.extend(["", f"{method} linked {link['correct']} of {link['checked']} aligned mentions "
                      f"correctly, with {link['unresolved']} unresolved and {link['wrong']} wrong."])
    lines.extend(["", "The experimental comparison is baseline versus changed. "
                  "The third view removes the documented source-specific relation errors "
                  "after prediction. Mention proposals are preserved."])
    (RESULTS / "reviewed_evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewed", help="Path to a completed human review JSONL")
    args = parser.parse_args()
    passages = {p["pid"]:p for p in read_lines(EVAL / "passages.jsonl")}
    path = Path(args.reviewed) if args.reviewed else EVAL / "reference_draft.jsonl"
    records = read_lines(path)
    if len(records) != len(passages) or {a["pid"] for a in records} != set(passages):
        raise ValueError("Review every passage exactly once.")
    skills = {s["skill_id"] for s in read_lines(DATA / "catalog.jsonl")}
    reference = []
    for a in records:
        p = passages[a["pid"]]
        if a["text"] != p["text"]:
            raise ValueError("The source text was changed: " + a["pid"])
        if args.reviewed:
            if a.get("checked") is not True or not a.get("reviewer", "").strip():
                raise ValueError("Reviewer and checked=true required for " + a["pid"])
            date.fromisoformat(a["review_date"])
        for item in a["items"]:
            mention, skill, rel = item["mention"], item["skill_id"], item["relation"]
            if not mention or mention not in p["text"] or (skill and skill not in skills):
                raise ValueError("Invalid reference span or skill: " + a["pid"])
            if rel and (not skill or rel not in ALLOWED[p["label"]]):
                raise ValueError("Invalid reference relation: " + a["pid"])
            reference.append(dict(pid=a["pid"], **item))
    rules = read_lines(DATA / "rules.jsonl.gz")
    model = read_lines(DATA / "model_decisions.jsonl")
    result, mistakes = {}, {}
    for name, rows in [("baseline", rules), ("changed", rules + model)]:
        predicted = [r for r in rows if r["pid"] in passages and r["status"] in
                     {"accepted","no supported relation","unresolved identity","ambiguous context"}]
        result[name], mistakes[name] = compare(reference, predicted, passages)
        write_lines(EVAL / (name + "_predictions.jsonl"), predicted)
    # 另算複查後的版本；本次只有特定關係被撤回，原本提出的提及仍可供計分。
    excluded = {(r["pid"], r["relation"], r["skill_id"])
                for r in read_lines(DATA / "review_decisions.jsonl")}
    corrected = []
    for r in read_lines(EVAL / "changed_predictions.jsonl"):
        if (r["pid"], r["relation"], r["skill_id"]) in excluded:
            r = dict(r, relation="", status="relation removed in source review")
        corrected.append(r)
    result["after_source_review"], mistakes["after_source_review"] = compare(reference, corrected, passages)
    stage = "reviewed" if args.reviewed else "preliminary"
    write_json(RESULTS / (stage + "_metrics.json"), dict(reference=path.name, status=stage, methods=result))
    write_json(RESULTS / (stage + "_errors.json"), mistakes)
    if args.reviewed:
        reviewed_summary(result)
    print(stage, result)


if __name__ == "__main__":
    main()

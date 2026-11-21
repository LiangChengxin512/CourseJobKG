import re
from collections import Counter
from common import DATA, RESULTS, ROOT, read_lines, write_json, write_lines


def main():
    passages = {p["pid"]: p for p in read_lines(ROOT / "work/passages.jsonl.gz")}
    rules = read_lines(DATA / "rules.jsonl.gz")
    model = read_lines(DATA / "model_decisions.jsonl")
    tags = read_lines(DATA / "tag_candidates.jsonl.gz")
    rejected = {(r["pid"], r["skill_id"], r["relation"])
                for r in read_lines(DATA / "review_decisions.jsonl")}
    applied = set()
    facts = {}
    for r in rules + model:
        if r["status"] != "accepted":
            continue
        decision = r["pid"], r["skill_id"], r["relation"]
        if decision in rejected:
            applied.add(decision)
            continue
        p = passages[r["pid"]]
        key = p["label"], p["doc"], r["relation"], r["skill_id"]
        # 每個三元組只留一條邊。先採規則；同方法取來源順序的第一份證據。
        if key not in facts:
            facts[key] = dict(label=p["label"], doc=p["doc"], field=p["field"], start=p["start"],
                              evidence_quote=p["text"], source_url=p["url"], **r)
    if applied != rejected:
        raise ValueError("Review decision does not identify a raw assertion")
    for r in tags:
        key = r["label"], r["doc"], r["relation"], r["skill_id"]
        facts.setdefault(key, r)
    rows = [facts[k] for k in sorted(facts)]
    for r in rows:
        # 信心值代表證據方法的固定等級；沒有明示程度時留空。
        r["confidence"] = {"rule": 0.8, "llm": 0.6, "tag_dictionary": 0.9}[r["method"]]
        level = re.search(r"\b(basic|intermediate|advanced|expert)\s+" + re.escape(r["mention"])
                          + r"(?![\w+#])", r["evidence_quote"], re.I)
        r["proficiency"] = level[1].lower() if level and r["label"] == "JobPosting" else None
    write_lines(DATA / "facts.jsonl.gz", rows)
    write_json(RESULTS / "extraction.json", dict(
        rule_decisions=Counter(r["status"] for r in rules),
        model_decisions=Counter(r["status"] for r in model),
        reviewed_rejections=len(applied), tag_candidates=len(tags),
        unique_edges=len(rows), selected_evidence=Counter(r["method"] for r in rows),
        edges_by_type=Counter(r["label"] + "." + r["relation"] for r in rows),
        connected_skills=len({r["skill_id"] for r in rows})))
    print("Exported", len(rows), "unique facts")


if __name__ == "__main__":
    main()

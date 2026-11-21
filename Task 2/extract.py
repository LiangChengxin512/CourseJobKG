import re
from common import DATA, ROOT, read_lines, write_lines

TEACH = r"\b(?:learn(?:ing)? (?:how|to|about|the)|you(?: will|'ll) (?:learn|build|use|create)|teaches?|covers?|introduction to|introduc(?:e[sd]?|tion)|practice|hands.on|gain experience|we will|by the end|master(?:ing)?|course (?:on|in))\b"
PREREQ = r"\b(?:prerequisites?|prior (?:knowledge|experience|understanding)|background in|should (?:know|have|be familiar)|assume[sd]?|already (?:know|familiar)|expected to (?:know|have)|familiarity with|working knowledge of|experience (?:with|in)|knowledge of .{0,45}required)\b"
REQUIRED = r"\b(?:required?|requires|requirements?|must|proficien(?:cy|t)|experience (?:with|in|using)|knowledge of|familiarity with|strong (?:skills|understanding|background)|expertise in|qualifications?|hands.on experience|skilled in|ability to)\b"
PREFERRED = r"\b(?:prefer(?:red|ably)?|nice.to.have|desired|desirable|a plus|bonus|ideally)\b"
CUES = {
    "Course": [("REQUIRES_SKILL", re.compile(PREREQ, re.I)), ("TEACHES_SKILL", re.compile(TEACH, re.I))],
    "JobPosting": [("PREFERS_SKILL", re.compile(PREFERRED, re.I)), ("REQUIRES_SKILL", re.compile(REQUIRED, re.I))],
}
NEGATIVE = re.compile(r"\b(?:no (?:prior|previous|experience|knowledge|prerequisites?|programming)|not (?:required|necessary)|without (?:prior|previous)|do not need|don't need)\b", re.I)
RISK = {"go", "c", "r", "spark", "rest", "excel", "ai", "ml"}
TECH = re.compile(r"\b(?:programming|language|software|coding|API|HTTP|statistical|spreadsheet|Microsoft|Hadoop|Python|SQL|Java|Docker|Scala|C\+\+|analytics|machine learning|model[s]?|artificial intelligence)\b", re.I)


def patterns(catalog):
    names = {}
    for s in catalog:
        for form in [s["name"], *s["aliases"]]:
            key = form.casefold()
            if key in names and names[key] != s["skill_id"]:
                raise ValueError("Ambiguous catalog form: " + form)
            names[key] = s["skill_id"]
    words = "|".join(re.escape(w) for w in sorted(names, key=lambda w: (-len(w), w)))
    return re.compile(r"(?<![\w+#])(?:" + words + r")(?![\w+#])", re.I), names


def ambiguous(surface, text):
    word = surface.casefold()
    if word not in RISK:
        return False
    # 用表面語法辨認常見動詞及普通名詞，再檢查技術語境。
    if re.search(r"\b(?:to|will|can|we|you|they)\s+" + re.escape(word) + r"\b", text, re.I):
        return True
    if re.search(r"\b(?:rest of|go to|go beyond|spark interest|excel in|excel at|vitamin [cr])\b", text, re.I):
        return True
    if word in {"c", "r", "ml", "ai"} and surface != surface.upper():
        return True
    return not TECH.search(text)


def relation(label, text, start, end):
    if NEGATIVE.search(text):
        return ""
    # 先找提及之前最近的提示詞；句尾的「is preferred」作用於其前的技能。
    suffix = re.match(r"\s+(?:is|are|would be)\s+(?:a\s+)?(preferred|plus|required|necessary)\b", text[end:], re.I)
    if suffix:
        if suffix[1].lower() in {"preferred", "plus"}:
            return "PREFERS_SKILL" if label == "JobPosting" else ""
        return "REQUIRES_SKILL"
    cues = [(m.start(), kind) for kind, regex in CUES[label] for m in regex.finditer(text)]
    previous = [c for c in cues if c[0] <= start]
    return max(previous)[1] if previous else ""


def rule_rows(p, pattern, names):
    seen = set()
    for m in pattern.finditer(p["text"]):
        mention = m.group()
        if ambiguous(mention, p["text"]):
            skill, rel, status = "", "", "ambiguous context"
        else:
            skill = names[mention.casefold()]
            rel = relation(p["label"], p["text"], m.start(), m.end())
            status = "accepted" if rel else "no supported relation"
        key = mention.casefold(), skill, rel
        if key in seen:
            continue
        seen.add(key)
        yield dict(pid=p["pid"], mention=mention, skill_id=skill, relation=rel,
                   method="rule", status=status)


def main():
    catalog = read_lines(DATA / "catalog.jsonl")
    pattern, names = patterns(catalog)
    passages = read_lines(ROOT / "work/passages.jsonl.gz")
    write_lines(DATA / "rules.jsonl.gz",
                (r for p in passages for r in rule_rows(p, pattern, names)))


if __name__ == "__main__":
    main()

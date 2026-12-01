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


# 把标准名称和别名做成可搜索的正则和名称查找表。
def patterns(catalog):
    # 准备字典，保存每种名称写法对应的技能 ID。
    names = {}
    # 遍历技能目录里的每一项。
    for s in catalog:
        # 同时检查这项技能的标准名称和全部别名。
        for form in [s["name"], *s["aliases"]]:
            # 把写法统一到忽略大小写的形式。
            key = form.casefold()
            # 如果同一写法已经指向另一项技能，就无法按名称唯一确定技能。
            if key in names and names[key] != s["skill_id"]:
                # 报错并给出那种冲突的写法。
                raise ValueError("Ambiguous catalog form: " + form)
            # 把确认好的名称和技能 ID 存到字典里。
            names[key] = s["skill_id"]
    # 长名称排在短名称前，同长度按字母排，并转义名称里的正则特殊字符。
    words = "|".join(re.escape(w) for w in sorted(names, key=lambda w: (-len(w), w)))
    # 返回忽略大小写的匹配规则和查找表，边界检查防止把 C 从 C++ 里单独切出来。
    return re.compile(r"(?<![\w+#])(?:" + words + r")(?![\w+#])", re.I), names


# 判断原文里这个词是不是容易被误当作技能名。
def ambiguous(surface, text):
    # 统一大小写，方便和容易混淆的词表对照。
    word = surface.casefold()
    # 如果它不在那份容易误判的词表里。
    if word not in RISK:
        # 这一步直接判定没有歧义。
        return False
    # 用表面語法辨認常見動詞及普通名詞，再檢查技術語境。
    # 查这个词前面有没有 to、will、can 之类的词，帮助发现普通用法。
    if re.search(r"\b(?:to|will|can|we|you|they)\s+" + re.escape(word) + r"\b", text, re.I):
        # 碰到这种写法就先标成有歧义。
        return True
    # 再查整段有没有 rest of、go to 等容易误判的固定搭配。
    if re.search(r"\b(?:rest of|go to|go beyond|spark interest|excel in|excel at|vitamin [cr])\b", text, re.I):
        # 命中这些搭配也按有歧义处理。
        return True
    # 对 C、R、ML、AI 再额外检查原文写法是不是全大写。
    if word in {"c", "r", "ml", "ai"} and surface != surface.upper():
        # 写法不是全大写就按有歧义处理。
        return True
    # 如果整段也找不到技术相关词，就标成有歧义。
    return not TECH.search(text)


# 根据这次技能出现的位置和上下文，判断它属于哪一种关系。
def relation(label, text, start, end):
    # 先查整段有没有“不要求”“不需要”之类的否定提示。
    if NEGATIVE.search(text):
        # 有否定提示就返回空关系。
        return ""
    # 先找提及之前最近的提示詞；句尾的「is preferred」作用於其前的技能。
    # 从技能后面开始找 is preferred、is required 等紧跟的提示。
    suffix = re.match(r"\s+(?:is|are|would be)\s+(?:a\s+)?(preferred|plus|required|necessary)\b", text[end:], re.I)
    # 如果找到了后置提示，优先按它判断。
    if suffix:
        # 如果后置提示说的是优先考虑或加分。
        if suffix[1].lower() in {"preferred", "plus"}:
            # 岗位返回优先技能，课程遇到这种提示就留空。
            return "PREFERS_SKILL" if label == "JobPosting" else ""
        # 其他能匹配到的后置提示表示这项技能是必备的。
        return "REQUIRES_SKILL"
    # 按课程或岗位对应的规则找出所有提示词，把位置和关系类型一起记下。
    cues = [(m.start(), kind) for kind, regex in CUES[label] for m in regex.finditer(text)]
    # 只留下出现在技能起点或它之前的提示。
    previous = [c for c in cues if c[0] <= start]
    # 取位置最靠后的提示对应的关系，没有提示就留空。
    return max(previous)[1] if previous else ""


# 从一个原文片段里按规则找技能，并为每次判定产出一条记录。
def rule_rows(p, pattern, names):
    # 用集合记住本段已经输出过的判定。
    seen = set()
    # 遍历技能名称正则在原文里的每一次匹配。
    for m in pattern.finditer(p["text"]):
        # 取出原文里实际出现的写法。
        mention = m.group()
        # 判断这种写法在当前片段中是否有歧义。
        if ambiguous(mention, p["text"]):
            # 有歧义就记下原因，技能 ID 和关系都留空。
            skill, rel, status = "", "", "ambiguous context"
        # 能确认是在说技能时，继续判断具体技能和关系。
        else:
            # 按原文写法查到标准技能 ID。
            skill = names[mention.casefold()]
            # 用原文和命中词的起止位置判断关系。
            rel = relation(p["label"], p["text"], m.start(), m.end())
            # 有关系就标作接受，只有技能但没找到关系提示也单独记下来。
            status = "accepted" if rel else "no supported relation"
        # 用忽略大小写后的原词、技能 ID 和关系组成去重键。
        key = mention.casefold(), skill, rel
        # 检查本片段是否已经给出过同样的判定。
        if key in seen:
            # 如果重复，跳过这次匹配。
            continue
        # 把这组判定记下来，供后面的匹配去重。
        seen.add(key)
        # 交出一条带来源片段、原词、技能和关系的记录。
        yield dict(pid=p["pid"], mention=mention, skill_id=skill, relation=rel,
                   # 把方法记为规则，同时保留接受或没接受的具体状态。
                   method="rule", status=status)


# 批量对已经切好的原文片段运行规则抽取。
def main():
    # 读取现成的技能目录。
    catalog = read_lines(DATA / "catalog.jsonl")
    # 生成技能名称的匹配规则和对应关系表。
    pattern, names = patterns(catalog)
    # 读取准备阶段切出来的所有片段。
    passages = read_lines(ROOT / "work/passages.jsonl.gz")
    # 把每段的规则判定写到同一个压缩 JSONL 文件里。
    write_lines(DATA / "rules.jsonl.gz",
                # 先逐段遍历，再逐条取出这一段的抽取结果，边生成边写。
                (r for p in passages for r in rule_rows(p, pattern, names)))


# 直接运行这个脚本才开始抽取。
if __name__ == "__main__":
    # 调用主函数生成规则结果文件。
    main()

import hashlib
import re
from collections import Counter, defaultdict
from common import CLEAN, DATA, EVAL, RAW, ROOT, csv_rows, write_json, write_lines

WORK = ROOT / "work"
FIELDS = {"Course": ["Course Description"], "JobPosting": ["description", "skills_desc"]}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def build_catalog():
    esco = {r["preferredLabel"]: r for r in csv_rows(next(RAW.rglob("skills_en.csv")))}
    old = {r["skill_id"]: r["taxonomy_ref"] for r in csv_rows(CLEAN / "clean_skills.csv")}
    catalog = []
    for item in csv_rows(DATA / "vocabulary.csv"):
        name = item["name"]
        ref = esco.get(item["esco_label"])
        aliases = {a for a in item["aliases"].split("|") if a}
        if ref:
            uri = ref["conceptUri"]
            skill_id = "sk_" + slug(ref["preferredLabel"])
            if old.get(skill_id) != uri:
                skill_id = "esco_" + uri.split("/")[-1]
            aliases.add(ref["preferredLabel"])
            # 只採用事先核准的等義別名，避免把上位概念當作同義詞。
            esco_forms = set(ref["altLabels"].splitlines()) | {ref["preferredLabel"]}
        else:
            if item["esco_label"]:
                raise ValueError("Missing ESCO concept: " + item["esco_label"])
            uri = "coursejob:skill:" + slug(name)
            skill_id = "t2_" + slug(name)
            esco_forms = set()
        aliases.discard(name)
        catalog.append(dict(skill_id=skill_id, name=name, category=item["category"],
                            taxonomy_ref=uri, aliases=sorted(aliases),
                            esco_forms=sorted(esco_forms & (aliases | {name}))))
    if len({r["skill_id"] for r in catalog}) != len(catalog):
        raise ValueError("Duplicate catalog ID")
    return catalog


def source_passages():
    for label, filename, clean_file, key in [
        ("Course", "Coursera.csv", "clean_courses.csv", "course_id"),
        ("JobPosting", "postings.csv", "clean_jobs.csv", "job_id"),
    ]:
        parents = {r[key]: r for r in csv_rows(CLEAN / clean_file)}
        seen = set()
        for index, row in enumerate(csv_rows(next(RAW.rglob(filename)))):
            if label == "Course":
                doc = "c_" + slug(row["Course URL"].split("/")[-1])
                if doc not in parents or row["Course URL"] != parents[doc]["source_url"]:
                    continue
            else:
                doc = row["job_id"]
            if doc not in parents or doc in seen:
                continue
            seen.add(doc)
            for field in FIELDS[label]:
                value = row[field]
                # 用原始欄位的字元位置切片，保留破損字元與大小寫供逐字核對。
                cuts = [0]
                for match in re.finditer(r"[\r\n]+|(?<=[.!?;])\s+|(?<=[a-z]\.)(?=[A-Z][a-z])", value):
                    cuts.append(match.start())
                cuts.append(len(value))
                for start, end in zip(cuts, cuts[1:]):
                    chunk = value[start:end]
                    quote = chunk.strip()
                    if not quote:
                        continue
                    start += len(chunk) - len(chunk.lstrip())
                    yield dict(pid=f"{doc}/{field}/{start}", label=label, doc=doc, field=field,
                               start=start, text=quote, url=parents[doc]["source_url"], first=index < 4)
        if seen != set(parents):
            raise ValueError(f"Missing {label} source IDs: {len(set(parents) - seen)}")


def sample_passages(passages, catalog):
    from extract import CUES, patterns
    pattern, _ = patterns(catalog)
    groups = defaultdict(list)
    for p in passages:
        if p["first"] or not 25 <= len(p["text"]) <= 420:
            continue
        key = "course_other" if p["label"] == "Course" else "job_other"
        if pattern.search(p["text"]):
            for kind, cue in CUES[p["label"]]:
                if cue.search(p["text"]):
                    key = p["label"] + "_" + kind
                    break
            if p["field"] == "skills_desc":
                key = "skills_desc"
        score = hashlib.sha256(("20261118/" + p["pid"]).encode()).hexdigest()
        groups[key].append((score, p))
    selected, development, used = [], [], set()
    for key in ["Course_REQUIRES_SKILL", "Course_TEACHES_SKILL", "JobPosting_REQUIRES_SKILL",
                "JobPosting_PREFERS_SKILL", "skills_desc", "course_other", "job_other"]:
        n = 2 if key.endswith("other") else 4
        chosen = []
        for _, p in sorted(groups[key], key=lambda pair: pair[0]):
            if p["doc"] in used:
                continue
            used.add(p["doc"])
            chosen.append(dict(p, stratum=key))
            if len(chosen) == n + 2:
                break
        if len(chosen) < n:
            raise ValueError("Too few passages in " + key)
        selected.extend(chosen[:n])
        development.extend(chosen[n:])
    return selected, development


def main():
    WORK.mkdir(exist_ok=True)
    catalog = build_catalog()
    write_lines(DATA / "catalog.jsonl", catalog)
    passages = list(source_passages())
    write_lines(WORK / "passages.jsonl.gz", passages)
    test, additional = sample_passages(passages, catalog)
    write_lines(EVAL / "passages.jsonl", test)
    write_lines(DATA / "model_passages.jsonl", test + additional)
    counts = {f: sum(p["field"] == f for p in passages) for f in sum(FIELDS.values(), [])}
    documents = {f: len({p["doc"] for p in passages if p["field"] == f}) for f in counts}
    write_json(DATA / "coverage.json", dict(passages=counts, nonempty_documents=documents,
               catalog_size=len(catalog), evaluation=len(test), model_passages=len(test + additional)))
    print(counts, Counter(p["stratum"] for p in test))


if __name__ == "__main__":
    main()

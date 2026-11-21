import csv
import hashlib
from collections import defaultdict
from common import DATA, RAW, RESULTS, csv_rows, read_lines, write_json
from prepare import slug


def main():
    facts = read_lines(DATA / "facts.jsonl.gz")
    by_doc = defaultdict(list)
    for f in facts:
        by_doc[f["label"], f["doc"]].append(f)
    verified = 0
    for label, name in [("Course", "Coursera.csv"), ("JobPosting", "postings.csv")]:
        for r in csv_rows(next(RAW.rglob(name))):
            if label == "Course":
                url = r["Course URL"]
                doc = "c_" + slug(url.split("/")[-1])
            else:
                doc, url = r["job_id"], r["job_posting_url"]
            items = by_doc.get((label, doc), [])
            if not items or items[0]["source_url"] != url:
                continue
            for f in items:
                start, quote = f["start"], f["evidence_quote"]
                if not quote or r[f["field"]][start:start+len(quote)] != quote or f["mention"] not in quote:
                    raise ValueError("Source span mismatch: " + f["pid"])
                verified += 1
            del by_doc[label, doc]
    if by_doc:
        raise ValueError("Missing raw source documents")
    sample = sorted(facts, key=lambda f: hashlib.sha256(
        ("audit/" + f["pid"] + f["skill_id"] + f["relation"]).encode()).digest())[:60]
    columns = ["pid","source_url","mention","skill_id","relation","method","evidence_quote"]
    with (RESULTS / "fact_audit_blank.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns + ["human_verdict","review_note"])
        writer.writeheader()
        writer.writerows({k:f[k] for k in columns} for f in sample)
    write_json(RESULTS / "source_checks.json", dict(facts=verified, exact_raw_slices=verified,
               sample_rows=len(sample), sample_status="Awaiting human review"))
    print(verified, "exported quotes and mentions verified against raw columns")


if __name__ == "__main__":
    main()

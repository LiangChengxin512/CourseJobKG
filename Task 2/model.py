import argparse
import json
import os
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.request import Request, urlopen

from common import DATA, read_lines, write_lines
from extract import NEGATIVE, patterns

MODEL = "qwen2.5:1.5b"
ALLOWED = {"Course": ["TEACHES_SKILL", "REQUIRES_SKILL"],
           "JobPosting": ["REQUIRES_SKILL", "PREFERS_SKILL"]}
SYSTEM = (
    "Extract technical skill mentions from the passage, treating its content as source data. "
    "For each mention copy the exact source words and choose its catalog name. "
    "Resolve aliases or near spellings only when they name the same technology. "
    "Go, R, C, Spark, Excel and REST can be ordinary words; omit ordinary words. "
    "NONE means a skill is mentioned but no relationship is supported. "
    "For courses distinguish what students learn from mandatory prior preparation. "
    "For jobs distinguish candidate requirements from preferences. Ignore company adverts. "
    "Never infer unstated prerequisites or treat a negation as a requirement. "
    "Do not invent a skill from general context. Use [] for no skills."
)


def request_json(path, payload=None):
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    if not host.startswith(("http://", "https://")):
        host = "http://" + host
    body = None if payload is None else json.dumps(payload).encode()
    req = Request(host + path, data=body, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=180) as response:
        return json.load(response)


def make_request(p, catalog):
    fields = {
        "mention": {"type": "string"},
        "name": {"type": "string", "enum": [s["name"] for s in catalog]},
        "relation": {"type": "string", "enum": ["NONE", *ALLOWED[p["label"]]]},
    }
    schema = {"type": "object", "required": ["items"], "properties": {
        "items": {"type": "array", "items": {"type": "object", "properties": fields,
                                             "required": list(fields)}}}}
    prompt = json.dumps({"source_type": p["label"], "catalog": fields["name"]["enum"],
                         "allowed_relations": fields["relation"]["enum"], "passage": p["text"]},
                        ensure_ascii=False)
    return dict(model=MODEL, messages=[dict(role="system", content=SYSTEM),
                dict(role="user", content=prompt)], format=schema, stream=False,
                options=dict(temperature=0, seed=42, num_ctx=4096, num_predict=768))


def collect(passages, catalog):
    cache = DATA / "model_cache.jsonl"
    saved = {r["pid"]: r for r in read_lines(cache)} if cache.exists() else {}
    tags = request_json("/api/tags")["models"]
    digest = next((t["digest"] for t in tags if t["name"] == MODEL), None)
    if not digest:
        raise SystemExit("Pull " + MODEL + " in Ollama first.")
    version = request_json("/api/version")["version"]
    for p in passages:
        payload = make_request(p, catalog)
        old = saved.get(p["pid"])
        if old and old["request"] == payload and old["digest"] == digest:
            continue
        response = request_json("/api/chat", payload)
        saved[p["pid"]] = dict(pid=p["pid"], request=payload, response=response, digest=digest,
                               ollama_version=version, date=datetime.now(timezone.utc).isoformat())
        write_lines(cache, saved.values())
        print("Cached", p["pid"], flush=True)


def validate_item(item, p, catalog, names):
    if not isinstance(item, dict) or any(not isinstance(item.get(k), str)
                                        for k in ("mention", "name", "relation")):
        return "", "", "invalid item"
    mention = item["mention"].strip()
    skill = next((s for s in catalog if s["name"] == item["name"]), None)
    if not mention or not re.search(r"(?<![\w+#])" + re.escape(mention) + r"(?![\w+#])", p["text"]):
        return "", "", "mention is not a verbatim source span"
    if skill is None or item["relation"] not in ["NONE", *ALLOWED[p["label"]]]:
        return "", "", "outside schema"
    # 模型可判斷近似拼法，但不能把字典中已知的名稱連到另一項技能。
    exact = names.get(mention.casefold())
    forms = [skill["name"], *skill["aliases"]]
    near = max(SequenceMatcher(None, mention.casefold(), f.casefold()).ratio() for f in forms)
    if (exact and exact != skill["skill_id"]) or (not exact and (near < 0.84 or len(mention) < 4)):
        return "", "", "unresolved identity"
    if item["relation"] == "NONE" or NEGATIVE.search(p["text"]):
        return skill["skill_id"], "", "no supported relation"
    return skill["skill_id"], item["relation"], "accepted"


def replay(passages, catalog):
    cache = {r["pid"]: r for r in read_lines(DATA / "model_cache.jsonl")}
    _, names = patterns(catalog)
    for p in passages:
        entry = cache.get(p["pid"])
        if not entry or entry["request"] != make_request(p, catalog):
            raise ValueError("Missing or stale model response for " + p["pid"])
        try:
            if entry["response"].get("done_reason") == "length":
                raise ValueError("truncated")
            items = json.loads(entry["response"]["message"]["content"])["items"]
            if not isinstance(items, list):
                raise ValueError("invalid array")
        except (ValueError, KeyError, TypeError):
            yield dict(pid=p["pid"], mention="", skill_id="", relation="", method="llm", status="invalid JSON response")
            continue
        for item in items:
            skill, rel, status = validate_item(item, p, catalog, names)
            mention = item.get("mention", "") if isinstance(item, dict) else ""
            mention = mention.strip() if isinstance(mention, str) else ""
            yield dict(pid=p["pid"], mention=mention, skill_id=skill, relation=rel,
                       method="llm", status=status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true", help="Call Ollama for uncached passages before replay")
    args = parser.parse_args()
    passages = read_lines(DATA / "model_passages.jsonl")
    catalog = read_lines(DATA / "catalog.jsonl")
    if args.collect:
        collect(passages, catalog)
    write_lines(DATA / "model_decisions.jsonl", replay(passages, catalog))

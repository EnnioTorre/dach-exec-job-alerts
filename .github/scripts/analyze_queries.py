"""Offline source-query contribution report from downloaded GitHub run evidence."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from job_identity import posting_identity
from scrape_jobs import _build_source_url


def load(folder, name):
    paths = sorted(folder.rglob(name))
    if len(paths) > 1:
        raise ValueError(f"{folder}: ambiguous {name}")
    return json.loads(paths[0].read_text()) if paths else None


def classify(observations):
    if any(o["published"] or any((o.get(k) or 0) > 0 for k in ("pool", "shortlisted"))
           for o in observations):
        return "keep", "Positive pool, shortlist or published evidence"
    healthy = [o for o in observations if o["health"] == "healthy"
               and o["pool"] is not None and o["shortlisted"] is not None
               and o["publication_known"]]
    if len(healthy) >= 3:
        return "candidate", "At least three comparable healthy observations with zero useful yield"
    return "inconclusive", "Fewer than three healthy observations with complete contribution evidence"


def health_blocks(log):
    blocks, current = {}, None
    for line in log.splitlines():
        match = re.search(r"Fetching (\S+) \[", line)
        if match:
            current = match[1]
        if current:
            blocks.setdefault(current, []).append(line)
    return blocks


def analyze(root):
    issues = load(root, "issues.json") or []
    issues = {i["url"]: i for i in issues}
    groups, runs = {}, []
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        meta = load(folder, "run.json")
        if meta is None:
            raise ValueError(f"{folder}: missing run.json")
        runs.append(meta)
        registry, config = load(folder, "sources.json"), load(folder, "position_filter.json")
        if registry is None or config is None:
            raise ValueError(f"{folder}: historical configuration required")
        raw, ranked, pool = (load(folder, n) for n in
                             ("jobs_raw.json", "jobs_ranked.json", "jobs_pool.json"))
        log_path = folder / "run.log"
        log = log_path.read_text() if log_path.exists() else ""
        blocks = health_blocks(log)
        links = re.findall(r"Issue created: (https://github.com/\S+)", log)
        issue = issues.get(links[-1]) if links else None
        publication_known = issue is not None or bool(log) and meta["conclusion"] == "failure" and not links
        published = set()
        if issue:
            for line in issue["body"].splitlines():
                if re.match(r"\|\s*\d+\s*\|", line):
                    published.update(re.findall(r"\]\((https?://[^)]+)\)", line))
        identities = {posting_identity({"application_url": url}) for url in published}
        funnel = (ranked or {}).get("ranked_funnel", {}).get("by_source")
        pool_counts = Counter(j.get("source_name") for j in (pool or {}).get("jobs", []))
        for source in registry["sources"]:
            name = source["name"]
            query = _build_source_url(source, config["search_keyword_sets"])
            key = (name, query)
            group = groups.setdefault(key, {"source": name, "query": query, "observations": []})
            stats = (raw or {}).get("stats", {})
            block = "\n".join(blocks.get(name, []))
            bad = re.search(r"SKIP|ERROR|fetch failed|HTTP (?:429|[45]\d\d)|Traceback", block)
            health = "blocked_or_failed" if bad else "healthy" if (
                block and name in stats and stats[name] > 0) else "unknown"
            counts = (funnel or {}).get(name, {})
            rows = [j for data in (raw, pool, ranked) for j in (data or {}).get("jobs", [])]
            protected = [{"title": j.get("title", ""), "url": j.get("application_url")
                          or j.get("source_url", "")} for j in rows
                         if j.get("source_name") == name and posting_identity(j) in identities]
            protected = list({(p["title"], p["url"]): p for p in protected}.values())
            group["observations"].append({
                "run": meta["databaseId"], "revision": meta["headSha"], "health": health,
                "fetched": stats.get(name), "pool": pool_counts.get(name, 0) if pool else None,
                "reached": counts.get("reached", 0) if funnel is not None else None,
                "passed": counts.get("passed", 0) if funnel is not None else None,
                "shortlisted": counts.get("shortlisted", 0) if funnel is not None else None,
                "publication_known": publication_known, "published": protected,
            })
    result = []
    for key in sorted(groups):
        group = groups[key]
        group["classification"], group["rationale"] = classify(group["observations"])
        result.append(group)
    return {"runs": runs, "queries": result, "limitations": [
        "Zero raw counts without positive fetch confirmation are unknown, never healthy zeros.",
        "Deduplication can lose source attribution; published-row protection is not exhaustive.",
        "Ranked shortlists are not publication evidence; only actual issue table links are used.",
        "Changed effective query URLs are separate groups; missing artifacts remain unknown.",
        "Healthy means positive raw results without errors in the source log block.",
    ]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.evidence), indent=2, sort_keys=True))

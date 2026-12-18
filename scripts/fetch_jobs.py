import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

DATA_DIR = "data"
JOBS_FILE = os.path.join(DATA_DIR, "jobs.json")
COMPANIES_FILE = "companies.json"

EXCLUDE_KEYWORDS = [
    "software engineer", "frontend", "backend", "full stack", "devops",
    "sre", "ios developer", "android developer", "cybersecurity",
    "help desk", "it support", "network administrator"
]

FIELD_RULES = {
    "Process & Metallurgy": [
        "metallurg", "process engineer", "mineral processing", "hydromet",
        "pyromet", "flotation", "plant engineer", "mill", "concentrator", "refinery"
    ],
    "Mining & Operations": [
        "mining engineer", "mine planning", "drill", "blast", "production engineer",
        "operations", "superintendent", "plant supervisor", "continuous improvement"
    ],
    "Water & Environmental": [
        "water", "tailings", "wastewater", "environmental", "sustainability",
        "reclamation", "hydrolog", "esg"
    ],
    "Lab & Quality": [
        "chemist", "assay", "laboratory", "quality control", "qa/qc",
        "analytical", "sampling", "iso"
    ],
    "Data & Controls": [
        "process control", "scada", "automation", "plc", "metallurgical data",
        "data analyst", "optimization"
    ]
}

def fetch_json(url: str):
    req = Request(url, headers={"User-Agent": "MiningProcessJobsBot/1.0"})
    with urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def is_excluded(title: str) -> bool:
    t = title.lower()
    return any(kw in t for kw in EXCLUDE_KEYWORDS)

def classify_field(title: str) -> str | None:
    t = title.lower()
    for field, keywords in FIELD_RULES.items():
        if any(kw in t for kw in keywords):
            return field
    return None

def parse_greenhouse(company: dict) -> list[dict]:
    token = company["board_token"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
    payload = fetch_json(url)
    results = []
    for job in payload.get("jobs", []):
        title = job.get("title", "").strip()
        if is_excluded(title):
            continue
        field = classify_field(title)
        if not field:
            continue
        results.append({
            "id": f"gh-{token}-{job.get('id')}",
            "title": title,
            "company": company["name"],
            "field": field,
            "location": (job.get("location") or {}).get("name") or company.get("region_default", "Unspecified"),
            "url": job.get("absolute_url", ""),
            "updated_at": job.get("updated_at", ""),
            "source": "Greenhouse"
        })
    return results

def parse_lever(company: dict) -> list[dict]:
    site = company["site"]
    url = f"https://api.lever.co/v0/postings/{site}?mode=json"
    payload = fetch_json(url)
    results = []
    for job in payload:
        title = job.get("text", "").strip()
        if is_excluded(title):
            continue
        field = classify_field(title)
        if not field:
            continue
        results.append({
            "id": f"lv-{site}-{job.get('id')}",
            "title": title,
            "company": company["name"],
            "field": field,
            "location": (job.get("categories") or {}).get("location") or company.get("region_default", "Unspecified"),
            "url": job.get("hostedUrl", ""),
            "updated_at": "",
            "source": "Lever"
        })
    return results

def update_readme(jobs: list[dict]):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Process Engineering, Metallurgy & Mining Jobs",
        "",
        f"Auto-updated daily. **Last updated:** {now} | **Open roles:** {len(jobs)}",
        "",
        "Excludes generic software/IT roles. Fork this repo and edit `companies.json` to customize for your field.",
        "",
        "| Field | Title | Company | Location | Link |",
        "| :--- | :--- | :--- | :--- | :--- |"
    ]
    for j in jobs[:250]:
        safe_title = j["title"].replace("|", "/")
        lines.append(f"| {j['field']} | {safe_title} | {j['company']} | {j['location']} | [Apply]({j['url']}) |")
    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(COMPANIES_FILE, "r", encoding="utf-8") as f:
        companies = json.load(f)

    all_jobs = []
    seen_urls = set()

    for c in companies:
        try:
            if c["type"] == "greenhouse":
                found = parse_greenhouse(c)
            elif c["type"] == "lever":
                found = parse_lever(c)
            else:
                found = []
            for j in found:
                key = j["url"].split("?")[0].lower()
                if key not in seen_urls:
                    seen_urls.add(key)
                    all_jobs.append(j)
        except Exception as exc:
            print(f"[WARN] Failed {c.get('name')}: {exc}")

    all_jobs.sort(key=lambda x: (x["field"], x["company"], x["title"]))
    with open(JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, indent=2, ensure_ascii=False)

    update_readme(all_jobs)
    print(f"Saved {len(all_jobs)} jobs.")

if __name__ == "__main__":
    main()

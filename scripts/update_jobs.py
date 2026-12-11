#!/usr/bin/env python3
"""
Fetches verified remote tech jobs from Karier.co API and updates README.md.
Uses only Python 3 standard library (no external dependencies).
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

API_URL = "https://api.karier.co/v1/jobs/search"
PRIORITY_COUNTRIES = ["us", "gb", "de", "sg", "ca", "au", "in", "sa"]
COUNTRY_FLAGS = {
    "us": "🇺🇸 US",
    "gb": "🇬🇧 UK",
    "de": "🇩🇪 DE",
    "sg": "🇸🇬 SG",
    "ca": "🇨🇦 CA",
    "au": "🇦🇺 AU",
    "in": "🇮🇳 IN",
    "sa": "🇸🇦 SA",
}
TECH_DOMAINS = {
    "software_engineering",
    "data_ai",
    "it_infrastructure",
    "cybersecurity",
    "product_design",
    "qa_testing",
    "devops_cloud",
    "engineering",
    "technology",
}
MAX_JOBS = 100


def fetch_jobs(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "mode": "remote",
            "country": ",".join(PRIORITY_COUNTRIES),
            "limit": str(limit),
            "offset": str(offset),
        }
    )
    req = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={
            "User-Agent": "karierco-remote-tech-jobs-bot/1.0 (+https://github.com/karierco/remote-tech-jobs)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return payload.get("data", {}).get("hits", [])


def is_remote_tech(job: dict[str, Any]) -> bool:
    if not job.get("public_slug") or not job.get("title"):
        return False
    if job.get("is_tech") is True:
        return True
    domain = (job.get("category_domain") or "").lower()
    return domain in TECH_DOMAINS


def escape_md(text: str) -> str:
    return (
        text.replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
        .strip()
    )


def format_salary(job: dict[str, Any]) -> str:
    s_min = job.get("salary_min")
    s_max = job.get("salary_max")
    currency = (job.get("salary_currency") or "").upper()
    period = (job.get("salary_period") or "").lower()

    if not s_min and not s_max:
        return "—"

    def fmt_num(val: float | int) -> str:
        val = float(val)
        if val >= 1000:
            return f"{val / 1000:.0f}k" if val % 1000 == 0 else f"{val / 1000:.1f}k"
        return f"{val:.0f}"

    if s_min and s_max and s_min != s_max:
        rng = f"{fmt_num(s_min)}–{fmt_num(s_max)}"
    else:
        rng = fmt_num(s_min or s_max)

    suffix = ""
    if period in ("year", "yearly", "annual"):
        suffix = "/yr"
    elif period in ("month", "monthly"):
        suffix = "/mo"
    elif period in ("hour", "hourly"):
        suffix = "/hr"

    return f"{currency} {rng}{suffix}".strip()


def format_location(job: dict[str, Any]) -> str:
    countries = job.get("countries") or []
    cc = countries[0].lower() if countries else ""
    if cc in COUNTRY_FLAGS:
        return f"Remote ({COUNTRY_FLAGS[cc]})"
    if cc:
        return f"Remote ({cc.upper()})"
    return "Remote (Global)"


def job_url(job: dict[str, Any]) -> str:
    countries = job.get("countries") or []
    cc = countries[0].lower() if countries else "global"
    slug = job["public_slug"]
    return f"https://karier.co/{cc}/job/{slug}"


def format_date(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d")
    except ValueError:
        return "—"


def build_readme(jobs: list[dict[str, Any]]) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    badge_date = urllib.parse.quote(now_str.replace("-", "--"))
    count = len(jobs)

    lines = [
        "# 🌍 Remote Tech Jobs (Daily Auto-Updated)",
        "",
        f"![Last Updated](https://img.shields.io/badge/Updated-{badge_date}-blue) "
        f"![Active Jobs](https://img.shields.io/badge/Remote%20Tech%20Jobs-{count}-brightgreen) "
        "[![Powered by Karier.co](https://img.shields.io/badge/Powered%20by-Karier.co-0066ff)](https://karier.co)",
        "",
        "A daily auto-updated list of verified **remote software engineering, AI/ML, DevOps, cloud, cybersecurity, and IT** jobs worldwide — aggregated by **[Karier.co](https://karier.co)**.",
        "",
        "> ⭐ **Star or Watch** this repo to get fresh remote tech roles every day.",
        "",
        "### Browse More Jobs by Country",
        "🇺🇸 [United States](https://karier.co/us/jobs) · "
        "🇬🇧 [United Kingdom](https://karier.co/gb/jobs) · "
        "🇩🇪 [Germany](https://karier.co/de/jobs) · "
        "🇸🇬 [Singapore](https://karier.co/sg/jobs) · "
        "🇨🇦 [Canada](https://karier.co/ca/jobs) · "
        "🇦🇺 [Australia](https://karier.co/au/jobs) · "
        "🇮🇳 [India](https://karier.co/in/jobs) · "
        "🇸🇦 [Saudi Arabia](https://karier.co/sa/jobs)",
        "",
        "---",
        "",
        f"## Latest Remote Tech Roles ({count})",
        "",
        "| Role | Company | Location | Salary | Posted | Apply |",
        "| :--- | :--- | :--- | :--- | :---: | :---: |",
    ]

    for job in jobs:
        title = escape_md(job.get("title", ""))
        company = escape_md(job.get("company") or "Confidential")
        loc = format_location(job)
        salary = format_salary(job)
        posted = format_date(job.get("posted_at"))
        url = job_url(job)
        lines.append(f"| **{title}** | {company} | {loc} | {salary} | {posted} | [Apply →]({url}) |")

    lines.extend(
        [
            "",
            "---",
            "",
            "## How It Works",
            "- Updated automatically every day at **06:00 UTC** via GitHub Actions.",
            "- Sources verified, active remote tech roles from **[Karier.co](https://karier.co)**.",
            "- Looking for non-remote or more specialized roles? Search thousands of active listings at **[karier.co/jobs](https://karier.co/jobs)**.",
            "",
        ]
    )

    return "\n".join(lines)


def main() -> None:
    collected: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    for page in range(5):
        hits = fetch_jobs(limit=100, offset=page * 100)
        if not hits:
            break
        for job in hits:
            slug = job.get("public_slug")
            if not slug or slug in seen_slugs:
                continue
            if is_remote_tech(job):
                seen_slugs.add(slug)
                collected.append(job)
                if len(collected) >= MAX_JOBS:
                    break
        if len(collected) >= MAX_JOBS:
            break

    if not collected:
        raise RuntimeError("No remote tech jobs returned from API; aborting update.")

    readme_path = Path(os.environ.get("README_PATH", "README.md"))
    readme_path.write_text(build_readme(collected), encoding="utf-8")
    print(f"Updated {readme_path} with {len(collected)} remote tech jobs.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Fetches verified remote tech jobs worldwide from Karier.co API and updates README.md.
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

CURRENCY_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "CAD": "CA$",
    "AUD": "A$",
    "SGD": "S$",
    "INR": "₹",
    "JPY": "¥",
    "CHF": "CHF ",
    "IDR": "Rp",
}

MAX_JOBS = 100


def country_flag(cc: str) -> str:
    cc = cc.strip().upper()
    if len(cc) != 2 or not cc.isalpha():
        return "🌍"
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in cc)


def fetch_jobs(limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "mode": "remote",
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


def escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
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
        if val >= 1_000_000:
            return f"{val / 1_000_000:.1f}M"
        if val >= 1000:
            return f"{val / 1000:.0f}k" if val % 1000 == 0 else f"{val / 1000:.1f}k"
        return f"{val:.0f}"

    sym = CURRENCY_SYMBOLS.get(currency, f"{currency} " if currency else "")
    if s_min and s_max and s_min != s_max:
        rng = f"{sym}{fmt_num(s_min)}–{fmt_num(s_max)}"
    else:
        rng = f"{sym}{fmt_num(s_min or s_max)}"

    suffix = ""
    if period in ("year", "yearly", "annual"):
        suffix = "/yr"
    elif period in ("month", "monthly"):
        suffix = "/mo"
    elif period in ("hour", "hourly"):
        suffix = "/hr"

    return f"{rng}{suffix}".strip()


def format_location(job: dict[str, Any]) -> str:
    countries = job.get("countries") or []
    if not countries:
        return "🌍 Global"
    cc = countries[0].upper()
    return f"{country_flag(cc)}&nbsp;{cc}"


def job_url(job: dict[str, Any]) -> str:
    countries = job.get("countries") or []
    cc = countries[0].lower() if countries else "global"
    slug = job["public_slug"]
    return f"https://karier.co/{cc}/job/{slug}"


def format_age(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        days = max(0, delta.days)
        if days == 0:
            return "Today"
        return f"{days}d"
    except ValueError:
        return "—"


def build_readme(jobs: list[dict[str, Any]]) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    badge_date = urllib.parse.quote(now_str.replace("-", "--"))
    count = len(jobs)
    unique_countries = sorted({(j.get("countries") or ["global"])[0].upper() for j in jobs})
    country_count = len([c for c in unique_countries if c != "GLOBAL"])

    rows: list[str] = []
    for job in jobs:
        company = escape_html(job.get("company") or "Confidential")
        title = escape_html(job.get("title", ""))
        loc = format_location(job)
        salary = escape_html(format_salary(job))
        age = format_age(job.get("posted_at"))
        url = job_url(job)
        rows.append(
            "    <tr>\n"
            f"      <td><strong>{company}</strong></td>\n"
            f"      <td><a href=\"{url}\">{title}</a></td>\n"
            f"      <td align=\"center\">{loc}</td>\n"
            f"      <td align=\"right\"><code>{salary}</code></td>\n"
            f"      <td align=\"center\">{age}</td>\n"
            f"      <td align=\"center\"><a href=\"{url}\"><img src=\"https://img.shields.io/badge/Apply-0066FF?style=flat-square\" alt=\"Apply\" /></a></td>\n"
            "    </tr>"
        )

    table_html = "\n".join(
        [
            "<table>",
            "  <thead>",
            "    <tr>",
            "      <th align=\"left\">Company</th>",
            "      <th align=\"left\">Role</th>",
            "      <th align=\"center\">Country</th>",
            "      <th align=\"right\">Salary</th>",
            "      <th align=\"center\">Age</th>",
            "      <th align=\"center\">Apply</th>",
            "    </tr>",
            "  </thead>",
            "  <tbody>",
            *rows,
            "  </tbody>",
            "</table>",
        ]
    )

    return f"""<div align="center">

<a href="https://karier.co">
  <img src="https://karier.co/karier-logo.png" alt="Karier.co" height="44" />
</a>

# 🌍 Remote Tech Jobs

**A daily auto-updated directory of verified remote software engineering, AI/ML, DevOps, cloud, cybersecurity, and IT roles from companies hiring worldwide.**

[![Last Updated](https://img.shields.io/badge/Updated-{badge_date}-0066FF?style=flat-square)](https://karier.co/jobs)
[![Active Roles](https://img.shields.io/badge/Active%20Roles-{count}-10B981?style=flat-square)](https://karier.co/jobs)
[![Countries](https://img.shields.io/badge/Countries-{country_count}%2B-6366F1?style=flat-square)](https://karier.co/jobs)
[![Powered by Karier.co](https://img.shields.io/badge/Powered%20by-Karier.co-111827?style=flat-square)](https://karier.co)

<p>
  <a href="#-latest-remote-tech-roles-{count}"><strong>Jump to Job List ↓</strong></a> ·
  <a href="https://karier.co/jobs"><strong>Search All Global Jobs →</strong></a>
</p>

</div>

---

## 💡 About This Repository

Finding legitimate remote tech jobs often means digging through cluttered job boards, expired postings, and misleading "remote" tags. This repository solves that by maintaining a **clean, distraction-free, daily-updated list** of active remote tech positions aggregated by **[Karier.co](https://karier.co)**.

- **What's Included:** Verified remote roles across Software Engineering, Full-Stack, Backend/Frontend, Data & AI/ML, DevOps & Cloud, Cybersecurity, QA, Product Design, and IT Support.
- **Global Coverage:** Open to candidates across **{country_count}+ countries** worldwide (not limited to a single region).
- **Always Fresh:** Automatically refreshed every day at **06:00 UTC** via GitHub Actions so expired listings drop off and new roles appear at the top.
- **Salary Transparency:** Displays verified salary ranges whenever disclosed by the employer.

### 🧭 How to Use This List
1. **Quick Filter:** Press `Ctrl+F` (or `Cmd+F` on Mac) to search by role (`Python`, `DevOps`, `Senior`), company, or country code (`US`, `DE`, `GB`, `SG`, `IN`, `BR`).
2. **Apply Directly:** Click the blue **Apply** button on any row to view full job details, required skills, and application links on **[Karier.co](https://karier.co)**.
3. **Stay Updated:** **Star ⭐** or **Watch 👀** this repository to keep fresh remote tech roles in your GitHub feed.
4. **Need Advanced Filters?** Filter thousands more remote, hybrid, and on-site roles by skill, experience level, or salary at **[karier.co/jobs](https://karier.co/jobs)**.

### 🔎 Browse by Major Market
🇺🇸 [United States](https://karier.co/us/jobs) · 🇬🇧 [United Kingdom](https://karier.co/gb/jobs) · 🇩🇪 [Germany](https://karier.co/de/jobs) · 🇸🇬 [Singapore](https://karier.co/sg/jobs) · 🇨🇦 [Canada](https://karier.co/ca/jobs) · 🇦🇺 [Australia](https://karier.co/au/jobs) · 🇮🇳 [India](https://karier.co/in/jobs) · 🇸🇦 [Saudi Arabia](https://karier.co/sa/jobs) · 🌍 [All Countries](https://karier.co/jobs)

---

## 📋 Latest Remote Tech Roles ({count})

{table_html}

---

## ⚙️ How It Works

This repository is 100% automated using GitHub Actions ([`.github/workflows/update.yml`](.github/workflows/update.yml)) and a lightweight zero-dependency Python script ([`scripts/update_jobs.py`](scripts/update_jobs.py)):
1. Every day at **06:00 UTC**, the workflow queries the live **Karier.co** job search index for active remote tech listings worldwide.
2. It filters for verified technology roles, normalizes country flags, salary ranges, and posting ages, and regenerates this `README.md`.
3. Changes are committed automatically so the list stays up to date without manual intervention.

---

<div align="center">

**Maintained by [Karier.co](https://karier.co)** — Global Job Search Engine & Career Platform

[Explore All Jobs](https://karier.co/jobs) · [GitHub Profile](https://github.com/karierco)

</div>
"""


def main() -> None:
    collected: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    for page in range(6):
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

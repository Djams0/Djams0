#!/usr/bin/env python3
"""Refresh the public GitHub profile data used by the SVG dashboard.

Only completed API responses are written.  GitHub search indexes commits on the
default branch; this is deliberately not a count of every commit in every branch.
"""

from __future__ import annotations

import calendar
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/profile-snapshot.json"
USER = "Djams0"


def get_json(endpoint: str, params: dict[str, str | int] | None = None) -> dict:
    url = "https://api.github.com/" + endpoint
    if params:
        url += "?" + urlencode(params)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "djams0-profile-dashboard",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (403, 429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"GitHub API {endpoint}: HTTP {exc.code}") from exc
            # Rate limit errors should stop rather than publish an incomplete graph.
            if exc.code in (403, 429) and exc.headers.get("x-ratelimit-remaining") == "0":
                raise RuntimeError("GitHub API rate limit reached; existing dashboard preserved") from exc
            time.sleep(2 ** attempt)
        except (URLError, TimeoutError) as exc:
            if attempt == 2:
                raise RuntimeError(f"GitHub API {endpoint}: network error") from exc
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def search_count(endpoint: str, query: str) -> int:
    for attempt in range(2):
        result = get_json(endpoint, {"q": query, "per_page": 1})
        # Search is limited to 30 requests/minute with GITHUB_TOKEN, or 10
        # without it. Throttle both scheduled and local refreshes.
        time.sleep(2.2 if os.environ.get("GITHUB_TOKEN") else 7)
        if result.get("incomplete_results") is False and isinstance(result.get("total_count"), int):
            return result["total_count"]
        if attempt < 1:
            time.sleep(2 ** attempt)
    # GitHub occasionally flags broad searches as incomplete even when they
    # return a number. Split the date range and sum complete smaller searches.
    if "author-date:" in query:
        prefix, dates = query.rsplit("author-date:", 1)
        start, end = (datetime.strptime(part, "%Y-%m-%d").date() for part in dates.split(".."))
        if start < end:
            midpoint = start + (end - start) // 2
            left = search_count(endpoint, f"{prefix}author-date:{start}..{midpoint}")
            right = search_count(endpoint, f"{prefix}author-date:{midpoint + timedelta(days=1)}..{end}")
            return left + right
    raise RuntimeError(f"GitHub search incomplete: {endpoint} {query}")


def collect(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("An aware UTC date is required")
    now = now.astimezone(timezone.utc)
    year = now.year
    user = get_json(f"users/{USER}")
    if user.get("login", "").lower() != USER.lower():
        raise RuntimeError("Unexpected GitHub user response")

    commits, prs = [], []
    for month in range(1, 13):
        if month > now.month:
            commits.append(None)
            prs.append(None)
            continue
        first = f"{year}-{month:02d}-01"
        last_day = min(calendar.monthrange(year, month)[1], now.day if month == now.month else 31)
        last = f"{year}-{month:02d}-{last_day:02d}"
        dates = f"{first}..{last}"
        commits.append(search_count("search/commits", f"author:{USER} author-date:{dates}"))
        prs.append(search_count("search/issues", f"is:pr author:{USER} is:public created:{dates}"))

    return {
        "as_of_utc": now.date().isoformat(),
        "year": year,
        "public_repositories_owned": user["public_repos"],
        "public_prs_authored": search_count("search/issues", f"is:pr author:{USER} is:public"),
        "public_prs_authored_merged": search_count("search/issues", f"is:pr author:{USER} is:public is:merged"),
        "public_commits_by_month": commits,
        "public_prs_created_by_month": prs,
        "methods": {
            "public_repositories_owned": "GET /users/Djams0 public_repos; includes public forks.",
            "public_prs_authored": "GitHub public issue search, is:pr author:Djams0 is:public; all repositories.",
            "public_prs_authored_merged": "Same public issue search with is:merged.",
            "public_prs_created_by_month": "Public PR search grouped by UTC creation month; current month partial; future months omitted.",
            "public_commits_by_month": "GitHub public commit search author:Djams0 grouped by author-date in UTC. Search indexes commits on repositories' default branches; other branches and unindexed commits may be absent. Counts can differ from GitHub's contribution calendar."
        },
        "sources": {
            "public_repositories_owned": "https://github.com/Djams0?tab=repositories",
            "public_prs_authored": "https://github.com/pulls?q=is%3Apr+author%3ADjams0+is%3Apublic",
            "public_prs_authored_merged": "https://github.com/pulls?q=is%3Apr+author%3ADjams0+is%3Apublic+is%3Amerged",
            "public_commits_by_month": "https://github.com/search?q=author%3ADjams0&type=commits"
        }
    }


if __name__ == "__main__":
    data = collect()
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated public activity for {data['year']} as of {data['as_of_utc']} UTC")

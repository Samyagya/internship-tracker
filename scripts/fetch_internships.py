#!/usr/bin/env python3
"""Fetch, verify, and upsert internship listings into Supabase.

Pulls active internships from:
  - SimplifyJobs/Summer2027-Internships (.github/scripts/listings.json)
  - VikashPR/Global-Internship-List (Readme.md)

Uses only the Python standard library so it runs cleanly without extra setup.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SIMPLIFY_REPO = "SimplifyJobs/Summer2027-Internships"
SIMPLIFY_JSON_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/"
    "dev/.github/scripts/listings.json"
)

VIKASH_REPO = "VikashPR/Global-Internship-List"
VIKASH_README_URL = (
    "https://raw.githubusercontent.com/VikashPR/Global-Internship-List/"
    "main/Readme.md"
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

ATS_DOMAINS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "myworkdayjobs.com",
    "workday.com",
    "smartrecruiters.com",
    "icims.com",
    "jobvite.com",
    "workable.com",
    "breezy.hr",
    "bamboohr.com",
    "recruitee.com",
    "taleo.net",
    "successfactors.com",
    "successfactors.eu",
    "eightfold.ai",
    "oraclecloud.com",
    "rippling.com",
    "gem.com",
    "applytojob.com",
    "pinpointhq.com",
    "personio.de",
    "personio.com",
    "brassring.com",
    "avature.net",
    "phenom.com",
    "dover.com",
    "ycombinator.com",
    "wellfound.com",
)

BLOCKED_AGGREGATORS = (
    "linkedin.com",
    "indeed.com",
    "glassdoor.com",
    "ziprecruiter.com",
    "monster.com",
    "bit.ly",
    "tinyurl.com",
    "forms.gle",
    "docs.google.com",
    "drive.google.com",
    "t.me",
    "simplify.jobs",
    "github.com",
)

CAREER_HOST_TOKENS = (
    "careers.",
    "career.",
    "jobs.",
    "job.",
    "talent.",
    "university.",
    "interns.",
    "apply.",
    "join.",
    "campus.",
    "earlycareers.",
)

CAREER_PATH_RE = re.compile(
    r"/(career|careers|job|jobs|intern|interns|internship|internships|"
    r"student|students|university|campus|opportunit|position|positions|"
    r"opening|openings|fellowship|program|programs|summer|apply|recruiting|"
    r"vacanc|research|education|training)",
    re.IGNORECASE,
)

MD_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^\s)]+)\)")
HTML_TAG_RE = re.compile(r"<[^>]+>")
NON_TEXT_PREFIX_RE = re.compile(r"^[\W_]+", re.UNICODE)


def load_env(paths: list[Path] | None = None) -> None:
    """Populate os.environ from .env.local / .env without overwriting existing keys."""
    if paths is None:
        root = Path(__file__).resolve().parent.parent
        paths = [root / ".env.local", root / ".env"]

    for path in paths:
        if not path.is_file():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def http_get_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_text(raw: str) -> str:
    # Unwrap markdown links before stripping HTML tags so icon-only links like [<kbd>🔗</kbd>](url) drop cleanly.
    text = MD_LINK_RE.sub(
        lambda m: "" if "kbd" in m.group(1).lower() else HTML_TAG_RE.sub("", m.group(1)).strip(),
        raw,
    )
    text = HTML_TAG_RE.sub("", text)
    text = html.unescape(text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def strip_leading_symbols(raw: str) -> str:
    cleaned = clean_text(raw)
    cleaned = NON_TEXT_PREFIX_RE.sub("", cleaned).strip()
    return cleaned


def is_http_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def format_locations(locations: Any) -> str:
    if not isinstance(locations, list):
        return "Unspecified"
    cleaned = [clean_text(str(loc)) for loc in locations if str(loc).strip()]
    if not cleaned:
        return "Unspecified"
    if len(cleaned) == 1:
        return cleaned[0]
    if len(cleaned) == 2 and len(", ".join(cleaned)) <= 48:
        return ", ".join(cleaned)
    return f"{cleaned[0]} +{len(cleaned) - 1} more"


def normalize_domain(raw: str | None, default: str | None = None) -> str | None:
    if not raw:
        return default
    text = strip_leading_symbols(raw)
    # Drop stray non-ASCII characters (emojis or typo glyphs like '칩') from domain tags.
    text = re.sub(r"[^\x20-\x7E]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = NON_TEXT_PREFIX_RE.sub("", text).strip()
    if not text:
        return default
    # Keep filter dropdown concise by taking the first clause before comma/slash-heavy lists.
    if len(text) > 36 and "," in text:
        text = text.split(",", 1)[0].strip()
    return text or default


def parse_simplify_listings(
    raw_json: str,
    limit: int = 60,
    source_repo: str = SIMPLIFY_REPO,
) -> list[dict[str, Any]]:
    """Parse active, visible listings from SimplifyJobs listings.json."""
    items = json.loads(raw_json)
    active = [
        item
        for item in items
        if isinstance(item, dict)
        and item.get("active") is True
        and item.get("is_visible", True) is not False
        and isinstance(item.get("url"), str)
        and is_http_url(item["url"])
    ]
    active.sort(
        key=lambda x: (x.get("date_posted") or 0, x.get("date_updated") or 0),
        reverse=True,
    )
    if limit > 0:
        active = active[:limit]

    results: list[dict[str, Any]] = []
    for item in active:
        company = clean_text(str(item.get("company_name") or "")) or "Unknown"
        role = clean_text(str(item.get("title") or "")) or "Internship"
        domain = normalize_domain(item.get("category"), default="Software")
        location = format_locations(item.get("locations"))

        summary_parts: list[str] = []
        terms = [str(t).strip() for t in (item.get("terms") or []) if str(t).strip() and str(t).strip().upper() != "N/A"]
        if terms:
            summary_parts.append(f"Terms: {', '.join(terms)}")
        sponsorship = clean_text(str(item.get("sponsorship") or ""))
        if sponsorship and sponsorship.lower() != "other":
            summary_parts.append(f"Sponsorship: {sponsorship}")
        degrees = [str(d).strip() for d in (item.get("degrees") or []) if str(d).strip()]
        if degrees:
            summary_parts.append(f"Degrees: {', '.join(degrees)}")

        results.append(
            {
                "company": company,
                "role": role,
                "domain": domain,
                "location": location,
                "stipend": None,
                "jd_summary": " | ".join(summary_parts) if summary_parts else None,
                "apply_url": item["url"].strip(),
                "source_repo": source_repo,
                "status": "open",
            }
        )
    return results


def _split_md_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator_row(line: str) -> bool:
    cells = _split_md_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c) for c in cells)


def parse_vikash_markdown(
    markdown_text: str,
    limit: int = 0,
    source_repo: str = VIKASH_REPO,
) -> list[dict[str, Any]]:
    """Parse corporate and research internship tables from VikashPR Readme.md."""
    lines = markdown_text.splitlines()
    section = ""
    region = "Global"
    headers: list[str] = []
    in_table = False
    results: list[dict[str, Any]] = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#"):
            in_table = False
            headers = []
            heading = strip_leading_symbols(stripped.lstrip("#").strip())
            if "Corporate Internships" in heading:
                section = "corporate"
                region = "Global"
            elif "Research Internships" in heading:
                section = "research"
                region = "Global"
            elif section == "research" and heading and heading.lower() != "international":
                region = heading
            elif stripped.startswith("## "):
                section = ""
            continue

        if section not in ("corporate", "research"):
            continue

        if not stripped.startswith("|"):
            in_table = False
            headers = []
            continue

        if not in_table:
            if i + 1 < len(lines) and _is_separator_row(lines[i + 1]):
                headers = [clean_text(c).lower() for c in _split_md_row(stripped)]
                in_table = True
            continue

        if _is_separator_row(stripped):
            continue

        cells = _split_md_row(stripped)
        if len(cells) < 2:
            continue

        first_cell = cells[0]
        match = MD_LINK_RE.search(first_cell)
        if not match:
            continue
        url = match.group(2).strip()
        if not is_http_url(url):
            continue

        name = clean_text(first_cell)
        if not name:
            continue

        if section == "corporate":
            industry = clean_text(cells[1]) if len(cells) > 1 else ""
            stipend = clean_text(cells[2]) if len(cells) > 2 else ""
            opportunities = clean_text(cells[3]) if len(cells) > 3 else ""
            location = "India" if "india" in name.lower() else "Global"
            domain = normalize_domain(industry, default="Corporate")
            role = "Internship Program"
            jd_summary = opportunities or None
            company = name
        else:
            fields = clean_text(cells[1]) if len(cells) > 1 else ""
            eligibility = clean_text(cells[2]) if len(cells) > 2 else ""
            stipend = clean_text(cells[3]) if len(cells) > 3 else ""
            deadline = clean_text(cells[4]) if len(cells) > 4 else ""
            notes = clean_text(cells[5]) if len(cells) > 5 else ""

            summary_parts = []
            if fields:
                summary_parts.append(f"Fields: {fields}")
            if eligibility:
                summary_parts.append(f"Eligibility: {eligibility}")
            if deadline:
                summary_parts.append(f"Deadline: {deadline}")
            if notes:
                summary_parts.append(f"Notes: {notes}")

            company = name
            role = "Research Internship"
            domain = "Research"
            location = region or "Global"
            jd_summary = " | ".join(summary_parts) if summary_parts else None

        if stipend and stipend.lower() in ("-", "n/a", "none"):
            stipend_val = None
        else:
            stipend_val = stipend or None

        results.append(
            {
                "company": company,
                "role": role,
                "domain": domain,
                "location": location,
                "stipend": stipend_val,
                "jd_summary": jd_summary,
                "apply_url": url,
                "source_repo": source_repo,
                "status": "open",
            }
        )
        if limit > 0 and len(results) >= limit:
            break

    return results


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def is_valid_career_or_ats_url(url: str, company: str = "") -> bool:
    """Step 2 check: confirm URL points to a known ATS or real career/program page."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False

    host = (parsed.hostname or "").lower().removeprefix("www.")
    if any(_host_matches(host, blocked) for blocked in BLOCKED_AGGREGATORS):
        return False

    if any(_host_matches(host, ats) for ats in ATS_DOMAINS):
        return True

    if any(host.startswith(prefix) for prefix in CAREER_HOST_TOKENS):
        return True

    path_and_query = f"{parsed.path}?{parsed.query}"
    if CAREER_PATH_RE.search(path_and_query):
        return True

    # Academic/research domains often host internship pages at short paths (e.g. /srip, /vbc).
    if host.endswith((".edu", ".ac.in", ".ac.uk", ".ac.jp", ".edu.au", ".gov")):
        return True

    company_tokens = [
        tok for tok in re.findall(r"[a-z0-9]+", company.lower()) if len(tok) >= 4
    ]
    if company_tokens and any(tok in host for tok in company_tokens):
        if re.search(r"/(apply|early|grad|talents?|roles?)", path_and_query, re.IGNORECASE):
            return True

    return False


def verify_url(url: str, company: str = "", timeout: int = 8) -> str:
    """2-step check returning 'verified' or 'not_verified'."""
    if not is_http_url(url):
        return "not_verified"

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    }

    # Try HEAD first to save bandwidth; fall back to GET when servers reject HEAD.
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", resp.getcode())
                final_url = resp.geturl() or url
                if status == 200 and is_valid_career_or_ats_url(final_url, company):
                    return "verified"
                return "not_verified"
        except urllib.error.HTTPError as err:
            code = err.code
            err.close()
            if method == "HEAD" and code in (400, 403, 405, 501):
                continue
            return "not_verified"
        except Exception:
            if method == "HEAD":
                continue
            return "not_verified"

    return "not_verified"


def verify_listings(
    listings: list[dict[str, Any]],
    max_workers: int = 12,
    timeout: int = 8,
) -> list[dict[str, Any]]:
    """Run 2-step link verification concurrently across listings."""
    if not listings:
        return []

    def _check(item: dict[str, Any]) -> dict[str, Any]:
        status = verify_url(item["apply_url"], item.get("company", ""), timeout=timeout)
        return {**item, "verification_status": status}

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(_check, listings))


def deduplicate_listings(listings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop duplicate apply_url rows (keeping the first) for safe batch upsert."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in listings:
        key = item["apply_url"].strip()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def upsert_to_supabase(
    rows: list[dict[str, Any]],
    supabase_url: str,
    supabase_key: str,
    batch_size: int = 50,
    timeout: int = 20,
) -> int:
    """Upsert rows into public.internships via Supabase PostgREST."""
    if not rows:
        return 0

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/internships?on_conflict=apply_url"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }

    total = 0
    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]
        payload = json.dumps(batch).encode("utf-8")
        req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status not in (200, 201, 204):
                    raise RuntimeError(f"Unexpected Supabase status {resp.status}")
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Supabase upsert failed ({err.code}): {body}") from err
        total += len(batch)

    return total


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch internships from GitHub, verify links, and upsert into Supabase."
    )
    parser.add_argument(
        "--limit-simplify",
        type=int,
        default=60,
        help="Max active SimplifyJobs listings to fetch (newest first; 0 = all).",
    )
    parser.add_argument(
        "--limit-vikash",
        type=int,
        default=0,
        help="Max VikashPR listings to fetch (0 = all).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=12,
        help="Concurrent workers for link verification.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=8,
        help="Per-URL timeout in seconds for verification.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and verify without writing to Supabase.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env()

    print(f"Fetching {SIMPLIFY_REPO}...")
    simplify_raw = http_get_text(SIMPLIFY_JSON_URL, timeout=30)
    simplify_rows = parse_simplify_listings(simplify_raw, limit=args.limit_simplify)
    print(f"  Parsed {len(simplify_rows)} active SimplifyJobs listings.")

    print(f"Fetching {VIKASH_REPO}...")
    vikash_raw = http_get_text(VIKASH_README_URL, timeout=20)
    vikash_rows = parse_vikash_markdown(vikash_raw, limit=args.limit_vikash)
    print(f"  Parsed {len(vikash_rows)} VikashPR listings.")

    combined = deduplicate_listings(simplify_rows + vikash_rows)
    print(f"Verifying {len(combined)} unique URLs ({args.workers} workers, {args.timeout}s timeout)...")
    verified_rows = verify_listings(combined, max_workers=args.workers, timeout=args.timeout)

    verified_count = sum(1 for r in verified_rows if r["verification_status"] == "verified")
    not_verified_count = len(verified_rows) - verified_count
    print(f"  verified={verified_count}, not_verified={not_verified_count}")

    if args.dry_run:
        print("Dry run enabled; skipping Supabase upsert.")
        for sample in verified_rows[:5]:
            print(f"  - [{sample['verification_status']}] {sample['company']} | {sample['role']} | {sample['location']} | {sample['source_repo']}")
        return 0

    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
    supabase_key = (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY")
    )
    if not supabase_url or not supabase_key:
        print(
            "Error: missing NEXT_PUBLIC_SUPABASE_URL / NEXT_PUBLIC_SUPABASE_ANON_KEY (or SUPABASE_SERVICE_ROLE_KEY).",
            file=sys.stderr,
        )
        return 1

    upserted = upsert_to_supabase(verified_rows, supabase_url, supabase_key)
    print(f"Upserted {upserted} rows into Supabase `internships`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

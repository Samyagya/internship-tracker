#!/usr/bin/env python3
"""Fetch, verify, and upsert internship listings into Supabase.

Pulls active internships from:
  - SimplifyJobs/Summer2027-Internships (.github/scripts/listings.json)
  - VikashPR/Global-Internship-List (Readme.md)
  - Sarthzk/internship-tracker (data/listings.json)
  - vishnunandan555/internscan (api/active.json)
  - KSaifStack/SearchTern-Listings (pages/priority.json)
  - Emjumaev/FAANG-2027-Internships-Tracker (README.md)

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
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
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

SARTHZK_REPO = "Sarthzk/internship-tracker"
SARTHZK_JSON_URL = (
    "https://raw.githubusercontent.com/Sarthzk/internship-tracker/"
    "main/data/listings.json"
)

INTERNSCAN_REPO = "vishnunandan555/internscan"
INTERNSCAN_JSON_URL = "https://internscan.vercel.app/api/active.json"

SEARCHTERN_REPO = "KSaifStack/SearchTern-Listings"
SEARCHTERN_JSON_URL = (
    "https://raw.githubusercontent.com/KSaifStack/SearchTern-Listings/"
    "main/pages/priority.json"
)

FAANG_REPO = "Emjumaev/FAANG-2027-Internships-Tracker"
FAANG_README_URL = (
    "https://raw.githubusercontent.com/Emjumaev/FAANG-2027-Internships-Tracker/"
    "main/README.md"
)

SEED_ATS_COMPANIES_PATH = Path(__file__).resolve().parent / "seed_ats_companies.json"
GREENHOUSE_API_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
LEVER_API_URL = "https://api.lever.co/v0/postings/{slug}?mode=json"
ASHBY_API_URL = "https://api.ashbyhq.com/posting-api/job-board/{slug}"

ACCEL_GETRO_COLLECTION_ID = "8672"
ACCEL_GETRO_API_URL = (
    f"https://api.getro.com/api/v2/collections/{ACCEL_GETRO_COLLECTION_ID}/search/jobs"
)
ACCEL_SOURCE_REPO = "jobs.accel.com"

HASJOB_FEED_URL = "https://hasjob.co/feed"
HASJOB_SOURCE_REPO = "hasjob.co"

WAAS_JOBS_URL = "https://www.workatastartup.com/jobs"
WAAS_SOURCE_REPO = "workatastartup.com"

HN_ALGOLIA_SEARCH_URL = (
    "https://hn.algolia.com/api/v1/search_by_date"
    "?tags=story,author_whoishiring&hitsPerPage=10"
)
HN_ALGOLIA_ITEM_URL = "https://hn.algolia.com/api/v1/items/{item_id}"
HN_SOURCE_REPO = "hn-who-is-hiring"

_INDIA_OR_REMOTE_RE = re.compile(
    r"\b(?:india|indian|bengaluru|bangalore|bangaluru|blr|mumbai|bombay|pune|"
    r"gurugram|gurgaon|noida|delhi|ncr|hyderabad|chennai|kolkata|ahmedabad|"
    r"kochi|jaipur|indore|chandigarh|coimbatore|thiruvananthapuram|trivandrum|"
    r"remote|work\s+from\s+home|wfh|distributed|anywhere)\b",
    re.IGNORECASE,
)
_HREF_RE = re.compile(r'href=["\'](https?://[^"\']+)["\']', re.IGNORECASE)

INTERN_TITLE_RE = re.compile(
    r"(?<![a-zA-Z])(?:intern|interns|internship|internships|apprentice|apprenticeship|trainee|trainees)(?![a-zA-Z])",
    re.IGNORECASE,
)

_REMOTE_RE = re.compile(
    r"\b(?:remote|work\s+from\s+home|wfh|distributed|anywhere)\b",
    re.IGNORECASE,
)

_CITY_ALIAS_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Bengaluru", re.compile(r"\b(?:bengaluru|bangalore|bangaluru|blr)\b", re.IGNORECASE)),
    ("Mumbai", re.compile(r"\b(?:mumbai|bombay|navi\s+mumbai|thane|bom)\b", re.IGNORECASE)),
    ("Pune", re.compile(r"\b(?:pune|poona|pnq)\b", re.IGNORECASE)),
    ("Gurugram", re.compile(r"\b(?:gurugram|gurgaon|ggn)\b", re.IGNORECASE)),
    ("Noida", re.compile(r"\b(?:greater\s+noida|noida)\b", re.IGNORECASE)),
    ("Delhi", re.compile(r"\b(?:new\s+delhi|delhi\s+ncr|delhi|ncr)\b", re.IGNORECASE)),
    ("Hyderabad", re.compile(r"\b(?:hyderabad|secunderabad|cyberabad|hyd)\b", re.IGNORECASE)),
    ("Chennai", re.compile(r"\b(?:chennai|madras|maa)\b", re.IGNORECASE)),
    ("Kolkata", re.compile(r"\b(?:kolkata|calcutta|ccu)\b", re.IGNORECASE)),
    ("Ahmedabad", re.compile(r"\b(?:ahmedabad|gandhinagar)\b", re.IGNORECASE)),
    ("Kochi", re.compile(r"\b(?:kochi|cochin|ernakulam)\b", re.IGNORECASE)),
    ("Jaipur", re.compile(r"\bjaipur\b", re.IGNORECASE)),
    ("Indore", re.compile(r"\bindore\b", re.IGNORECASE)),
    ("Chandigarh", re.compile(r"\b(?:chandigarh|mohali|panchkula)\b", re.IGNORECASE)),
    ("Coimbatore", re.compile(r"\bcoimbatore\b", re.IGNORECASE)),
    ("Thiruvananthapuram", re.compile(r"\b(?:thiruvananthapuram|trivandrum)\b", re.IGNORECASE)),
)

_INDIA_STATE_SUFFIX_RE = re.compile(
    r",\s*(?:india|in|karnataka|ka|maharashtra|mh|haryana|hr|uttar\s+pradesh|up|"
    r"delhi|dl|telangana|ts|tg|tamil\s+nadu|tn|west\s+bengal|wb|gujarat|gj|"
    r"kerala|kl|rajasthan|rj|madhya\s+pradesh|mp|punjab|pb|odisha|or|andhra\s+pradesh|ap)\b",
    re.IGNORECASE,
)

STANDARDIZED_DOMAINS = (
    "Engineering / SWE",
    "Data / AI / ML",
    "Security",
    "Hardware",
    "Mechanical / Core",
    "Finance / Quant",
    "Product",
    "Design / UI-UX",
    "Marketing",
    "Sales / BizDev",
    "Operations",
    "HR / Recruiting",
    "Content / Media",
    "Legal",
    "Healthcare / Bio",
    "Consulting",
    "Research",
    "Other",
)

# Exact normalized-category aliases emitted by the upstream feeds.
_CATEGORY_DOMAIN_MAP: dict[str, str] = {
    # SimplifyJobs / Internscan / FAANG / SearchTern
    "software": "Engineering / SWE",
    "software engineering": "Engineering / SWE",
    "swe": "Engineering / SWE",
    "backend": "Engineering / SWE",
    "backend/infra": "Engineering / SWE",
    "frontend": "Engineering / SWE",
    "full stack": "Engineering / SWE",
    "fullstack": "Engineering / SWE",
    "mobile": "Engineering / SWE",
    "qa": "Engineering / SWE",
    "devops": "Engineering / SWE",
    "cloud": "Engineering / SWE",
    "it": "Engineering / SWE",
    "it services": "Engineering / SWE",
    "software engineering & technology": "Engineering / SWE",
    "ai/ml/data": "Data / AI / ML",
    "data/ml/ai": "Data / AI / ML",
    "ai/ml": "Data / AI / ML",
    "data": "Data / AI / ML",
    "data_ml": "Data / AI / ML",
    "data science": "Data / AI / ML",
    "data science, ai & machine learning": "Data / AI / ML",
    "machine learning": "Data / AI / ML",
    "ai": "Data / AI / ML",
    "analytics": "Data / AI / ML",
    "business/analytics": "Data / AI / ML",
    "security": "Security",
    "cybersecurity": "Security",
    "infosec": "Security",
    "hardware": "Hardware",
    "hardware/silicon": "Hardware",
    "hardware/embedded": "Hardware",
    "semiconductor": "Hardware",
    "semiconductor & tech": "Hardware",
    "embedded": "Hardware",
    "robotics": "Hardware",
    "core": "Mechanical / Core",
    "core engineering": "Mechanical / Core",
    "mechanical": "Mechanical / Core",
    "mechanical/core": "Mechanical / Core",
    "engineering (mechanical, electrical, civil, industrial, aerospace)": "Mechanical / Core",
    "quant": "Finance / Quant",
    "finance": "Finance / Quant",
    "finance/quant": "Finance / Quant",
    "accounting": "Finance / Quant",
    "product": "Product",
    "product management": "Product",
    "design": "Design / UI-UX",
    "ui/ux": "Design / UI-UX",
    "ux/ui": "Design / UI-UX",
    "creative": "Design / UI-UX",
    "design, ux/ui & creative": "Design / UI-UX",
    "marketing": "Marketing",
    "marketing/comms": "Marketing",
    "marketing, communications & pr": "Marketing",
    "sales": "Sales / BizDev",
    "sales/business dev": "Sales / BizDev",
    "sales & customer success": "Sales / BizDev",
    "bizdev": "Sales / BizDev",
    "operations": "Operations",
    "supply chain": "Operations",
    "logistics": "Operations",
    "hr": "HR / Recruiting",
    "human resources": "HR / Recruiting",
    "recruiting": "HR / Recruiting",
    "talent acquisition": "HR / Recruiting",
    "content": "Content / Media",
    "media": "Content / Media",
    "content/media": "Content / Media",
    "legal": "Legal",
    "compliance": "Legal",
    "healthcare": "Healthcare / Bio",
    "biotech": "Healthcare / Bio",
    "healthcare, clinical & public health": "Healthcare / Bio",
    "consulting": "Consulting",
    "business analysis, consulting & administration": "Consulting",
    "research": "Research",
}

# Ordered regex rules applied to role titles (most specific first) and then as
# a fallback to raw categories/summaries so ambiguous tags like "other",
# "non_tech", "business", or "Product/Design" resolve accurately.
_ROLE_DOMAIN_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    # HR / Recruiting (must precede Product/Operations so "Talent Acquisition - Product hiring" maps to HR)
    (
        "HR / Recruiting",
        re.compile(
            r"\b(?:human\s+resources|hr|talent\s+acquisition|recruiter|recruiting|"
            r"recruitment|people\s+ops|people\s+operations|people\s+partner|"
            r"employer\s+brand(?:ing)?|l&d|learning\s*(?:&|and)\s*development|"
            r"payroll(?:\s*(?:&|and)\s*hr)?|compensation\s*(?:&|and)\s*benefits|"
            r"university\s+relations|staffing)\b",
            re.IGNORECASE,
        ),
    ),
    # Legal & Compliance (before Finance/Operations so AML, Patent, Tax Law, Counsel resolve cleanly)
    (
        "Legal",
        re.compile(
            r"\b(?:legal|law\s+(?:clerk|intern|fellow|student)|lawyer|attorney|"
            r"counsel|paralegal|patent|trademark|intellectual\s+property|\bip\s+intern\b|"
            r"\bogc\b|general\s+counsel|contracts?\s+(?:intern|analyst|specialist)|"
            r"compliance|regulatory|corporate\s+governance|legal\s+governance|"
            r"privacy\s+(?:intern|analyst|counsel)|"
            r"\baml\s+(?:associate|analyst|intern|compliance|operations|specialist)\b|"
            r"anti[- ]money\s+laundering|kyc\s+(?:intern|analyst)|ethics\s+&\s+compliance|"
            r"public\s+policy|government\s+affairs)\b",
            re.IGNORECASE,
        ),
    ),
    # Security (before Engineering / SWE)
    (
        "Security",
        re.compile(
            r"\b(?:cyber\s*security|infosec|information\s+security|appsec|"
            r"application\s+security|cloud\s+security|network\s+security|"
            r"security\s+(?:engineer|engineering|analyst|research(?:er)?|intern|ops|operations|architect)|"
            r"threat\s+(?:advisor|analyst|intel|intelligence|hunter)|"
            r"pen(?:etration)?\s*test(?:er|ing)?|red\s+team|blue\s+team|soc\s+analyst|"
            r"vulnerability|offensive\s+security|incident\s+response|iam\s+intern|trust\s*&\s*safety)\b",
            re.IGNORECASE,
        ),
    ),
    # Hardware & Silicon (before Design / UI-UX and SWE so "ASIC Design" / "RTL Design" / "PCB" match Hardware)
    (
        "Hardware",
        re.compile(
            r"\b(?:hardware|silicon|semiconductor|asic|fpga|rtl|verilog|systemverilog|"
            r"vlsi|pcb|chip\s+design|circuit|analog\s+(?:design|engineer)|"
            r"rf\s+engineer|board\s+design|validation\s+engineer|verification\s+engineer|"
            r"firmware|embedded(?:\s+(?:software|systems|engineer))?|microcontroller|"
            r"robotics|mechatronics|electrical\s+engineer(?:ing)?|electronics\s+engineer(?:ing)?|"
            r"power\s+electronics|optical\s+engineer|photonics|sensors?|semiconductors|"
            r"design\s+verification|physical\s+design|soc\s+design)\b",
            re.IGNORECASE,
        ),
    ),
    # Mechanical / Core Engineering (before Engineering / SWE and Design)
    (
        "Mechanical / Core",
        re.compile(
            r"\b(?:mechanical|aerospace|aeronautical|automotive|civil\s+engineer(?:ing)?|"
            r"structural\s+engineer(?:ing)?|chemical\s+eng(?:ineer(?:ing)?)?|"
            r"industrial\s+engineer(?:ing)?|manufacturing|process\s+engineer(?:ing)?|"
            r"materials?\s+(?:science|engineer(?:ing)?)|metallurg|thermal\s+engineer|"
            r"hvac|cad\s+(?:design|engineer)?|solidworks|autocad|controls?\s+engineer|"
            r"instrumentation|reliability\s+engineer|quality\s+engineer(?:ing)?|"
            r"environmental\s+engineer|petroleum|mining\s+eng|energy\s+engineer|"
            r"geotechnical|plumbing|fluid\s+dynamics|turbomachinery|core\s+eng(?:ineering)?)\b",
            re.IGNORECASE,
        ),
    ),
    # Healthcare / Bio
    (
        "Healthcare / Bio",
        re.compile(
            r"\b(?:healthcare|health\s*care|medical|clinical|biotech(?:nology)?|"
            r"pharma(?:ceutical|cology)?|bioinformatics|computational\s+biology|"
            r"biomedical|life\s+sciences?|biology|molecular|genomics|proteomics|"
            r"public\s+health|epidemiolog|nursing|nurse|dental|dentistry|physician|"
            r"dietitian|nutrition|wellness|therapist|therapy|mental\s+health|"
            r"wet\s+lab|wetlab|neuroscience|immunology|oncology|cardiology|"
            r"veterinar|biochemistry|microbiology|pathology|radiology)\b",
            re.IGNORECASE,
        ),
    ),
    # Design / UI-UX (after Hardware/Mechanical so ASIC/CAD design don't collide)
    (
        "Design / UI-UX",
        re.compile(
            r"\b(?:ui\s*/\s*ux|ux\s*/\s*ui|\bui\b|\bux\b|user\s+experience|user\s+interface|"
            r"product\s+design(?:er)?|graphic\s+design(?:er)?|visual\s+design(?:er)?|"
            r"brand\s+design(?:er)?|interaction\s+design(?:er)?|motion\s+design(?:er)?|"
            r"industrial\s+design(?:er)?|web\s+design(?:er)?|creative\s+(?:2d|3d|design|intern|director)|"
            r"design\s+systems?|illustrator|animator|3d\s+artist|art\s+director|"
            r"architecture\s+intern|architectural|interior\s+design|fashion\s+design|"
            r"figma|user\s+research(?:er)?|design\s+research(?:er)?)\b",
            re.IGNORECASE,
        ),
    ),
    # Content / Media
    (
        "Content / Media",
        re.compile(
            r"\b(?:content\s+(?:writer|writing|creator|strateg|editor|intern|marketing|ops|operations|production)|"
            r"copywrit(?:er|ing)|technical\s+writ(?:er|ing)|techpub|promo\s+writ(?:er|ing)|"
            r"editorial|editor|journalis[mt]|reporter|media\s+(?:intern|producer|buyer|ops|relations)|"
            r"video\s+(?:editor|producer|production)|audio\s+(?:editor|producer)|"
            r"av\s+producer|podcast|social\s+media|storytell|film|photographer|"
            r"broadcast|communications?\s+intern|script\s*writ|translator|"
            r"(?:content|language|game)\s+localization)\b",
            re.IGNORECASE,
        ),
    ),
    # Finance / Quant
    (
        "Finance / Quant",
        re.compile(
            r"\b(?:quant(?:itative)?|trader|trading|algorithmic\s+trading|"
            r"actuar(?:y|ial)|investment\s+bank(?:ing)?|equity\s+research|"
            r"private\s+equity|venture\s+capital|asset\s+management|wealth\s+management|"
            r"portfolio\s+management|hedge\s+fund|capital\s+markets|fixed\s+income|"
            r"treasury|corporate\s+finance|financial\s+(?:analyst|planning|modeling|intern)|"
            r"finance\s+(?:intern|analyst|apprentice|operations|ops)|apprentice[- ]?finance|"
            r"fp&a|\bcfo\b|audit(?:or|ing)?|\btax\b|income\s+tax|accounting|accountant|"
            r"accounts?\s+(?:receivable|payable)|bookkeep|credit\s+(?:analyst|risk)|"
            r"underwrit(?:er|ing)|risk\s+(?:analyst|management|quant)|investor\s+relations|"
            r"m&a|mergers\s*&\s*acquisitions|valuation|derivatives|pricing\s+analyst|"
            r"banking\s+intern|economics?\s+intern|economist|fintech\s+analyst)\b",
            re.IGNORECASE,
        ),
    ),
    # Product Management (before Data/SWE so "AI Product Manager" matches Product)
    (
        "Product",
        re.compile(
            r"\b(?:product\s+(?:manager|management|owner|intern|specialist|analyst|ops|operations|"
            r"innovation|development|strategy|marketing|lead)|"
            r"\bapm\b|associate\s+product|\bpm\s+intern\b|technical\s+program\s+manager|\btpm\b|"
            r"product\s+co-?op)\b",
            re.IGNORECASE,
        ),
    ),
    # Consulting / Strategy (after Finance/Legal/Product so specific functional interns win)
    (
        "Consulting",
        re.compile(
            r"\b(?:consult(?:ing|ant)|advisory|management\s+consulting|strategy|"
            r"business\s+consulting|transformation\s+delivery|corporate\s+strategy|"
            r"strategic\s+initiatives|deals\s+advisory|management\s+trainee|business\s+analyst)\b",
            re.IGNORECASE,
        ),
    ),
    # Marketing
    (
        "Marketing",
        re.compile(
            r"\b(?:marketing|growth\s+(?:intern|hacker|marketing|analyst|associate)|"
            r"acquisition\s*(?:&|and)\s*growth|business\s+growth|performance\s+marketing|"
            r"digital\s+marketing|brand\s+(?:intern|manager|marketing|strategy)|"
            r"demand\s+gen(?:eration)?|\bseo\b|\bsem\b|public\s+relations|\bpr\s+intern\b|"
            r"campaign|events?\s+(?:intern|marketing|coordinator)|field\s+marketing|"
            r"market\s+research|consumer\s+insights|crm\s+(?:intern|marketing)|lifecycle\s+marketing|"
            r"community\s+(?:manager|marketing|intern)|sponsorships?\s+intern|merchandising)\b",
            re.IGNORECASE,
        ),
    ),
    # Sales / BizDev
    (
        "Sales / BizDev",
        re.compile(
            r"\b(?:sales|inside\s+sales|business\s+development|\bbd\b|biz\s*dev|"
            r"account\s+(?:executive|development|manager|representative)|"
            r"\bsdr\b|\bbdr\b|\badr\b|revenue\s+(?:intern|operations|enablement)|"
            r"partnerships?|alliances?|channel\s+(?:partner|sales)|"
            r"client\s+(?:services?|success|relations?|partner)|"
            r"customer\s+(?:success|experience|support|relations?|care|advocate|solutions?)|"
            r"solutions?\s+(?:consultant|engineer\s+intern|architect\s+intern)|"
            r"pre[- ]?sales|go[- ]to[- ]market|\bgtm\b|commercial\s+intern|enterprise\s+sales)\b",
            re.IGNORECASE,
        ),
    ),
    # Operations
    (
        "Operations",
        re.compile(
            r"\b(?:operations?|ops\s+intern|retail\s+ops|\bops\b|supply\s+chain|logistics|procurement|"
            r"purchasing|sourcing\s+intern|inventory|warehouse|fulfillment|"
            r"distribution|planning\s+(?:intern|analyst)|demand\s+planning|"
            r"reconciliation|project\s+(?:management|manager|coordinator|intern)|"
            r"program\s+(?:management|manager|coordinator|ops|operations)|"
            r"business\s+operations|biz\s*ops|chief\s+of\s+staff|"
            r"admin(?:istrative|istration)?\s+(?:intern|assistant|coordinator|ops)|"
            r"category\s+(?:intern|management|manager)|vendor\s+management|"
            r"fleet|facilities|real\s+estate|workplace|event\s+operations|trust\s+ops|\bhse\b|\behs\b)\b",
            re.IGNORECASE,
        ),
    ),
    # Data / AI / ML
    (
        "Data / AI / ML",
        re.compile(
            r"\b(?:machine\s+learning|\bml\b|\bai\b|artificial\s+intelligence|"
            r"deep\s+learning|data\s+scien(?:ce|tist)|data\s+analy(?:st|tics)|"
            r"data\s+engineer(?:ing)?|data\s+platform|data\s+ops|data\s+intern|"
            r"business\s+intelligence|\bbi\s+(?:analyst|developer|intern)\b|"
            r"analytics\s+intern|\bnlp\b|natural\s+language|computer\s+vision|"
            r"\bllm\b|generative\s+ai|genai|applied\s+scientist|research\s+scientist|"
            r"mlops|decision\s+scien(?:ce|tist)|statistic(?:s|ian)|econometric|"
            r"quantitative\s+research(?:er)?|big\s+data|data\s+visualization)\b",
            re.IGNORECASE,
        ),
    ),
    # Engineering / SWE
    (
        "Engineering / SWE",
        re.compile(
            r"\b(?:software|swe|sde|developer|programmer|backend|back[- ]end|"
            r"frontend|front[- ]end|full[- ]?stack|web\s+dev(?:eloper)?|"
            r"mobile(?:\s+(?:engineer|developer|intern))?|ios\s+(?:engineer|developer|intern)|"
            r"android\s+(?:engineer|developer|intern)|devops|site\s+reliability|\bsre\b|"
            r"platform\s+engineer|infrastructure\s+engineer|cloud\s+engineer|"
            r"systems?\s+engineer|network\s+engineer|database\s+engineer|"
            r"qa\s+(?:engineer|intern|analyst|automation)|quality\s+assurance|\bsdet\b|"
            r"test\s+(?:engineer|automation)|automation\s+engineer|release\s+engineer|"
            r"forward\s+deployed|solutions?\s+engineer|integration\s+engineer|"
            r"computer\s+science|it\s+(?:intern|support|analyst|engineer|services)|"
            r"information\s+technology|cyber\s*physical|application\s+engineer|"
            r"blockchain|web3|game\s+(?:dev|developer|engineer)|graphics\s+engineer|"
            r"compiler|kernel|distributed\s+systems|site\s+engineer|dt\s+intern|engineering\s+intern)\b",
            re.IGNORECASE,
        ),
    ),
    # Research (generic academic/fellowship research)
    (
        "Research",
        re.compile(
            r"\b(?:research(?:er)?|r&d|fellowship|summer\s+fellow|scientist|academic\s+intern|phd\s+intern)\b",
            re.IGNORECASE,
        ),
    ),
)

_COARSE_CATEGORIES = {
    "",
    "other",
    "general",
    "corporate",
    "non_tech",
    "non-tech",
    "nontech",
    "business",
    "other professional",
    "unclassified",
    "n/a",
    "none",
    "unknown",
}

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


def http_post_json(
    url: str,
    payload: dict[str, Any],
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 20,
) -> str:
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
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


def normalize_stipend(raw: Any) -> str | None:
    if raw is None:
        return None
    text = clean_text(str(raw))
    if not text or text.lower() in ("-", "—", "n/a", "none", "null"):
        return None
    return text


def _format_salary(salary_min: Any, salary_max: Any, currency: Any) -> str | None:
    def _num_str(val: Any) -> str | None:
        if val is None or isinstance(val, bool):
            return None
        try:
            num = float(val)
        except (TypeError, ValueError):
            return None
        return str(int(num)) if num.is_integer() else f"{num:.2f}".rstrip("0").rstrip(".")

    low = _num_str(salary_min)
    high = _num_str(salary_max)
    if not low and not high:
        return None
    curr = clean_text(str(currency or "")).upper()
    prefix = f"{curr} " if curr else ""
    if low and high and low != high:
        return f"{prefix}{low}-{high}"
    return f"{prefix}{low or high}"


def _build_listing(
    *,
    company: str,
    role: str,
    domain: str | None,
    location: str,
    stipend: str | None,
    jd_summary: str | None,
    apply_url: str,
    source_repo: str,
    source_type: str = "general",
    posted_at: str | None = None,
) -> dict[str, Any]:
    return {
        "company": company or "Unknown",
        "role": role or "Internship",
        "domain": domain,
        "location": location or "Unspecified",
        "stipend": stipend,
        "jd_summary": jd_summary,
        "apply_url": apply_url.strip(),
        "source_repo": source_repo,
        "source_type": source_type,
        "posted_at": posted_at,
        "status": "open",
    }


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


def _clean_ascii(raw: str | None) -> str:
    if not raw:
        return ""
    text = strip_leading_symbols(raw)
    text = re.sub(r"[^\x20-\x7E]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return NON_TEXT_PREFIX_RE.sub("", text).strip()


def _match_domain_rules(text: str) -> str | None:
    if not text:
        return None
    for domain, pattern in _ROLE_DOMAIN_RULES:
        if pattern.search(text):
            return domain
    return None


def classify_domain(
    raw_category: str | None = None,
    *,
    role: str = "",
    summary: str = "",
    source_default: str = "Other",
    preserve_research: bool = False,
) -> str:
    """Map raw category tags, role titles, and summaries into a standardized domain.

    Priority:
      1. Optional research preservation (for dedicated research internship tables).
      2. Role-title keyword rules (fixes coarse tags like 'other'/'non_tech'/'marketing').
      3. Normalized raw category exact lookup and keyword rules.
      4. Summary keyword rules fallback.
      5. Clean source_default ('Other' by default).
    """
    if preserve_research:
        return "Research"

    cleaned_role = _clean_ascii(role)
    role_match = _match_domain_rules(cleaned_role)
    cleaned_cat = _clean_ascii(raw_category)
    cat_key = cleaned_cat.lower()

    cat_domain: str | None = None
    if cat_key and cat_key not in _COARSE_CATEGORIES:
        cat_domain = _CATEGORY_DOMAIN_MAP.get(cat_key) or _match_domain_rules(cleaned_cat)

    # Generic "Research" in a title should not override a more specific category like "AI/ML".
    if role_match == "Research" and cat_domain and cat_domain != "Research":
        return cat_domain
    if role_match:
        return role_match
    if cat_domain:
        return cat_domain

    cleaned_summary = _clean_ascii(summary)
    summary_match = _match_domain_rules(cleaned_summary)
    if summary_match:
        return summary_match

    # Only trust a non-coarse unknown fallback if it's already standardized.
    return source_default if source_default in STANDARDIZED_DOMAINS else "Other"


def parse_simplify_listings(
    raw_json: str,
    limit: int = 0,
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
        jd_summary = " | ".join(summary_parts) if summary_parts else None
        domain = classify_domain(
            item.get("category"),
            role=role,
            summary=jd_summary or "",
        )
        posted_at = normalize_posted_at(item.get("date_posted")) or normalize_posted_at(
            item.get("date_updated")
        )

        results.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=item["url"].strip(),
                source_repo=source_repo,
                posted_at=posted_at,
            )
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
            role = "Internship Program"
            jd_summary = opportunities or None
            domain = classify_domain(
                industry,
                role=role,
                summary=opportunities,
            )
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

        stipend_val = normalize_stipend(stipend)

        results.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=stipend_val,
                jd_summary=jd_summary,
                apply_url=url,
                source_repo=source_repo,
            )
        )
        if limit > 0 and len(results) >= limit:
            break

    return results


def parse_sarthzk_listings(
    raw_json: str,
    limit: int = 0,
    source_repo: str = SARTHZK_REPO,
) -> list[dict[str, Any]]:
    """Parse open listings from Sarthzk/internship-tracker data/listings.json."""
    items = json.loads(raw_json)
    if not isinstance(items, list):
        return []

    active = [
        item
        for item in items
        if isinstance(item, dict)
        and item.get("status") == "open"
        and not item.get("closed_at")
        and isinstance(item.get("url"), str)
        and is_http_url(item["url"])
    ]
    active.sort(
        key=lambda x: (str(x.get("date_posted") or ""), str(x.get("first_seen") or "")),
        reverse=True,
    )
    if limit > 0:
        active = active[:limit]

    results: list[dict[str, Any]] = []
    for item in active:
        company = clean_text(str(item.get("company") or "")) or "Unknown"
        role = clean_text(str(item.get("title") or "")) or "Internship"
        raw_cat = str(item.get("category") or "").strip().lower()
        location = format_locations(item.get("locations"))
        if location == "Unspecified" and item.get("is_remote") is True:
            location = "Remote"

        enrichment = item.get("enrichment") if isinstance(item.get("enrichment"), dict) else {}
        stipend = normalize_stipend(enrichment.get("stipend"))

        summary_parts: list[str] = []
        term = clean_text(str(enrichment.get("term") or ""))
        if term and term.lower() not in ("unknown", "n/a", "none"):
            summary_parts.append(f"Term: {term.replace('_', ' ')}")
        duration = enrichment.get("duration_months")
        if duration:
            summary_parts.append(f"Duration: {duration} months")
        degree = clean_text(str(enrichment.get("degree") or ""))
        if degree and degree.lower() not in ("n/a", "none", "null"):
            summary_parts.append(f"Degree: {degree}")
        batches = enrichment.get("eligible_batches")
        if isinstance(batches, list):
            clean_batches = [clean_text(str(b)) for b in batches if str(b).strip()]
            if clean_batches:
                summary_parts.append(f"Batches: {', '.join(clean_batches)}")
        skills = enrichment.get("skills")
        if isinstance(skills, list):
            clean_skills = [clean_text(str(s)) for s in skills[:6] if str(s).strip()]
            if clean_skills:
                summary_parts.append(f"Skills: {', '.join(clean_skills)}")
        jd_summary = " | ".join(summary_parts) if summary_parts else None
        domain = classify_domain(
            raw_cat,
            role=role,
            summary=jd_summary or "",
        )
        posted_at = normalize_posted_at(item.get("date_posted")) or normalize_posted_at(
            item.get("first_seen")
        )

        results.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=stipend,
                jd_summary=jd_summary,
                apply_url=item["url"],
                source_repo=source_repo,
                posted_at=posted_at,
            )
        )
    return results


def parse_internscan_listings(
    raw_json: str,
    limit: int = 0,
    source_repo: str = INTERNSCAN_REPO,
) -> list[dict[str, Any]]:
    """Parse active listings from internscan API (active.json or latest.json schema)."""
    payload = json.loads(raw_json)
    if isinstance(payload, list):
        raw_items = payload
    elif isinstance(payload, dict):
        if isinstance(payload.get("jobs"), list):
            raw_items = payload["jobs"]
        else:
            raw_items = [
                *(payload.get("new_jobs") or []),
                *(payload.get("reopened_jobs") or []),
            ]
    else:
        return []

    seen_urls: set[str] = set()
    active: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not isinstance(url, str) or not is_http_url(url):
            continue
        key = url.strip()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        active.append(item)

    active.sort(
        key=lambda x: (str(x.get("posted") or ""), str(x.get("first_seen") or "")),
        reverse=True,
    )
    if limit > 0:
        active = active[:limit]

    results: list[dict[str, Any]] = []
    for item in active:
        company = clean_text(str(item.get("company") or "")) or "Unknown"
        role = clean_text(str(item.get("title") or "")) or "Internship"
        location = format_locations(item.get("locations"))
        if location == "Unspecified" and item.get("city_tag"):
            location = clean_text(str(item.get("city_tag"))) or "Unspecified"

        summary_parts: list[str] = []
        region = clean_text(str(item.get("region") or ""))
        if region:
            summary_parts.append(f"Region: {region}")
        country = clean_text(str(item.get("country") or "")).upper()
        if country:
            summary_parts.append(f"Country: {country}")
        posted = clean_text(str(item.get("posted") or ""))
        if posted:
            summary_parts.append(f"Posted: {posted}")
        jd_summary = " | ".join(summary_parts) if summary_parts else None
        domain = classify_domain(
            item.get("category"),
            role=role,
            summary=jd_summary or "",
        )
        posted_at = normalize_posted_at(item.get("posted")) or normalize_posted_at(
            item.get("first_seen")
        )

        results.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=item["url"],
                source_repo=source_repo,
                posted_at=posted_at,
            )
        )
    return results


def parse_searchtern_listings(
    raw_json: str,
    limit: int = 0,
    source_repo: str = SEARCHTERN_REPO,
) -> list[dict[str, Any]]:
    """Parse active internship listings from SearchTern-Listings pages/priority.json."""
    items = json.loads(raw_json)
    if not isinstance(items, list):
        return []

    active = [
        item
        for item in items
        if isinstance(item, dict)
        and not item.get("closed_at")
        and str(item.get("job_type") or "internship").strip().lower() == "internship"
        and isinstance(item.get("link"), str)
        and is_http_url(item["link"])
    ]
    active.sort(
        key=lambda x: str(x.get("source_posted_at") or x.get("date") or ""),
        reverse=True,
    )
    if limit > 0:
        active = active[:limit]

    results: list[dict[str, Any]] = []
    for item in active:
        company = clean_text(str(item.get("company") or "")) or "Unknown"
        role = clean_text(str(item.get("role") or "")) or "Internship"
        location = clean_text(str(item.get("location") or ""))
        if not location:
            is_remote = str(item.get("is_remote") or "").strip().lower() == "true" or item.get("is_remote") is True
            location = "Remote" if is_remote else "Unspecified"

        stipend = _format_salary(
            item.get("salary_min"),
            item.get("salary_max"),
            item.get("salary_currency"),
        )
        desc = clean_text(str(item.get("description") or ""))
        if len(desc) > 280:
            desc = desc[:277].rstrip() + "..."
        raw_cat = item.get("category") or item.get("career_family")
        domain = classify_domain(
            raw_cat,
            role=role,
            summary=f"{item.get('career_family') or ''} {desc}".strip(),
        )
        posted_at = normalize_posted_at(item.get("source_posted_at")) or normalize_posted_at(
            item.get("date")
        )

        results.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=stipend,
                jd_summary=desc or None,
                apply_url=item["link"],
                source_repo=source_repo,
                posted_at=posted_at,
            )
        )
    return results


def parse_faang_markdown(
    markdown_text: str,
    limit: int = 0,
    source_repo: str = FAANG_REPO,
) -> list[dict[str, Any]]:
    """Parse company tables from Emjumaev/FAANG-2027-Internships-Tracker README.md."""
    current_company = ""
    in_table = False
    parsed_rows: list[tuple[tuple[str, str], dict[str, Any]]] = []
    lines = markdown_text.splitlines()

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("## "):
            in_table = False
            heading = clean_text(stripped[3:].strip())
            current_company = "" if heading.lower() == "how this works" else heading
            continue

        if stripped.startswith("#"):
            in_table = False
            continue

        if not current_company:
            continue

        if not stripped.startswith("|"):
            in_table = False
            continue

        if not in_table:
            if i + 1 < len(lines) and _is_separator_row(lines[i + 1]):
                in_table = True
            continue

        if _is_separator_row(stripped):
            continue

        cells = _split_md_row(stripped)
        if len(cells) < 2:
            continue

        match = MD_LINK_RE.search(cells[0])
        if not match:
            continue
        url = match.group(2).strip()
        if not is_http_url(url):
            continue

        role = clean_text(match.group(1)) or "Internship"
        raw_domain = cells[1] if len(cells) > 1 else ""
        degree = clean_text(cells[2]) if len(cells) > 2 else ""
        location = clean_text(cells[3]) if len(cells) > 3 else ""
        if not location or location in ("—", "-", "N/A"):
            location = "Unspecified"
        posted = clean_text(cells[4]) if len(cells) > 4 else ""
        first_seen = clean_text(cells[5]) if len(cells) > 5 else ""

        summary_parts: list[str] = []
        if degree and degree not in ("—", "-", "N/A"):
            summary_parts.append(f"Degree: {degree}")
        if posted and posted not in ("—", "-", "N/A"):
            summary_parts.append(f"Posted: {posted}")
        jd_summary = " | ".join(summary_parts) if summary_parts else None
        domain = classify_domain(raw_domain, role=role, summary=jd_summary or "")
        posted_at = normalize_posted_at(posted) or normalize_posted_at(first_seen)

        row = _build_listing(
            company=current_company,
            role=role,
            domain=domain,
            location=location,
            stipend=None,
            jd_summary=jd_summary,
            apply_url=url,
            source_repo=source_repo,
            posted_at=posted_at,
        )
        parsed_rows.append(((posted, first_seen), row))

    parsed_rows.sort(key=lambda pair: pair[0], reverse=True)
    if limit > 0:
        parsed_rows = parsed_rows[:limit]
    return [row for _, row in parsed_rows]


def is_internship_role(title: str | None) -> bool:
    """Return True when title explicitly signals an intern/apprentice/trainee role."""
    if not title:
        return False
    return bool(INTERN_TITLE_RE.search(title))


def _normalize_single_city(raw: str) -> list[str]:
    text = clean_text(raw)
    if not text:
        return []
    stripped = re.sub(r"[\(\[].*?[\)\]]", " ", text)
    stripped = _INDIA_STATE_SUFFIX_RE.sub("", stripped)
    stripped = re.sub(r"\s+", " ", stripped).strip(" ,;-/")
    has_remote = bool(_REMOTE_RE.search(text))

    matched: list[str] = []
    for canonical, pattern in _CITY_ALIAS_RULES:
        if pattern.search(stripped):
            matched.append(canonical)

    if matched:
        if has_remote and "Remote" not in matched:
            matched.append("Remote")
        return matched

    if has_remote:
        return ["Remote"]

    return [stripped] if stripped else []


def normalize_city_location(
    raw: Any,
    *,
    is_remote: bool = False,
    default: str = "Unspecified",
) -> str:
    """Normalize messy city/location strings into clean canonical city names."""
    parts: list[str] = []
    if isinstance(raw, list):
        for entry in raw:
            if entry is None:
                continue
            for chunk in re.split(r"\s*[;/|]\s*", str(entry)):
                parts.extend(_normalize_single_city(chunk))
    elif isinstance(raw, str) and raw.strip():
        for chunk in re.split(r"\s*[;/|]\s*", raw):
            parts.extend(_normalize_single_city(chunk))

    if is_remote and "Remote" not in parts:
        parts.append("Remote")

    unique: list[str] = []
    seen: set[str] = set()
    for city in parts:
        key = city.lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(city)

    if not unique:
        return "Remote" if is_remote else default
    if len(unique) == 1:
        return unique[0]
    if len(unique) == 2 and len(", ".join(unique)) <= 48:
        return ", ".join(unique)
    return f"{unique[0]} +{len(unique) - 1} more"


def _normalize_seed_entry(entry: Any) -> dict[str, str] | None:
    if isinstance(entry, str):
        slug = entry.strip()
        if not slug:
            return None
        return {"name": slug.replace("-", " ").title(), "slug": slug, "city": ""}
    if isinstance(entry, dict):
        slug = str(entry.get("slug") or "").strip()
        if not slug:
            return None
        name = clean_text(str(entry.get("name") or slug.replace("-", " ").title()))
        city = clean_text(str(entry.get("city") or entry.get("hq") or ""))
        return {"name": name or slug, "slug": slug, "city": city}
    return None


def load_seed_ats_companies(
    path: Path = SEED_ATS_COMPANIES_PATH,
    limit: int = 0,
) -> dict[str, list[dict[str, str]]]:
    """Load curated ATS board slugs grouped by provider, with optional round-robin cap."""
    providers = ("greenhouse", "lever", "ashby")
    if not path.is_file():
        print(f"Warning: ATS seed file not found at {path}.", file=sys.stderr)
        return {p: [] for p in providers}

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Warning: failed to load ATS seed file {path}: {exc}", file=sys.stderr)
        return {p: [] for p in providers}

    grouped: dict[str, list[dict[str, str]]] = {p: [] for p in providers}
    if isinstance(raw, dict):
        for provider in providers:
            items = raw.get(provider)
            if not isinstance(items, list):
                continue
            seen_slugs: set[str] = set()
            for item in items:
                norm = _normalize_seed_entry(item)
                if not norm or norm["slug"].lower() in seen_slugs:
                    continue
                seen_slugs.add(norm["slug"].lower())
                grouped[provider].append(norm)

    if limit <= 0:
        return grouped

    capped: dict[str, list[dict[str, str]]] = {p: [] for p in providers}
    idx = 0
    selected = 0
    while selected < limit:
        added_any = False
        for provider in providers:
            if selected >= limit:
                break
            entries = grouped[provider]
            if idx < len(entries):
                capped[provider].append(entries[idx])
                selected += 1
                added_any = True
        if not added_any:
            break
        idx += 1
    return capped


def parse_greenhouse_board(
    raw_json: str,
    *,
    company: str,
    slug: str,
    default_city: str = "Unspecified",
) -> list[dict[str, Any]]:
    """Parse internship postings from Greenhouse public boards API."""
    payload = json.loads(raw_json)
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(jobs, list):
        return []

    source_repo = f"https://boards.greenhouse.io/{slug}"
    results: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = clean_text(str(job.get("title") or ""))
        if not is_internship_role(title):
            continue
        apply_url = str(job.get("absolute_url") or "").strip()
        if not is_http_url(apply_url):
            continue

        loc_obj = job.get("location")
        raw_loc = loc_obj.get("name") if isinstance(loc_obj, dict) else loc_obj
        location = normalize_city_location(raw_loc, default=default_city or "Unspecified")

        dept_names: list[str] = []
        depts = job.get("departments")
        if isinstance(depts, list):
            for d in depts:
                if isinstance(d, dict) and d.get("name"):
                    dept_names.append(clean_text(str(d["name"])))

        summary_parts: list[str] = []
        if dept_names:
            summary_parts.append(f"Department: {', '.join(dept_names[:3])}")
        updated_at = clean_text(str(job.get("updated_at") or ""))
        if updated_at:
            summary_parts.append(f"Updated: {updated_at[:10]}")
        jd_summary = " | ".join(summary_parts) if summary_parts else None

        domain = classify_domain(
            dept_names[0] if dept_names else None,
            role=title,
            summary=jd_summary or "",
        )
        posted_at = normalize_posted_at(job.get("first_published")) or normalize_posted_at(
            job.get("updated_at")
        )
        results.append(
            _build_listing(
                company=company,
                role=title,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
    return results


def parse_lever_board(
    raw_json: str,
    *,
    company: str,
    slug: str,
    default_city: str = "Unspecified",
) -> list[dict[str, Any]]:
    """Parse internship postings from Lever public postings API."""
    jobs = json.loads(raw_json)
    if not isinstance(jobs, list):
        return []

    source_repo = f"https://jobs.lever.co/{slug}"
    results: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = clean_text(str(job.get("text") or ""))
        if not is_internship_role(title):
            continue
        apply_url = str(job.get("hostedUrl") or job.get("applyUrl") or "").strip()
        if not is_http_url(apply_url):
            continue

        categories = job.get("categories") if isinstance(job.get("categories"), dict) else {}
        workplace = clean_text(str(job.get("workplaceType") or "")).lower()
        is_remote = workplace == "remote"

        raw_locs: list[str] = []
        if categories.get("location"):
            raw_locs.append(str(categories["location"]))
        all_locs = categories.get("allLocations")
        if isinstance(all_locs, list):
            for loc in all_locs:
                if loc:
                    raw_locs.append(str(loc))
        location = normalize_city_location(
            raw_locs if raw_locs else None,
            is_remote=is_remote,
            default=default_city or "Unspecified",
        )

        team = clean_text(str(categories.get("team") or ""))
        dept = clean_text(str(categories.get("department") or ""))
        commitment = clean_text(str(categories.get("commitment") or ""))
        desc = clean_text(str(job.get("descriptionPlain") or ""))
        if len(desc) > 240:
            desc = desc[:237].rstrip() + "..."

        summary_parts: list[str] = []
        if dept or team:
            summary_parts.append(f"Team: {team or dept}")
        if commitment:
            summary_parts.append(f"Type: {commitment}")
        if desc:
            summary_parts.append(desc)
        jd_summary = " | ".join(summary_parts) if summary_parts else None
        if jd_summary and len(jd_summary) > 360:
            jd_summary = jd_summary[:357].rstrip() + "..."

        domain = classify_domain(
            team or dept or None,
            role=title,
            summary=f"{dept} {team} {desc}".strip(),
        )
        posted_at = normalize_posted_at(job.get("createdAt"))
        results.append(
            _build_listing(
                company=company,
                role=title,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
    return results


def parse_ashby_board(
    raw_json: str,
    *,
    company: str,
    slug: str,
    default_city: str = "Unspecified",
) -> list[dict[str, Any]]:
    """Parse internship postings from Ashby public posting API."""
    payload = json.loads(raw_json)
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(jobs, list):
        return []

    source_repo = f"https://jobs.ashbyhq.com/{slug}"
    results: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if job.get("isListed") is False:
            continue
        title = clean_text(str(job.get("title") or ""))
        if not is_internship_role(title):
            continue
        apply_url = str(job.get("jobUrl") or job.get("applyUrl") or "").strip()
        if not is_http_url(apply_url):
            continue

        raw_locs: list[str] = []
        if job.get("location"):
            raw_locs.append(str(job["location"]))
        secondary = job.get("secondaryLocations")
        if isinstance(secondary, list):
            for entry in secondary:
                if isinstance(entry, dict) and entry.get("location"):
                    raw_locs.append(str(entry["location"]))
                elif isinstance(entry, str) and entry.strip():
                    raw_locs.append(entry)

        workplace = clean_text(str(job.get("workplaceType") or "")).lower()
        is_remote = job.get("isRemote") is True or workplace == "remote"
        location = normalize_city_location(
            raw_locs if raw_locs else None,
            is_remote=is_remote,
            default=default_city or "Unspecified",
        )

        dept = clean_text(str(job.get("department") or ""))
        team = clean_text(str(job.get("team") or ""))
        emp_type = clean_text(str(job.get("employmentType") or ""))
        published = clean_text(str(job.get("publishedAt") or ""))

        summary_parts: list[str] = []
        if team or dept:
            summary_parts.append(f"Team: {team or dept}")
        if emp_type:
            summary_parts.append(f"Type: {emp_type}")
        if published:
            summary_parts.append(f"Published: {published[:10]}")
        jd_summary = " | ".join(summary_parts) if summary_parts else None

        domain = classify_domain(
            team or dept or None,
            role=title,
            summary=f"{dept} {team}".strip(),
        )
        posted_at = normalize_posted_at(job.get("publishedAt"))
        results.append(
            _build_listing(
                company=company,
                role=title,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
    return results


def _format_getro_compensation(job: dict[str, Any]) -> str | None:
    if not job.get("compensation_public"):
        return None
    min_cents = job.get("compensation_amount_min_cents")
    max_cents = job.get("compensation_amount_max_cents")
    low = (min_cents / 100.0) if isinstance(min_cents, (int, float)) else None
    high = (max_cents / 100.0) if isinstance(max_cents, (int, float)) else None
    base = _format_salary(low, high, job.get("compensation_currency"))
    if not base:
        return None
    period = clean_text(str(job.get("compensation_period") or ""))
    return f"{base}/{period}" if period else base


def parse_accel_jobs(
    raw_json: str,
    *,
    limit: int = 0,
    source_repo: str = ACCEL_SOURCE_REPO,
) -> list[dict[str, Any]]:
    """Parse internship listings from Accel's Getro v2 search API response."""
    payload = json.loads(raw_json)
    results_obj = payload.get("results") if isinstance(payload, dict) else None
    jobs = results_obj.get("jobs") if isinstance(results_obj, dict) else None
    if not isinstance(jobs, list):
        return []

    parsed: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = clean_text(str(job.get("title") or ""))
        seniority = clean_text(str(job.get("seniority") or "")).lower()
        if not is_internship_role(title) and seniority != "internship":
            continue
        apply_url = str(job.get("url") or "").strip()
        if not is_http_url(apply_url):
            continue

        org = job.get("organization") if isinstance(job.get("organization"), dict) else {}
        company = clean_text(str(org.get("name") or "")) or "Unknown"

        raw_locs = job.get("locations") if isinstance(job.get("locations"), list) else []
        work_mode = clean_text(str(job.get("work_mode") or "")).lower()
        is_remote = work_mode == "remote"
        location = normalize_city_location(
            raw_locs if raw_locs else None,
            is_remote=is_remote,
            default="India",
        )

        stipend = _format_getro_compensation(job)
        summary_parts: list[str] = ["VC Portfolio: Accel"]
        stage = clean_text(str(org.get("stage") or "")).replace("_", " ").title()
        if stage:
            summary_parts.append(f"Stage: {stage}")
        skills = job.get("skills")
        if isinstance(skills, list):
            clean_skills = [clean_text(str(s)) for s in skills[:6] if str(s).strip()]
            if clean_skills:
                summary_parts.append(f"Skills: {', '.join(clean_skills)}")
        jd_summary = " | ".join(summary_parts)

        domain = classify_domain(
            None,
            role=title,
            summary=" ".join(str(s) for s in (skills or [])[:6]) if isinstance(skills, list) else "",
        )
        posted_at = normalize_posted_at(job.get("created_at"))
        parsed.append(
            _build_listing(
                company=company,
                role=title or "Internship",
                domain=domain,
                location=location,
                stipend=stipend,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
        if limit > 0 and len(parsed) >= limit:
            break
    return parsed


def fetch_accel_jobs(
    *,
    limit: int = 0,
    max_pages: int = 5,
    timeout: int = 20,
) -> list[dict[str, Any]]:
    """Fetch Indian startup internships from Accel's Getro v2 public JSON API."""
    headers = {
        "Origin": "https://jobs.accel.com",
        "Referer": "https://jobs.accel.com/",
    }
    rows: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    filters = {"searchable_locations": ["India"], "seniority": ["internship"]}
    for page in range(max_pages):
        payload = {
            "hitsPerPage": 20,
            "page": page,
            "filters": filters,
        }
        raw = http_post_json(
            ACCEL_GETRO_API_URL,
            payload,
            headers=headers,
            timeout=timeout,
        )
        data = json.loads(raw)
        batch = (data.get("results") or {}).get("jobs") or []
        if not batch:
            break
        for item in parse_accel_jobs(raw):
            key = item["apply_url"].strip()
            if key in seen_urls:
                continue
            seen_urls.add(key)
            rows.append(item)
            if limit > 0 and len(rows) >= limit:
                return rows
        if len(batch) < 20:
            break
    return rows


def parse_hasjob_feed(
    xml_text: str,
    *,
    limit: int = 0,
    source_repo: str = HASJOB_SOURCE_REPO,
) -> list[dict[str, Any]]:
    """Parse startup internship entries from Hasjob's public Atom RSS feed."""
    if not xml_text.strip():
        return []
    root = ET.fromstring(xml_text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall(".//atom:entry", ns)
    if not entries:
        entries = [el for el in root.iter() if el.tag.endswith("entry")]

    parsed: list[dict[str, Any]] = []
    for entry in entries:
        def _child_text(local_name: str) -> str:
            for child in entry:
                if child.tag.split("}")[-1] == local_name:
                    if local_name == "link":
                        href = child.attrib.get("href", "")
                        if href:
                            return href
                    return child.text or ""
            return ""

        title = clean_text(_child_text("title"))
        content_html = _child_text("content")
        summary_html = _child_text("summary")
        raw_desc = content_html or summary_html
        if not is_internship_role(title):
            continue

        entry_id = _child_text("id").strip()
        link_href = _child_text("link").strip()
        apply_url = entry_id if is_http_url(entry_id) else link_href
        if not is_http_url(apply_url):
            continue

        company_m = re.search(
            r"<strong>\s*(?:<a[^>]*>)?([^<]+)(?:</a>)?\s*</strong>",
            raw_desc,
            re.IGNORECASE,
        )
        company = clean_text(company_m.group(1)) if company_m else "Unknown"
        if company == "Unknown":
            parsed_url = urllib.parse.urlparse(apply_url)
            parts = [p for p in parsed_url.path.split("/") if p]
            if parts:
                company = parts[0].split(".")[0].replace("-", " ").title()

        raw_loc = _child_text("location")
        location = normalize_city_location(raw_loc, default="India")
        desc_text = clean_text(raw_desc)
        if len(desc_text) > 260:
            desc_text = desc_text[:257].rstrip() + "..."
        domain = classify_domain(None, role=title, summary=desc_text)
        posted_at = normalize_posted_at(_child_text("published")) or normalize_posted_at(
            _child_text("updated")
        )
        parsed.append(
            _build_listing(
                company=company,
                role=title,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=desc_text or "Startup board: Hasjob",
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
        if limit > 0 and len(parsed) >= limit:
            break
    return parsed


def parse_waas_page(
    html_text: str,
    *,
    limit: int = 0,
    source_repo: str = WAAS_SOURCE_REPO,
) -> list[dict[str, Any]]:
    """Parse internship listings from YC Work at a Startup Inertia data-page JSON."""
    match = re.search(r'data-page="([^"]+)"', html_text)
    if not match:
        return []
    page_data = json.loads(html.unescape(match.group(1)))
    props = page_data.get("props") if isinstance(page_data, dict) else None
    jobs = props.get("jobs") if isinstance(props, dict) else None
    if not isinstance(jobs, list):
        return []

    parsed: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        title = clean_text(str(job.get("title") or ""))
        job_type = clean_text(str(job.get("jobType") or ""))
        if not is_internship_role(title) and not is_internship_role(job_type):
            continue
        raw_apply_url = str(job.get("applyUrl") or "").strip()
        if job.get("id") and (
            not raw_apply_url or "account.ycombinator.com/authenticate" in raw_apply_url
        ):
            apply_url = f"https://www.workatastartup.com/jobs/{job['id']}"
        else:
            apply_url = raw_apply_url
        if not is_http_url(apply_url):
            continue

        company = clean_text(str(job.get("companyName") or "")) or "Unknown"
        raw_loc = str(job.get("location") or "")
        location = normalize_city_location(raw_loc, default="Remote")
        stipend = normalize_stipend(job.get("salary"))

        summary_parts: list[str] = ["YC Work at a Startup"]
        batch = clean_text(str(job.get("companyBatch") or ""))
        if batch:
            summary_parts.append(f"Batch: {batch}")
        one_liner = clean_text(str(job.get("companyOneLiner") or ""))
        if one_liner:
            if len(one_liner) > 180:
                one_liner = one_liner[:177].rstrip() + "..."
            summary_parts.append(one_liner)
        jd_summary = " | ".join(summary_parts)

        domain = classify_domain(
            clean_text(str(job.get("roleType") or "")) or None,
            role=title,
            summary=one_liner,
        )
        posted_at = normalize_posted_at(job.get("companyLastActiveAt"))
        parsed.append(
            _build_listing(
                company=company,
                role=title or "Internship",
                domain=domain,
                location=location,
                stipend=stipend,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
        if limit > 0 and len(parsed) >= limit:
            break
    return parsed


def find_latest_hn_hiring_thread_id(search_json: str) -> str | None:
    """Extract the objectID of the latest 'Ask HN: Who is hiring?' story."""
    payload = json.loads(search_json)
    hits = payload.get("hits") if isinstance(payload, dict) else None
    if not isinstance(hits, list):
        return None
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        title = clean_text(str(hit.get("title") or "")).lower()
        if "who is hiring" in title and "wants to be hired" not in title:
            object_id = str(hit.get("objectID") or "").strip()
            if object_id:
                return object_id
    return None


def _extract_hn_apply_url(raw_html: str, comment_id: str) -> str:
    # Unescape before regex matching because Algolia encodes slashes as &#x2F;.
    unescaped = html.unescape(raw_html or "")
    links = _HREF_RE.findall(unescaped)
    for url in links:
        if not is_http_url(url):
            continue
        host = (urllib.parse.urlparse(url).hostname or "").lower().removeprefix("www.")
        if any(_host_matches(host, blocked) for blocked in BLOCKED_AGGREGATORS):
            continue
        if host in ("news.ycombinator.com", "ycombinator.com"):
            continue
        return url
    return f"https://news.ycombinator.com/item?id={comment_id}"


def parse_hn_hiring_comments(
    item_json: str,
    *,
    limit: int = 0,
    source_repo: str = HN_SOURCE_REPO,
) -> list[dict[str, Any]]:
    """Extract India/Remote + intern comments from an HN 'Who is hiring?' thread."""
    payload = json.loads(item_json)
    if not isinstance(payload, dict):
        return []
    children = payload.get("children")
    if not isinstance(children, list):
        return []

    parsed: list[dict[str, Any]] = []
    for child in children:
        if not isinstance(child, dict):
            continue
        raw_html = str(child.get("text") or "")
        if not raw_html.strip():
            continue
        with_breaks = re.sub(r"<p\s*/?>|<br\s*/?>", "\n", raw_html, flags=re.IGNORECASE)
        plain = html.unescape(HTML_TAG_RE.sub("", with_breaks))
        plain = re.sub(r"\r\n?", "\n", plain).strip()
        if not plain:
            continue
        if not is_internship_role(plain) or not _INDIA_OR_REMOTE_RE.search(plain):
            continue

        lines = [line.strip() for line in plain.splitlines() if line.strip()]
        header = lines[0] if lines else plain[:120]
        parts = [clean_text(p) for p in header.split("|") if clean_text(p)]
        company = (parts[0] if parts else clean_text(header))[:80] or "HN Startup"

        role = "Internship"
        for segment in parts[1:]:
            if is_internship_role(segment):
                role = segment[:120]
                break
        if role == "Internship" and len(parts) > 1:
            role = f"{parts[1][:100]} (Intern)"

        matched_cities: list[str] = []
        for canonical, pattern in _CITY_ALIAS_RULES:
            if pattern.search(header):
                matched_cities.append(canonical)
        if not matched_cities and re.search(r"\bindia\b", header, re.IGNORECASE):
            matched_cities.append("India")
        if _REMOTE_RE.search(header) and "Remote" not in matched_cities:
            matched_cities.append("Remote")
        location = (
            normalize_city_location(matched_cities, default="Remote")
            if matched_cities
            else "Remote"
        )
        comment_id = str(child.get("id") or "").strip()
        apply_url = _extract_hn_apply_url(raw_html, comment_id)
        if not is_http_url(apply_url):
            continue

        summary = clean_text(" ".join(lines[1:])) if len(lines) > 1 else clean_text(plain)
        if len(summary) > 260:
            summary = summary[:257].rstrip() + "..."
        jd_summary = f"HN Who is Hiring | {summary}" if summary else "HN Who is Hiring"

        domain = classify_domain(None, role=role, summary=plain[:400])
        posted_at = normalize_posted_at(child.get("created_at"))
        parsed.append(
            _build_listing(
                company=company,
                role=role,
                domain=domain,
                location=location,
                stipend=None,
                jd_summary=jd_summary,
                apply_url=apply_url,
                source_repo=source_repo,
                source_type="startup",
                posted_at=posted_at,
            )
        )
        if limit > 0 and len(parsed) >= limit:
            break
    return parsed


def fetch_hn_who_is_hiring(*, limit: int = 0, timeout: int = 20) -> list[dict[str, Any]]:
    """Fetch the latest HN 'Who is hiring?' thread via Algolia API and parse intern posts."""
    search_raw = http_get_text(HN_ALGOLIA_SEARCH_URL, timeout=timeout)
    thread_id = find_latest_hn_hiring_thread_id(search_raw)
    if not thread_id:
        return []
    item_raw = http_get_text(HN_ALGOLIA_ITEM_URL.format(item_id=thread_id), timeout=timeout)
    return parse_hn_hiring_comments(item_raw, limit=limit)


def _fetch_ats_boards(
    provider: str,
    companies: list[dict[str, str]],
    url_template: str,
    parser_fn: Any,
    *,
    timeout: int = 12,
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    if not companies:
        return []

    def _one(entry: dict[str, str]) -> list[dict[str, Any]]:
        slug = entry["slug"]
        company = entry.get("name") or slug
        default_city = entry.get("city") or "Unspecified"
        url = url_template.format(slug=urllib.parse.quote(slug, safe="-_"))
        try:
            raw = http_get_text(url, timeout=timeout)
            return parser_fn(raw, company=company, slug=slug, default_city=default_city)
        except urllib.error.HTTPError as exc:
            exc.close()
            print(
                f"  Warning: {provider}/{slug} returned HTTP {exc.code}; skipping.",
                file=sys.stderr,
            )
            return []
        except Exception as exc:
            print(
                f"  Warning: failed to fetch {provider}/{slug}: {exc}",
                file=sys.stderr,
            )
            return []

    rows: list[dict[str, Any]] = []
    workers = max(1, min(max_workers, len(companies)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for batch in pool.map(_one, companies):
            rows.extend(batch)
    return rows


def fetch_greenhouse_boards(
    companies: list[dict[str, str]],
    *,
    timeout: int = 12,
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    """Fetch internship roles from public Greenhouse job boards."""
    return _fetch_ats_boards(
        "greenhouse",
        companies,
        GREENHOUSE_API_URL,
        parse_greenhouse_board,
        timeout=timeout,
        max_workers=max_workers,
    )


def fetch_lever_boards(
    companies: list[dict[str, str]],
    *,
    timeout: int = 12,
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    """Fetch internship roles from public Lever job boards."""
    return _fetch_ats_boards(
        "lever",
        companies,
        LEVER_API_URL,
        parse_lever_board,
        timeout=timeout,
        max_workers=max_workers,
    )


def fetch_ashby_boards(
    companies: list[dict[str, str]],
    *,
    timeout: int = 12,
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    """Fetch internship roles from public Ashby job boards."""
    return _fetch_ats_boards(
        "ashby",
        companies,
        ASHBY_API_URL,
        parse_ashby_board,
        timeout=timeout,
        max_workers=max_workers,
    )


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
    """Drop duplicate apply_url rows (keeping the first, filling missing posted_at and startup tag)."""
    by_url: dict[str, dict[str, Any]] = {}
    unique: list[dict[str, Any]] = []
    for item in listings:
        key = item["apply_url"].strip()
        existing = by_url.get(key)
        if existing is not None:
            if not existing.get("posted_at") and item.get("posted_at"):
                existing["posted_at"] = item["posted_at"]
            if existing.get("source_type") != "startup" and item.get("source_type") == "startup":
                existing["source_type"] = "startup"
            continue
        copy = dict(item)
        by_url[key] = copy
        unique.append(copy)
    return unique


def _parse_iso_timestamp(raw: Any) -> datetime | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_posted_at(raw: Any) -> str | None:
    """Normalize a source posting date (epoch s/ms or ISO string) to UTC ISO-8601."""
    if raw is None or isinstance(raw, bool):
        return None

    dt: datetime | None = None
    if isinstance(raw, (int, float)):
        ts = float(raw)
        if ts <= 0:
            return None
        # Lever emits epoch milliseconds; SimplifyJobs emits epoch seconds.
        if ts >= 1e11:
            ts /= 1000.0
        try:
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    elif isinstance(raw, str):
        text = clean_text(raw)
        if not text or text.lower() in ("-", "—", "n/a", "none", "null", "unknown"):
            return None
        if re.fullmatch(r"\d+(?:\.\d+)?", text):
            try:
                return normalize_posted_at(float(text))
            except ValueError:
                return None
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            try:
                dt = datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                return None
        else:
            dt = _parse_iso_timestamp(text)
    else:
        return None

    if dt is None:
        return None

    max_allowed = datetime.now(timezone.utc) + timedelta(days=7)
    if dt.year < 2000 or dt > max_allowed:
        return None

    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def fetch_verification_cache(
    supabase_url: str,
    supabase_key: str,
    page_size: int = 1000,
    timeout: int = 20,
) -> dict[str, dict[str, Any]]:
    """Fetch (apply_url, verification_status, created_at) from Supabase in paginated batches."""
    clean_url = _normalize_supabase_url(supabase_url)
    clean_key = _normalize_supabase_key(supabase_key)
    if not clean_url or not clean_key:
        return {}

    headers = {
        "apikey": clean_key,
        "Authorization": f"Bearer {clean_key}",
        "Accept": "application/json",
    }

    cache: dict[str, dict[str, Any]] = {}
    offset = 0
    while True:
        query = urllib.parse.urlencode(
            {
                "select": "apply_url,verification_status,created_at",
                "order": "apply_url.asc",
                "limit": str(page_size),
                "offset": str(offset),
            }
        )
        endpoint = f"{clean_url}/rest/v1/internships?{query}"
        req = urllib.request.Request(endpoint, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status not in (200, 206):
                    raise RuntimeError(f"Unexpected Supabase status {resp.status}")
                body = resp.read().decode("utf-8", errors="replace")
            rows = json.loads(body)
        except Exception as exc:
            print(
                f"Warning: failed to read verification cache from Supabase ({exc}); falling back to full verification.",
                file=sys.stderr,
            )
            return {}

        if not isinstance(rows, list):
            print(
                "Warning: unexpected verification cache payload from Supabase; falling back to full verification.",
                file=sys.stderr,
            )
            return {}

        for row in rows:
            if not isinstance(row, dict):
                continue
            apply_url = row.get("apply_url")
            if isinstance(apply_url, str) and apply_url.strip():
                cache[apply_url.strip()] = {
                    "verification_status": row.get("verification_status"),
                    "created_at": row.get("created_at"),
                }

        if len(rows) < page_size:
            break
        offset += len(rows)

    return cache


def fetch_dismissed_urls(
    supabase_url: str,
    supabase_key: str,
    page_size: int = 1000,
    timeout: int = 20,
) -> set[str]:
    """Fetch dismissed apply_url values from Supabase in paginated batches."""
    clean_url = _normalize_supabase_url(supabase_url)
    clean_key = _normalize_supabase_key(supabase_key)
    if not clean_url or not clean_key:
        return set()

    headers = {
        "apikey": clean_key,
        "Authorization": f"Bearer {clean_key}",
        "Accept": "application/json",
    }

    dismissed: set[str] = set()
    offset = 0
    while True:
        query = urllib.parse.urlencode(
            {
                "select": "apply_url",
                "order": "apply_url.asc",
                "limit": str(page_size),
                "offset": str(offset),
            }
        )
        endpoint = f"{clean_url}/rest/v1/dismissed_internships?{query}"
        req = urllib.request.Request(endpoint, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status not in (200, 206):
                    raise RuntimeError(f"Unexpected Supabase status {resp.status}")
                body = resp.read().decode("utf-8", errors="replace")
            rows = json.loads(body)
        except Exception as exc:
            print(
                f"Warning: failed to read dismissed_internships from Supabase ({exc}); proceeding without dismissal filtering.",
                file=sys.stderr,
            )
            return set()

        if not isinstance(rows, list):
            print(
                "Warning: unexpected dismissed_internships payload from Supabase; proceeding without dismissal filtering.",
                file=sys.stderr,
            )
            return set()

        for row in rows:
            if not isinstance(row, dict):
                continue
            apply_url = row.get("apply_url")
            if isinstance(apply_url, str) and apply_url.strip():
                dismissed.add(apply_url.strip())

        if len(rows) < page_size:
            break
        offset += len(rows)

    return dismissed


def filter_dismissed_listings(
    listings: list[dict[str, Any]],
    dismissed_urls: set[str],
) -> tuple[list[dict[str, Any]], int]:
    """Filter out listings whose normalized apply_url is in dismissed_urls."""
    if not listings or not dismissed_urls:
        return list(listings), 0

    kept: list[dict[str, Any]] = []
    skipped = 0
    for item in listings:
        key = str(item.get("apply_url") or "").strip()
        if key in dismissed_urls:
            skipped += 1
            continue
        kept.append(item)

    return kept, skipped


def split_cached_listings(
    listings: list[dict[str, Any]],
    cache: dict[str, dict[str, Any]],
    ttl_hours: float = 48,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split listings into fresh verified cache hits and rows needing HTTP verification."""
    if not listings or not cache or ttl_hours <= 0:
        return [], list(listings)

    current_time = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    cutoff = current_time - timedelta(hours=ttl_hours)

    cached_verified: list[dict[str, Any]] = []
    to_verify: list[dict[str, Any]] = []

    for item in listings:
        key = item["apply_url"].strip()
        entry = cache.get(key)
        if (
            entry
            and entry.get("verification_status") == "verified"
            and (ts := _parse_iso_timestamp(entry.get("created_at"))) is not None
            and ts >= cutoff
        ):
            cached_verified.append({**item, "verification_status": "verified"})
        else:
            to_verify.append(item)

    return cached_verified, to_verify


def _normalize_supabase_url(raw: str) -> str:
    url = raw.strip().rstrip("/")
    if url.endswith("/rest/v1"):
        url = url[: -len("/rest/v1")].rstrip("/")
    return url


def _normalize_supabase_key(raw: str) -> str:
    return raw.strip().strip('"').strip("'")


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

    clean_url = _normalize_supabase_url(supabase_url)
    clean_key = _normalize_supabase_key(supabase_key)
    endpoint = f"{clean_url}/rest/v1/internships?on_conflict=apply_url"
    headers = {
        "apikey": clean_key,
        "Authorization": f"Bearer {clean_key}",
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
        default=0,
        help="Max active SimplifyJobs listings to fetch (newest first; 0 = all).",
    )
    parser.add_argument(
        "--limit-vikash",
        type=int,
        default=0,
        help="Max VikashPR listings to fetch (0 = all).",
    )
    parser.add_argument(
        "--limit-sarthzk",
        type=int,
        default=0,
        help="Max Sarthzk/internship-tracker listings to fetch (0 = all).",
    )
    parser.add_argument(
        "--limit-internscan",
        type=int,
        default=0,
        help="Max internscan active listings to fetch (newest first; 0 = all).",
    )
    parser.add_argument(
        "--limit-searchtern",
        type=int,
        default=0,
        help="Max SearchTern-Listings priority listings to fetch (0 = all).",
    )
    parser.add_argument(
        "--limit-faang",
        type=int,
        default=0,
        help="Max FAANG-2027-Internships-Tracker listings to fetch (newest first; 0 = all).",
    )
    parser.add_argument(
        "--limit-ats",
        type=int,
        default=0,
        help="Max total ATS seed companies to query across Greenhouse/Lever/Ashby (round-robin; 0 = all).",
    )
    parser.add_argument(
        "--skip-ats",
        action="store_true",
        help="Skip fetching from curated Greenhouse/Lever/Ashby ATS seed boards.",
    )
    parser.add_argument(
        "--limit-startups",
        type=int,
        default=0,
        help="Max listings to keep per startup board source (Accel, Hasjob, WAAS, HN; 0 = all).",
    )
    parser.add_argument(
        "--skip-startups",
        action="store_true",
        help="Skip fetching from VC/startup boards and HN Who is Hiring.",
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
        "--verify-ttl-hours",
        type=float,
        default=48,
        help="Skip HTTP re-verification for verified URLs newer than this many hours (default: 48).",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable Supabase verification cache and re-verify all URLs.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and verify without writing to Supabase.",
    )
    return parser.parse_args(argv)


def _fetch_source(
    repo_name: str,
    url: str,
    parser_fn: Any,
    limit: int,
    timeout: int = 30,
) -> list[dict[str, Any]]:
    print(f"Fetching {repo_name}...")
    try:
        raw = http_get_text(url, timeout=timeout)
        rows = parser_fn(raw, limit=limit)
        print(f"  Parsed {len(rows)} {repo_name} listings.")
        return rows
    except Exception as exc:
        print(f"  Warning: failed to fetch {repo_name}: {exc}", file=sys.stderr)
        return []


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_env()

    supabase_url = (
        _normalize_supabase_url(os.environ.get("SUPABASE_URL") or "")
        or _normalize_supabase_url(os.environ.get("NEXT_PUBLIC_SUPABASE_URL") or "")
    )
    supabase_key = (
        _normalize_supabase_key(os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "")
        or _normalize_supabase_key(os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY") or "")
    )
    if not args.dry_run and (not supabase_url or not supabase_key):
        print(
            "Error: missing NEXT_PUBLIC_SUPABASE_URL / NEXT_PUBLIC_SUPABASE_ANON_KEY (or SUPABASE_SERVICE_ROLE_KEY).",
            file=sys.stderr,
        )
        return 1

    sources = [
        (SIMPLIFY_REPO, SIMPLIFY_JSON_URL, parse_simplify_listings, args.limit_simplify, 30),
        (VIKASH_REPO, VIKASH_README_URL, parse_vikash_markdown, args.limit_vikash, 20),
        (SARTHZK_REPO, SARTHZK_JSON_URL, parse_sarthzk_listings, args.limit_sarthzk, 30),
        (INTERNSCAN_REPO, INTERNSCAN_JSON_URL, parse_internscan_listings, args.limit_internscan, 30),
        (SEARCHTERN_REPO, SEARCHTERN_JSON_URL, parse_searchtern_listings, args.limit_searchtern, 30),
        (FAANG_REPO, FAANG_README_URL, parse_faang_markdown, args.limit_faang, 30),
    ]

    all_rows: list[dict[str, Any]] = []
    for repo_name, url, parser_fn, limit, fetch_timeout in sources:
        all_rows.extend(_fetch_source(repo_name, url, parser_fn, limit, timeout=fetch_timeout))

    if args.skip_ats:
        print("Skipping ATS seed boards (--skip-ats).")
    else:
        ats_seed = load_seed_ats_companies(limit=args.limit_ats)
        ats_fetchers = (
            ("Greenhouse", ats_seed.get("greenhouse", []), fetch_greenhouse_boards),
            ("Lever", ats_seed.get("lever", []), fetch_lever_boards),
            ("Ashby", ats_seed.get("ashby", []), fetch_ashby_boards),
        )
        for label, entries, fetcher_fn in ats_fetchers:
            if not entries:
                continue
            print(f"Fetching {len(entries)} {label} ATS boards...")
            ats_rows = fetcher_fn(entries, timeout=12, max_workers=args.workers)
            print(f"  Parsed {len(ats_rows)} {label} internship listings.")
            all_rows.extend(ats_rows)

    if args.skip_startups:
        print("Skipping startup board sources (--skip-startups).")
    else:
        startup_fetchers = (
            (ACCEL_SOURCE_REPO, lambda: fetch_accel_jobs(limit=args.limit_startups)),
            (
                HASJOB_SOURCE_REPO,
                lambda: parse_hasjob_feed(
                    http_get_text(HASJOB_FEED_URL, timeout=20),
                    limit=args.limit_startups,
                ),
            ),
            (
                WAAS_SOURCE_REPO,
                lambda: parse_waas_page(
                    http_get_text(WAAS_JOBS_URL, timeout=20),
                    limit=args.limit_startups,
                ),
            ),
            (HN_SOURCE_REPO, lambda: fetch_hn_who_is_hiring(limit=args.limit_startups)),
        )
        for label, fetcher in startup_fetchers:
            print(f"Fetching {label}...")
            try:
                startup_rows = fetcher()
                print(f"  Parsed {len(startup_rows)} {label} startup internship listings.")
                all_rows.extend(startup_rows)
            except Exception as exc:
                print(f"  Warning: failed to fetch {label}: {exc}", file=sys.stderr)

    combined = deduplicate_listings(all_rows)
    dismissed_urls: set[str] = set()
    if combined and supabase_url and supabase_key:
        dismissed_urls = fetch_dismissed_urls(supabase_url, supabase_key)
        print(f"Loaded {len(dismissed_urls)} dismissed URLs from Supabase.")

    combined, dismissed_skipped = filter_dismissed_listings(combined, dismissed_urls)
    print(f"Filtered dismissed listings: dismissed_skipped={dismissed_skipped}")

    cache: dict[str, dict[str, Any]] = {}
    if args.no_cache:
        print("Verification cache disabled (--no-cache).")
    elif combined and supabase_url and supabase_key:
        cache = fetch_verification_cache(supabase_url, supabase_key)
        print(f"Loaded {len(cache)} cached verification records from Supabase.")

    cached_rows, to_verify = split_cached_listings(combined, cache, ttl_hours=args.verify_ttl_hours)
    print(
        f"Verifying {len(to_verify)} of {len(combined)} unique URLs "
        f"(dismissed_skipped={dismissed_skipped}, cache_hits={len(cached_rows)}, "
        f"ttl={args.verify_ttl_hours}h, {args.workers} workers, {args.timeout}s timeout)..."
    )
    checked_rows = (
        verify_listings(to_verify, max_workers=args.workers, timeout=args.timeout)
        if to_verify
        else []
    )
    verified_rows = cached_rows + checked_rows

    verified_count = sum(1 for r in verified_rows if r["verification_status"] == "verified")
    not_verified_count = len(verified_rows) - verified_count
    print(
        f"  dismissed_skipped={dismissed_skipped}, cache_hits={len(cached_rows)}, "
        f"verified_checked={len(checked_rows)}, verified={verified_count}, "
        f"not_verified={not_verified_count}"
    )

    if args.dry_run:
        print("Dry run enabled; skipping Supabase upsert.")
        for sample in verified_rows[:5]:
            print(f"  - [{sample['verification_status']}] {sample['company']} | {sample['role']} | {sample['location']} | {sample['source_repo']}")
        return 0

    upserted = upsert_to_supabase(verified_rows, supabase_url, supabase_key)
    print(f"Upserted {upserted} rows into Supabase `internships`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

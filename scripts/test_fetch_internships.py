"""Unit tests for scripts/fetch_internships.py (stdlib unittest)."""

from __future__ import annotations

import json
import os
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from scripts import fetch_internships as fi


class _FakeResponse:
    def __init__(self, status: int, url: str, body: str = "") -> None:
        self.status = status
        self._url = url
        self._body = body

    def geturl(self) -> str:
        return self._url

    def getcode(self) -> int:
        return self.status

    def read(self) -> bytes:
        return self._body.encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class FetchInternshipsTests(unittest.TestCase):
    def test_parse_simplify_listings_filters_sorts_and_formats(self) -> None:
        payload = json.dumps(
            [
                {
                    "company_name": "InactiveCo",
                    "title": "Old Intern",
                    "active": False,
                    "is_visible": True,
                    "date_posted": 200,
                    "url": "https://boards.greenhouse.io/inactive/jobs/1",
                },
                {
                    "company_name": "OlderCo",
                    "title": "SWE Intern",
                    "category": "Software",
                    "active": True,
                    "is_visible": True,
                    "date_posted": 100,
                    "url": "https://jobs.lever.co/older/1",
                    "locations": ["Remote"],
                    "terms": ["Summer 2027"],
                    "sponsorship": "Other",
                    "degrees": ["Bachelor's"],
                },
                {
                    "company_name": "NewerCo",
                    "title": "ML Intern",
                    "category": "AI/ML/Data",
                    "active": True,
                    "is_visible": True,
                    "date_posted": 300,
                    "url": "https://jobs.ashbyhq.com/newer/2",
                    "locations": ["NYC", "SF", "Austin"],
                    "terms": ["Summer 2027"],
                    "sponsorship": "Does Not Offer Sponsorship",
                    "degrees": [],
                },
                {
                    "company_name": "NoLink",
                    "title": "Broken",
                    "active": True,
                    "is_visible": True,
                    "url": "not-a-url",
                },
            ]
        )
        rows = fi.parse_simplify_listings(payload, limit=10)
        self.assertEqual([r["company"] for r in rows], ["NewerCo", "OlderCo"])
        self.assertEqual(rows[0]["location"], "NYC +2 more")
        self.assertEqual(rows[0]["domain"], "Data / AI / ML")
        self.assertIn("Sponsorship: Does Not Offer Sponsorship", rows[0]["jd_summary"])
        self.assertEqual(rows[1]["location"], "Remote")
        self.assertEqual(rows[1]["domain"], "Engineering / SWE")
        self.assertIsNone(rows[1]["stipend"])
        self.assertIsNone(rows[0]["posted_at"])

    def test_normalize_posted_at_and_source_dates(self) -> None:
        self.assertEqual(
            fi.normalize_posted_at(1767052800),
            "2025-12-30T00:00:00Z",
        )
        self.assertEqual(
            fi.normalize_posted_at(1767052800000),
            "2025-12-30T00:00:00Z",
        )
        self.assertEqual(
            fi.normalize_posted_at("2026-12-20"),
            "2026-12-20T00:00:00Z",
        )
        self.assertEqual(
            fi.normalize_posted_at("2026-12-30T14:39:16-05:00"),
            "2026-12-30T19:39:16Z",
        )
        self.assertIsNone(fi.normalize_posted_at(None))
        self.assertIsNone(fi.normalize_posted_at("—"))
        self.assertIsNone(fi.normalize_posted_at(100))
        self.assertIsNone(fi.normalize_posted_at("not-a-date"))

        # Greenhouse prefers first_published over updated_at
        gh = fi.parse_greenhouse_board(
            json.dumps(
                {
                    "jobs": [
                        {
                            "title": "Software Engineer Intern",
                            "absolute_url": "https://boards.greenhouse.io/acme/jobs/9",
                            "location": {"name": "Bengaluru"},
                            "first_published": "2026-09-18T13:27:51-04:00",
                            "updated_at": "2026-12-28T10:00:00Z",
                        }
                    ]
                }
            ),
            company="Acme",
            slug="acme",
        )
        self.assertEqual(gh[0]["posted_at"], "2026-09-18T17:27:51Z")

        # Lever uses createdAt epoch ms
        lv = fi.parse_lever_board(
            json.dumps(
                [
                    {
                        "text": "Data Science Intern",
                        "hostedUrl": "https://jobs.lever.co/acme/9",
                        "categories": {"location": "Pune"},
                        "createdAt": 1767052800000,
                    }
                ]
            ),
            company="Acme",
            slug="acme",
        )
        self.assertEqual(lv[0]["posted_at"], "2025-12-30T00:00:00Z")

        # SimplifyJobs uses date_posted epoch s
        simp = fi.parse_simplify_listings(
            json.dumps(
                [
                    {
                        "company_name": "SimpCo",
                        "title": "SWE Intern",
                        "active": True,
                        "is_visible": True,
                        "date_posted": 1767052800,
                        "url": "https://boards.greenhouse.io/simp/jobs/1",
                    }
                ]
            )
        )
        self.assertEqual(simp[0]["posted_at"], "2025-12-30T00:00:00Z")

        # Deduplicate preserves non-null posted_at from duplicate row
        deduped = fi.deduplicate_listings(
            [
                {"apply_url": "https://a.com/1", "company": "First", "posted_at": None},
                {"apply_url": "https://a.com/1", "company": "Second", "posted_at": "2026-12-20T00:00:00Z"},
            ]
        )
        self.assertEqual(deduped[0]["company"], "First")
        self.assertEqual(deduped[0]["posted_at"], "2026-12-20T00:00:00Z")

    def test_parse_vikash_markdown_corporate_and_research(self) -> None:
        md = """
## 🏢 Corporate Internships

| Company | Industry | Stipend | Key Opportunities |
| :--- | :--- | :--- | :--- |
| **TCS** | IT Services | ₹12k | Off-Campus |
| **Google India** [<kbd>🔗</kbd>](https://careers.google.com/students/) | 💻 IT Services | ₹30k - ₹60k+ | SWE, Data Science |

## 🔬 Research Internships

### 🇮🇳 India

| Program/Institution | Key Fields | Eligibility Notes | Stipend | Deadline | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **IISc SRFP** [<kbd>🔗</kbd>](https://www.iisc.ac.in/srfp) | Engineering, Science | 3rd Year UG | ₹10,000/month | Mar 1 | Top program |
"""
        rows = fi.parse_vikash_markdown(md)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["company"], "Google India")
        self.assertEqual(rows[0]["domain"], "Engineering / SWE")
        self.assertEqual(rows[0]["location"], "India")
        self.assertEqual(rows[0]["stipend"], "₹30k - ₹60k+")
        self.assertEqual(rows[1]["company"], "IISc SRFP")
        self.assertEqual(rows[1]["domain"], "Research")
        self.assertEqual(rows[1]["location"], "India")
        self.assertIn("Deadline: Mar 1", rows[1]["jd_summary"])

    def test_is_valid_career_or_ats_url(self) -> None:
        self.assertTrue(fi.is_valid_career_or_ats_url("https://boards.greenhouse.io/stripe/jobs/123"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://jobs.lever.co/openai/abc"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://jobs.ashbyhq.com/linear/xyz"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://acme.wd5.myworkdayjobs.com/en-US/careers"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://careers.google.com/students/"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://stripe.com/jobs/listing/backend/123"))
        self.assertTrue(fi.is_valid_career_or_ats_url("https://www.iisc.ac.in/srfp"))

        self.assertFalse(fi.is_valid_career_or_ats_url("https://www.linkedin.com/jobs/view/123"))
        self.assertFalse(fi.is_valid_career_or_ats_url("https://bit.ly/something"))
        self.assertFalse(fi.is_valid_career_or_ats_url("https://simplify.jobs/c/Acme"))
        self.assertFalse(fi.is_valid_career_or_ats_url("https://example.com/about"))

    def test_normalize_domain_strips_non_ascii(self) -> None:
        self.assertEqual(fi.normalize_domain("칩 Semiconductor & Tech"), "Semiconductor & Tech")
        self.assertEqual(fi.normalize_domain("💻 IT Services & Consulting"), "IT Services & Consulting")
        self.assertEqual(fi.normalize_domain("💻", default="Corporate"), "Corporate")

    def test_deduplicate_listings(self) -> None:
        items = [
            {"apply_url": "https://a.com/jobs/1", "company": "First"},
            {"apply_url": "https://a.com/jobs/1", "company": "Second"},
            {"apply_url": "https://b.com/jobs/2", "company": "Third"},
        ]
        deduped = fi.deduplicate_listings(items)
        self.assertEqual([d["company"] for d in deduped], ["First", "Third"])

    def test_verify_url_head_fallback_and_statuses(self) -> None:
        calls: list[str] = []

        def fake_urlopen(req, timeout=8):  # noqa: ARG001
            calls.append(req.get_method())
            if req.get_method() == "HEAD":
                raise urllib.error.HTTPError(req.full_url, 405, "Method Not Allowed", {}, None)
            return _FakeResponse(200, "https://boards.greenhouse.io/acme/jobs/1")

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            self.assertEqual(fi.verify_url("https://acme.com/apply", "Acme"), "verified")
        self.assertEqual(calls, ["HEAD", "GET"])

        with patch("urllib.request.urlopen", return_value=_FakeResponse(200, "https://linkedin.com/jobs/1")):
            self.assertEqual(fi.verify_url("https://linkedin.com/jobs/1", "Acme"), "not_verified")

        with patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")):
            self.assertEqual(fi.verify_url("https://boards.greenhouse.io/acme/jobs/1", "Acme"), "not_verified")

    def test_parse_sarthzk_listings_filters_closed_sorts_and_maps_enrichment(self) -> None:
        payload = json.dumps(
            [
                {
                    "company": "ClosedCo",
                    "title": "Old Intern",
                    "status": "closed",
                    "closed_at": "2026-11-27T12:00:00Z",
                    "date_posted": "2026-12-20",
                    "url": "https://boards.greenhouse.io/closed/jobs/1",
                },
                {
                    "company": "EarlyCo",
                    "title": "SWE Intern",
                    "category": "swe",
                    "status": "open",
                    "closed_at": None,
                    "date_posted": "2026-12-10",
                    "locations": [],
                    "is_remote": True,
                    "url": "https://jobs.lever.co/early/1",
                    "enrichment": {"stipend": "N/A", "term": "unknown"},
                },
                {
                    "company": "Enterpret",
                    "title": "ML Intern",
                    "category": "data_ml",
                    "status": "open",
                    "closed_at": None,
                    "date_posted": "2026-12-22",
                    "locations": ["Bengaluru"],
                    "is_remote": False,
                    "url": "https://job-boards.greenhouse.io/enterpret/jobs/7723230003",
                    "enrichment": {
                        "stipend": "Competitive internship stipend.",
                        "term": "six_month",
                        "duration_months": 6,
                        "degree": "B.Tech",
                        "eligible_batches": ["2027"],
                        "skills": ["Python", "LLMs"],
                    },
                },
            ]
        )
        rows = fi.parse_sarthzk_listings(payload)
        self.assertEqual([r["company"] for r in rows], ["Enterpret", "EarlyCo"])
        self.assertEqual(rows[0]["posted_at"], "2026-12-22T00:00:00Z")
        self.assertEqual(rows[1]["posted_at"], "2026-12-10T00:00:00Z")
        self.assertEqual(rows[0]["domain"], "Data / AI / ML")
        self.assertEqual(rows[0]["location"], "Bengaluru")
        self.assertEqual(rows[0]["stipend"], "Competitive internship stipend.")
        self.assertIn("Term: six month", rows[0]["jd_summary"])
        self.assertIn("Skills: Python, LLMs", rows[0]["jd_summary"])
        self.assertEqual(rows[0]["source_repo"], fi.SARTHZK_REPO)
        self.assertEqual(rows[1]["location"], "Remote")
        self.assertEqual(rows[1]["domain"], "Engineering / SWE")
        self.assertIsNone(rows[1]["stipend"])

    def test_parse_internscan_listings_supports_active_and_latest_schemas(self) -> None:
        active_payload = json.dumps(
            {
                "version": "2.0.0",
                "total_active": 2,
                "jobs": [
                    {
                        "company": "CloudSEK",
                        "title": "Security Researcher - Intern",
                        "url": "https://job-boards.greenhouse.io/cloudsek/jobs/1",
                        "locations": ["Bengaluru, Karnataka, India"],
                        "country": "in",
                        "region": "APAC",
                        "category": "Security",
                        "posted": "2026-12-21",
                    },
                    {
                        "company": "Microsoft",
                        "title": "Research Intern",
                        "url": "https://apply.careers.microsoft.com/careers/job/2",
                        "locations": [],
                        "city_tag": "Cambridge / Oxford",
                        "country": "uk",
                        "region": "EMEA",
                        "category": "AI/ML",
                        "posted": "2026-12-24",
                    },
                    {
                        "company": "BadLink",
                        "title": "Invalid",
                        "url": "ftp://invalid.example/1",
                    },
                ],
            }
        )
        rows = fi.parse_internscan_listings(active_payload, limit=10)
        self.assertEqual([r["company"] for r in rows], ["Microsoft", "CloudSEK"])
        self.assertEqual(rows[0]["posted_at"], "2026-12-24T00:00:00Z")
        self.assertEqual(rows[1]["posted_at"], "2026-12-21T00:00:00Z")
        self.assertEqual(rows[0]["location"], "Cambridge / Oxford")
        self.assertEqual(rows[0]["domain"], "Data / AI / ML")
        self.assertEqual(rows[1]["domain"], "Security")
        self.assertIn("Country: UK", rows[0]["jd_summary"])
        self.assertEqual(rows[1]["source_repo"], fi.INTERNSCAN_REPO)

        latest_payload = json.dumps(
            {
                "new_jobs": [
                    {
                        "company": "Alpha",
                        "title": "SWE Intern",
                        "url": "https://jobs.ashbyhq.com/alpha/1",
                        "locations": ["NYC"],
                        "posted": "2026-12-25",
                    }
                ],
                "reopened_jobs": [
                    {
                        "company": "Beta",
                        "title": "Data Intern",
                        "url": "https://jobs.lever.co/beta/2",
                        "locations": ["Austin"],
                        "posted": "2026-12-24",
                    },
                    {
                        "company": "Alpha",
                        "title": "SWE Intern",
                        "url": "https://jobs.ashbyhq.com/alpha/1",
                        "locations": ["NYC"],
                        "posted": "2026-12-25",
                    },
                ],
            }
        )
        latest_rows = fi.parse_internscan_listings(latest_payload, limit=10)
        self.assertEqual([r["company"] for r in latest_rows], ["Alpha", "Beta"])

    def test_parse_searchtern_listings_filters_new_grad_and_formats_salary(self) -> None:
        payload = json.dumps(
            [
                {
                    "company": "NewGradCo",
                    "role": "Junior Engineer",
                    "location": "NYC",
                    "link": "https://boards.greenhouse.io/ng/jobs/1",
                    "job_type": "new_grad",
                    "closed_at": None,
                },
                {
                    "company": "ClosedInternCo",
                    "role": "SWE Intern",
                    "location": "SF",
                    "link": "https://boards.greenhouse.io/ci/jobs/2",
                    "job_type": "internship",
                    "closed_at": "2026-12-20T00:00:00Z",
                },
                {
                    "company": "Affirm",
                    "role": "Software Engineer Intern",
                    "location": "",
                    "is_remote": "true",
                    "link": "https://job-boards.greenhouse.io/affirm/jobs/8228810003",
                    "job_type": "internship",
                    "closed_at": None,
                    "salary_min": 45,
                    "salary_max": 55,
                    "salary_currency": "usd",
                    "category": "Software Engineering",
                    "description": "Build **payments** infrastructure " + ("x" * 300),
                    "source_posted_at": "2026-12-22T10:00:00Z",
                },
            ]
        )
        rows = fi.parse_searchtern_listings(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["company"], "Affirm")
        self.assertEqual(rows[0]["location"], "Remote")
        self.assertEqual(rows[0]["stipend"], "USD 45-55")
        self.assertEqual(rows[0]["domain"], "Engineering / SWE")
        self.assertTrue(rows[0]["jd_summary"].endswith("..."))
        self.assertLessEqual(len(rows[0]["jd_summary"]), 280)
        self.assertEqual(rows[0]["posted_at"], "2026-12-22T10:00:00Z")
        self.assertEqual(rows[0]["source_repo"], fi.SEARCHTERN_REPO)

    def test_parse_faang_markdown_parses_company_sections_and_sorts(self) -> None:
        md = """
# Software Engineering Internship Tracker

| Company | Open internships |
|---|---|
| [Adobe](#adobe) | 1 |

---

## Adobe

| Role | Category | Degree | Location | Posted | First seen |
|---|---|---|---|---|---|
| [2027 Intern - Research Scientist](https://adobe.wd5.myworkdayjobs.com/en-US/job/1) | AI/ML | — | London | 2026-11-13 | 2026-11-13 |

## Airbnb

| Role | Category | Degree | Location | Posted | First seen |
|---|---|---|---|---|---|
| [Data Science Intern (PhD)](https://careers.airbnb.com/positions/8506861) 🆕 | Data | PhD | San Francisco, CA | 2026-12-21 | 2026-12-21 |

## How this works

| Not | A | Job |
|---|---|---|
| [Ignored](https://example.com/ignored) | Software | — |
"""
        rows = fi.parse_faang_markdown(md, limit=10)
        self.assertEqual([(r["company"], r["role"]) for r in rows], [
            ("Airbnb", "Data Science Intern (PhD)"),
            ("Adobe", "2027 Intern - Research Scientist"),
        ])
        self.assertEqual(rows[0]["domain"], "Data / AI / ML")
        self.assertEqual(rows[0]["location"], "San Francisco, CA")
        self.assertEqual(rows[0]["jd_summary"], "Degree: PhD | Posted: 2026-12-21")
        self.assertEqual(rows[0]["posted_at"], "2026-12-21T00:00:00Z")
        self.assertEqual(rows[1]["jd_summary"], "Posted: 2026-11-13")
        self.assertEqual(rows[1]["posted_at"], "2026-11-13T00:00:00Z")
        self.assertEqual(rows[0]["source_repo"], fi.FAANG_REPO)

    def test_parse_args_defaults_uncapped_and_supports_custom_limits(self) -> None:
        defaults = fi.parse_args([])
        self.assertEqual(defaults.limit_simplify, 0)
        self.assertEqual(defaults.limit_vikash, 0)
        self.assertEqual(defaults.limit_sarthzk, 0)
        self.assertEqual(defaults.limit_internscan, 0)
        self.assertEqual(defaults.limit_searchtern, 0)
        self.assertEqual(defaults.limit_faang, 0)

        custom = fi.parse_args(
            ["--limit-simplify", "20", "--limit-internscan", "15", "--limit-faang", "10"]
        )
        self.assertEqual(custom.limit_simplify, 20)
        self.assertEqual(custom.limit_internscan, 15)
        self.assertEqual(custom.limit_faang, 10)

    def test_main_continues_when_one_source_fails(self) -> None:
        responses = {
            fi.SIMPLIFY_JSON_URL: json.dumps([
                {
                    "company_name": "Acme",
                    "title": "SWE Intern",
                    "active": True,
                    "is_visible": True,
                    "url": "https://boards.greenhouse.io/acme/jobs/1",
                }
            ]),
            fi.VIKASH_README_URL: TimeoutError("timed out"),
            fi.SARTHZK_JSON_URL: "[]",
            fi.INTERNSCAN_JSON_URL: json.dumps({"jobs": []}),
            fi.SEARCHTERN_JSON_URL: "[]",
            fi.FAANG_README_URL: "",
        }

        def fake_get(url: str, timeout: int = 30) -> str:  # noqa: ARG001
            val = responses[url]
            if isinstance(val, Exception):
                raise val
            return val

        with (
            patch.object(fi, "http_get_text", side_effect=fake_get),
            patch.object(fi, "fetch_dismissed_urls", return_value=set()),
            patch.object(fi, "fetch_verification_cache", return_value={}),
            patch.object(
                fi,
                "verify_listings",
                side_effect=lambda rows, **_: [{**r, "verification_status": "verified"} for r in rows],
            ),
        ):
            rc = fi.main(["--dry-run", "--skip-ats", "--skip-startups"])
        self.assertEqual(rc, 0)

    def test_upsert_to_supabase_normalizes_url_and_key(self) -> None:
        captured: dict[str, object] = {}

        def fake_urlopen(req, timeout=20):  # noqa: ARG001
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            return _FakeResponse(201, req.full_url)

        rows = [{"company": "Acme", "apply_url": "https://boards.greenhouse.io/acme/jobs/1"}]
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            count = fi.upsert_to_supabase(
                rows,
                "  https://demo.supabase.co/rest/v1/  ",
                " 'secret-key' ",
            )

        self.assertEqual(count, 1)
        self.assertEqual(
            captured["url"],
            "https://demo.supabase.co/rest/v1/internships?on_conflict=apply_url",
        )
        headers = {k.lower(): v for k, v in captured["headers"].items()}
        self.assertEqual(headers["apikey"], "secret-key")
        self.assertEqual(headers["authorization"], "Bearer secret-key")

    def test_main_fails_fast_when_supabase_config_missing_and_not_dry_run(self) -> None:
        with (
            patch.object(fi, "load_env"),
            patch.dict(os.environ, {"SUPABASE_URL": " /rest/v1/ ", "SUPABASE_SERVICE_ROLE_KEY": ' "" '}, clear=True),
            patch.object(fi, "http_get_text") as mock_get,
        ):
            rc = fi.main([])

        self.assertEqual(rc, 1)
        mock_get.assert_not_called()

    def test_main_normalizes_env_before_upsert(self) -> None:
        with (
            patch.object(fi, "load_env"),
            patch.dict(
                os.environ,
                {
                    "NEXT_PUBLIC_SUPABASE_URL": " https://proj.supabase.co/rest/v1/ ",
                    "SUPABASE_SERVICE_ROLE_KEY": ' "svc-key" ',
                },
                clear=True,
            ),
            patch.object(fi, "_fetch_source", return_value=[]),
            patch.object(fi, "upsert_to_supabase", return_value=0) as mock_upsert,
        ):
            rc = fi.main(["--skip-ats", "--skip-startups"])

        self.assertEqual(rc, 0)
        mock_upsert.assert_called_once_with([], "https://proj.supabase.co", "svc-key")

    def test_parse_args_cache_flags_defaults_and_custom(self) -> None:
        defaults = fi.parse_args([])
        self.assertEqual(defaults.verify_ttl_hours, 48)
        self.assertFalse(defaults.no_cache)

        custom = fi.parse_args(["--verify-ttl-hours", "12", "--no-cache"])
        self.assertEqual(custom.verify_ttl_hours, 12.0)
        self.assertTrue(custom.no_cache)

    def test_fetch_verification_cache_paginates_and_normalizes(self) -> None:
        page1 = [
            {
                "apply_url": f"https://boards.greenhouse.io/co/jobs/{i}",
                "verification_status": "verified",
                "created_at": "2026-12-26T00:00:00Z",
            }
            for i in range(1000)
        ]
        page2 = [
            {
                "apply_url": "https://boards.greenhouse.io/co/jobs/1000",
                "verification_status": "not_verified",
                "created_at": "2026-12-26T01:00:00+00:00",
            }
        ]
        requested_urls: list[str] = []

        def fake_urlopen(req, timeout=20):  # noqa: ARG001
            requested_urls.append(req.full_url)
            if "offset=0" in req.full_url:
                return _FakeResponse(200, req.full_url, json.dumps(page1))
            return _FakeResponse(200, req.full_url, json.dumps(page2))

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            cache = fi.fetch_verification_cache(
                " https://demo.supabase.co/rest/v1/ ",
                " 'anon-key' ",
            )

        self.assertEqual(len(cache), 1001)
        self.assertEqual(len(requested_urls), 2)
        self.assertIn("limit=1000", requested_urls[0])
        self.assertIn("offset=0", requested_urls[0])
        self.assertIn("offset=1000", requested_urls[1])
        self.assertEqual(
            cache["https://boards.greenhouse.io/co/jobs/1000"]["verification_status"],
            "not_verified",
        )

    def test_fetch_verification_cache_falls_back_on_error_or_empty(self) -> None:
        with patch("urllib.request.urlopen", side_effect=RuntimeError("network down")):
            self.assertEqual(
                fi.fetch_verification_cache("https://demo.supabase.co", "key"),
                {},
            )

        with patch(
            "urllib.request.urlopen",
            return_value=_FakeResponse(200, "https://demo.supabase.co/rest/v1/internships", "[]"),
        ):
            self.assertEqual(
                fi.fetch_verification_cache("https://demo.supabase.co", "key"),
                {},
            )

    def test_split_cached_listings_ttl_hit_expiry_and_not_verified(self) -> None:
        now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
        fresh_ts = (now - timedelta(hours=12)).isoformat().replace("+00:00", "Z")
        stale_ts = (now - timedelta(hours=49)).isoformat().replace("+00:00", "Z")

        listings = [
            {"apply_url": "https://jobs.lever.co/fresh/1", "company": "Fresh"},
            {"apply_url": "https://jobs.lever.co/stale/2", "company": "Stale"},
            {"apply_url": "https://jobs.lever.co/unverified/3", "company": "Unverified"},
            {"apply_url": "https://jobs.lever.co/new/4", "company": "New"},
            {"apply_url": "https://jobs.lever.co/badts/5", "company": "BadTs"},
        ]
        cache = {
            "https://jobs.lever.co/fresh/1": {"verification_status": "verified", "created_at": fresh_ts},
            "https://jobs.lever.co/stale/2": {"verification_status": "verified", "created_at": stale_ts},
            "https://jobs.lever.co/unverified/3": {"verification_status": "not_verified", "created_at": fresh_ts},
            "https://jobs.lever.co/badts/5": {"verification_status": "verified", "created_at": "not-a-timestamp"},
        }

        cached_hits, to_verify = fi.split_cached_listings(listings, cache, ttl_hours=48, now=now)
        self.assertEqual([r["company"] for r in cached_hits], ["Fresh"])
        self.assertEqual(cached_hits[0]["verification_status"], "verified")
        self.assertEqual(
            [r["company"] for r in to_verify],
            ["Stale", "Unverified", "New", "BadTs"],
        )

    def test_main_no_cache_bypasses_lookup_and_rechecks_all(self) -> None:
        sample = [
            {"apply_url": "https://boards.greenhouse.io/acme/jobs/1", "company": "Acme", "role": "SWE", "location": "Remote", "source_repo": "test"},
        ]
        with (
            patch.object(fi, "load_env"),
            patch.dict(os.environ, {"NEXT_PUBLIC_SUPABASE_URL": "https://demo.supabase.co", "NEXT_PUBLIC_SUPABASE_ANON_KEY": "anon"}, clear=True),
            patch.object(fi, "_fetch_source", side_effect=[sample, [], [], [], [], []]),
            patch.object(fi, "fetch_dismissed_urls", return_value=set()),
            patch.object(fi, "fetch_verification_cache") as mock_cache,
            patch.object(fi, "verify_listings", side_effect=lambda rows, **_: [{**r, "verification_status": "verified"} for r in rows]) as mock_verify,
        ):
            rc = fi.main(["--dry-run", "--no-cache", "--skip-ats", "--skip-startups"])

        self.assertEqual(rc, 0)
        mock_cache.assert_not_called()
        mock_verify.assert_called_once()

    def test_main_uses_cache_and_skips_fresh_verified_urls(self) -> None:
        now_ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        sample = [
            {"apply_url": "https://boards.greenhouse.io/acme/jobs/1", "company": "Acme", "role": "SWE", "location": "Remote", "source_repo": "test"},
            {"apply_url": "https://boards.greenhouse.io/beta/jobs/2", "company": "Beta", "role": "ML", "location": "Remote", "source_repo": "test"},
        ]
        cache = {
            "https://boards.greenhouse.io/acme/jobs/1": {"verification_status": "verified", "created_at": now_ts},
        }
        with (
            patch.object(fi, "load_env"),
            patch.dict(os.environ, {"NEXT_PUBLIC_SUPABASE_URL": "https://demo.supabase.co", "NEXT_PUBLIC_SUPABASE_ANON_KEY": "anon"}, clear=True),
            patch.object(fi, "_fetch_source", side_effect=[sample, [], [], [], [], []]),
            patch.object(fi, "fetch_dismissed_urls", return_value=set()),
            patch.object(fi, "fetch_verification_cache", return_value=cache),
            patch.object(fi, "verify_listings", side_effect=lambda rows, **_: [{**r, "verification_status": "not_verified"} for r in rows]) as mock_verify,
        ):
            rc = fi.main(["--dry-run", "--verify-ttl-hours", "48", "--skip-ats", "--skip-startups"])

        self.assertEqual(rc, 0)
        checked_arg = mock_verify.call_args.args[0]
        self.assertEqual([r["company"] for r in checked_arg], ["Beta"])

    def test_fetch_dismissed_urls_paginates_and_normalizes(self) -> None:
        page1 = [
            {"apply_url": f"  https://boards.greenhouse.io/co/jobs/{i}  "}
            for i in range(1000)
        ]
        page2 = [
            {"apply_url": "https://jobs.lever.co/blocked/1000"},
            {"apply_url": "   "},
            {"apply_url": None},
        ]
        requested_urls: list[str] = []

        def fake_urlopen(req, timeout=20):  # noqa: ARG001
            requested_urls.append(req.full_url)
            if "offset=0" in req.full_url:
                return _FakeResponse(200, req.full_url, json.dumps(page1))
            return _FakeResponse(200, req.full_url, json.dumps(page2))

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            dismissed = fi.fetch_dismissed_urls(
                " https://demo.supabase.co/rest/v1/ ",
                " 'anon-key' ",
            )

        self.assertEqual(len(dismissed), 1001)
        self.assertEqual(len(requested_urls), 2)
        self.assertIn("/rest/v1/dismissed_internships?", requested_urls[0])
        self.assertIn("select=apply_url", requested_urls[0])
        self.assertIn("offset=0", requested_urls[0])
        self.assertIn("offset=1000", requested_urls[1])
        self.assertIn("https://boards.greenhouse.io/co/jobs/0", dismissed)
        self.assertIn("https://jobs.lever.co/blocked/1000", dismissed)

    def test_fetch_dismissed_urls_falls_back_on_error_or_empty(self) -> None:
        with patch("urllib.request.urlopen", side_effect=RuntimeError("table missing")):
            self.assertEqual(
                fi.fetch_dismissed_urls("https://demo.supabase.co", "key"),
                set(),
            )

        with patch(
            "urllib.request.urlopen",
            return_value=_FakeResponse(
                200,
                "https://demo.supabase.co/rest/v1/dismissed_internships",
                "[]",
            ),
        ):
            self.assertEqual(
                fi.fetch_dismissed_urls("https://demo.supabase.co", "key"),
                set(),
            )

        with patch(
            "urllib.request.urlopen",
            return_value=_FakeResponse(
                200,
                "https://demo.supabase.co/rest/v1/dismissed_internships",
                '{"unexpected": true}',
            ),
        ):
            self.assertEqual(
                fi.fetch_dismissed_urls("https://demo.supabase.co", "key"),
                set(),
            )

    def test_filter_dismissed_listings_skips_matching_normalized_urls(self) -> None:
        listings = [
            {"apply_url": "  https://boards.greenhouse.io/acme/jobs/1  ", "company": "Acme"},
            {"apply_url": "https://boards.greenhouse.io/beta/jobs/2", "company": "Beta"},
            {"apply_url": "https://jobs.lever.co/gamma/3", "company": "Gamma"},
        ]
        kept, skipped = fi.filter_dismissed_listings(
            listings,
            {"https://boards.greenhouse.io/acme/jobs/1", "https://jobs.lever.co/gamma/3"},
        )
        self.assertEqual(skipped, 2)
        self.assertEqual([r["company"] for r in kept], ["Beta"])

    def test_main_skips_dismissed_urls_from_verify_and_upsert(self) -> None:
        sample = [
            {"apply_url": "https://boards.greenhouse.io/blocked/jobs/1", "company": "Blocked", "role": "SWE", "location": "Remote", "source_repo": "test"},
            {"apply_url": "https://boards.greenhouse.io/keep/jobs/2", "company": "Keep", "role": "ML", "location": "Remote", "source_repo": "test"},
        ]
        with (
            patch.object(fi, "load_env"),
            patch.dict(
                os.environ,
                {
                    "NEXT_PUBLIC_SUPABASE_URL": "https://demo.supabase.co",
                    "SUPABASE_SERVICE_ROLE_KEY": "svc-key",
                },
                clear=True,
            ),
            patch.object(fi, "_fetch_source", side_effect=[sample, [], [], [], [], []]),
            patch.object(
                fi,
                "fetch_dismissed_urls",
                return_value={"https://boards.greenhouse.io/blocked/jobs/1"},
            ),
            patch.object(fi, "fetch_verification_cache", return_value={}),
            patch.object(
                fi,
                "verify_listings",
                side_effect=lambda rows, **_: [{**r, "verification_status": "verified"} for r in rows],
            ) as mock_verify,
            patch.object(fi, "upsert_to_supabase", return_value=1) as mock_upsert,
        ):
            rc = fi.main(["--skip-ats", "--skip-startups"])

        self.assertEqual(rc, 0)
        checked_arg = mock_verify.call_args.args[0]
        self.assertEqual([r["company"] for r in checked_arg], ["Keep"])
        upserted_arg = mock_upsert.call_args.args[0]
        self.assertEqual([r["company"] for r in upserted_arg], ["Keep"])

    def test_classify_domain_standardized_all_domains(self) -> None:
        cases = [
            # (raw_category, role, summary, expected)
            ("Software", "Backend Engineer Intern", "", "Engineering / SWE"),
            ("data_ml", "Applied ML Scientist Intern", "", "Data / AI / ML"),
            ("other", "Customer Threat Advisor - Intern (Offensive)", "", "Security"),
            ("칩 Semiconductor & Tech", "ASIC Design Verification Intern", "", "Hardware"),
            ("core", "Mechanical Intern", "", "Mechanical / Core"),
            ("finance", "Corporate Finance Intern", "", "Finance / Quant"),
            ("non_tech", "Oliver Wyman - Actuarial Intern - Life", "", "Finance / Quant"),
            ("Product", "AI Product Manager Intern", "", "Product"),
            ("marketing", "Graphic Designer - Intern", "", "Design / UI-UX"),
            ("non_tech", "Springboard Internship - Creative 2D", "", "Design / UI-UX"),
            ("marketing", "Acquisition & Growth Intern", "", "Marketing"),
            ("business", "Inside Sales - Internship", "", "Sales / BizDev"),
            ("other", "Customer Experience Intern", "", "Sales / BizDev"),
            ("business", "B2B Logistics Operations Intern", "", "Operations"),
            ("hr", "Talent Acquisition Intern - Product hiring", "", "HR / Recruiting"),
            ("non_tech", "Promo Writing Intern - Non Fiction", "", "Content / Media"),
            ("other", "AV Producer INTERN", "", "Content / Media"),
            ("business", "Interim Patent Intern", "", "Legal"),
            ("business", "AML Associate Intern", "", "Legal"),
            ("non_tech", "Medical Intern - Health & Technology", "", "Healthcare / Bio"),
            ("non_tech", "Summer intern - Business Consulting - Strategy", "", "Consulting"),
            ("non_tech", "Springboard Internship - Strategy", "", "Consulting"),
            ("other", "Apprentice, Insurance Client Services", "", "Sales / BizDev"),
            ("other", "Apprentice - Retail Ops", "", "Operations"),
            ("AI/ML", "Research Intern", "", "Data / AI / ML"),
            ("AI/ML/Data", "Data Governance Intern", "", "Data / AI / ML"),
            ("AI/ML/Data", "Research Scientist Intern - Computational Photography & Computer Vision", "", "Data / AI / ML"),
            ("AI/ML/Data", "Anomaly Localization for Industrial Inspection Intern", "", "Data / AI / ML"),
            ("other", "Research Fellow", "", "Research"),
            ("other", "Apprentice", "", "Other"),
            (None, "General Intern", "", "Other"),
        ]
        seen_domains = set()
        for raw_cat, role, summary, expected in cases:
            with self.subTest(raw_cat=raw_cat, role=role):
                actual = fi.classify_domain(raw_cat, role=role, summary=summary)
                self.assertEqual(actual, expected)
                self.assertIn(actual, fi.STANDARDIZED_DOMAINS)
                self.assertTrue(actual.isascii())
                seen_domains.add(actual)

        # Confirm wide multi-domain coverage (well above 8 distinct domains).
        self.assertGreaterEqual(len(seen_domains), 16)

    def test_classify_domain_preserves_research_and_ingests_non_tech_sarthzk(self) -> None:
        self.assertEqual(
            fi.classify_domain("Biology", role="Research Intern", preserve_research=True),
            "Research",
        )
        payload = json.dumps(
            [
                {
                    "company": "Juspay",
                    "title": "Legal Intern",
                    "category": "business",
                    "status": "open",
                    "closed_at": None,
                    "url": "https://boards.greenhouse.io/juspay/jobs/1",
                },
                {
                    "company": "Paytm",
                    "title": "Talent Acquisition Intern",
                    "category": "hr",
                    "status": "open",
                    "closed_at": None,
                    "url": "https://boards.greenhouse.io/paytm/jobs/2",
                },
                {
                    "company": "Thales",
                    "title": "Mechanical Intern",
                    "category": "core",
                    "status": "open",
                    "closed_at": None,
                    "url": "https://careers.thalesgroup.com/jobs/3",
                },
                {
                    "company": "Eka Care",
                    "title": "Medical Intern - Health & Technology",
                    "category": "non_tech",
                    "status": "open",
                    "closed_at": None,
                    "url": "https://jobs.lever.co/ekacare/4",
                },
            ]
        )
        rows = fi.parse_sarthzk_listings(payload)
        by_company = {r["company"]: r["domain"] for r in rows}
        self.assertEqual(
            by_company,
            {
                "Juspay": "Legal",
                "Paytm": "HR / Recruiting",
                "Thales": "Mechanical / Core",
                "Eka Care": "Healthcare / Bio",
            },
        )

    def test_is_internship_role_filters_false_positives(self) -> None:
        positives = [
            "Software Engineer Intern",
            "Summer 2027 Internship - Data Science",
            "SDE_Intern",
            "Product Design (Intern)",
            "Engineering Apprentice",
            "Apprenticeship Program - Operations",
            "Management Trainee",
            "Graduate Engineer Trainees",
            "Interns - Backend Platform",
        ]
        for title in positives:
            with self.subTest(positive=title):
                self.assertTrue(fi.is_internship_role(title))

        negatives = [
            "",
            "Internal Communications Manager",
            "International Sales Director",
            "Internet Security Engineer",
            "Winter Operations Lead",
            "Senior Software Engineer",
            "Staff Backend Developer",
            "Internal Audit Associate",
        ]
        for title in negatives:
            with self.subTest(negative=title):
                self.assertFalse(fi.is_internship_role(title))

    def test_normalize_city_location_variants(self) -> None:
        cases = [
            ("Bangalore", "Bengaluru"),
            ("Bangalore, Karnataka, India", "Bengaluru"),
            ("Bengaluru, KA", "Bengaluru"),
            ("BLR", "Bengaluru"),
            ("Gurgaon", "Gurugram"),
            ("Gurgaon, Haryana, India", "Gurugram"),
            ("Gurugram, HR", "Gurugram"),
            ("New Delhi, Delhi, India", "Delhi"),
            ("Bombay", "Mumbai"),
            ("Mumbai, MH, India", "Mumbai"),
            ("Navi Mumbai", "Mumbai"),
            ("Pune, Maharashtra", "Pune"),
            ("Hyderabad, TS", "Hyderabad"),
            ("Hyderabad, Telangana, India", "Hyderabad"),
            ("Madras", "Chennai"),
            ("Chennai, Tamil Nadu", "Chennai"),
            ("Noida, UP", "Noida"),
            ("Greater Noida", "Noida"),
            ("Kolkata, West Bengal", "Kolkata"),
            ("Remote - India", "Remote"),
            ("Work from Home", "Remote"),
            ("Anywhere", "Remote"),
            ("Bengaluru / Remote", "Bengaluru, Remote"),
            ("Bangalore, KA; Gurgaon, HR", "Bengaluru, Gurugram"),
            (["Bangalore", "Bengaluru, KA"], "Bengaluru"),
            (["Bengaluru", "Mumbai", "Pune"], "Bengaluru +2 more"),
            ("", "Unspecified"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(fi.normalize_city_location(raw), expected)

        self.assertEqual(fi.normalize_city_location("", is_remote=True), "Remote")
        self.assertEqual(fi.normalize_city_location("Pune, MH", is_remote=True), "Pune, Remote")

    def test_parse_greenhouse_board(self) -> None:
        payload = json.dumps(
            {
                "jobs": [
                    {
                        "title": "Internal Communications Lead",
                        "absolute_url": "https://boards.greenhouse.io/cloudsek/jobs/1",
                        "location": {"name": "Bengaluru, Karnataka, India"},
                    },
                    {
                        "title": "Security Researcher - Intern",
                        "absolute_url": "https://boards.greenhouse.io/cloudsek/jobs/2",
                        "location": {"name": "Bangalore, KA"},
                        "departments": [{"name": "Security Research"}],
                        "updated_at": "2026-12-28T10:00:00Z",
                    },
                    {
                        "title": "Software Engineering Apprentice",
                        "absolute_url": "https://boards.greenhouse.io/cloudsek/jobs/3",
                        "location": {"name": "Gurgaon, Haryana"},
                        "departments": [{"name": "Software Engineering"}],
                    },
                ]
            }
        )
        rows = fi.parse_greenhouse_board(payload, company="CloudSEK", slug="cloudsek")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["company"], "CloudSEK")
        self.assertEqual(rows[0]["location"], "Bengaluru")
        self.assertEqual(rows[0]["domain"], "Security")
        self.assertEqual(rows[0]["source_repo"], "https://boards.greenhouse.io/cloudsek")
        self.assertIn("Updated: 2026-12-28", rows[0]["jd_summary"])
        self.assertEqual(rows[1]["location"], "Gurugram")
        self.assertEqual(rows[1]["domain"], "Engineering / SWE")

    def test_parse_lever_board(self) -> None:
        payload = json.dumps(
            [
                {
                    "text": "International Growth Manager",
                    "hostedUrl": "https://jobs.lever.co/paytm/1",
                    "categories": {"location": "Noida, UP"},
                },
                {
                    "text": "Product Management Intern",
                    "hostedUrl": "https://jobs.lever.co/paytm/2",
                    "workplaceType": "remote",
                    "categories": {
                        "location": "Bangalore, Karnataka",
                        "allLocations": ["Bengaluru, KA"],
                        "team": "Payments Product",
                        "commitment": "Internship",
                    },
                    "descriptionPlain": "Work closely with product leads " + ("a" * 280),
                },
            ]
        )
        rows = fi.parse_lever_board(payload, company="Paytm", slug="paytm")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["company"], "Paytm")
        self.assertEqual(rows[0]["location"], "Bengaluru, Remote")
        self.assertEqual(rows[0]["domain"], "Product")
        self.assertEqual(rows[0]["source_repo"], "https://jobs.lever.co/paytm")
        self.assertIn("Team: Payments Product", rows[0]["jd_summary"])
        self.assertIn("Type: Internship", rows[0]["jd_summary"])
        self.assertLessEqual(len(rows[0]["jd_summary"]), 360)

    def test_parse_ashby_board(self) -> None:
        payload = json.dumps(
            {
                "jobs": [
                    {
                        "title": "AI Research Intern",
                        "isListed": False,
                        "jobUrl": "https://jobs.ashbyhq.com/sarvam/hidden",
                        "location": "Bengaluru",
                    },
                    {
                        "title": "Internal Tooling Engineer",
                        "isListed": True,
                        "jobUrl": "https://jobs.ashbyhq.com/sarvam/internal",
                        "location": "Bengaluru",
                    },
                    {
                        "title": "Machine Learning Intern",
                        "isListed": True,
                        "jobUrl": "https://jobs.ashbyhq.com/sarvam/ml-intern",
                        "location": "Bangalore, KA",
                        "secondaryLocations": [{"location": "New Delhi, Delhi"}],
                        "isRemote": True,
                        "department": "AI",
                        "employmentType": "Intern",
                        "publishedAt": "2026-12-20T08:00:00Z",
                    },
                ]
            }
        )
        rows = fi.parse_ashby_board(payload, company="Sarvam AI", slug="sarvam")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["company"], "Sarvam AI")
        self.assertEqual(rows[0]["location"], "Bengaluru +2 more")
        self.assertEqual(rows[0]["domain"], "Data / AI / ML")
        self.assertEqual(rows[0]["source_repo"], "https://jobs.ashbyhq.com/sarvam")
        self.assertEqual(rows[0]["posted_at"], "2026-12-20T08:00:00Z")
        self.assertIn("Published: 2026-12-20", rows[0]["jd_summary"])

    def test_ats_fetchers_handle_404_and_errors_gracefully(self) -> None:
        gh_ok = json.dumps(
            {
                "jobs": [
                    {
                        "title": "Software Intern",
                        "absolute_url": "https://boards.greenhouse.io/goodco/jobs/1",
                        "location": {"name": "Pune, MH"},
                    }
                ]
            }
        )
        lever_ok = json.dumps(
            [
                {
                    "text": "Data Analyst Intern",
                    "hostedUrl": "https://jobs.lever.co/goodlever/1",
                    "categories": {"location": "Hyderabad, TS"},
                }
            ]
        )
        ashby_ok = json.dumps(
            {
                "jobs": [
                    {
                        "title": "Design Intern",
                        "isListed": True,
                        "jobUrl": "https://jobs.ashbyhq.com/goodashby/1",
                        "location": "Remote - India",
                    }
                ]
            }
        )

        def fake_get(url: str, timeout: int = 12) -> str:  # noqa: ARG001
            if "missing" in url:
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            if "broken" in url:
                raise TimeoutError("timed out")
            if "greenhouse" in url:
                return gh_ok
            if "lever" in url:
                return lever_ok
            return ashby_ok

        with patch.object(fi, "http_get_text", side_effect=fake_get):
            gh_rows = fi.fetch_greenhouse_boards(
                [{"name": "Missing", "slug": "missing"}, {"name": "GoodCo", "slug": "goodco"}]
            )
            lever_rows = fi.fetch_lever_boards(
                [{"name": "Broken", "slug": "broken"}, {"name": "GoodLever", "slug": "goodlever"}]
            )
            ashby_rows = fi.fetch_ashby_boards(
                [{"name": "Missing", "slug": "missing"}, {"name": "GoodAshby", "slug": "goodashby"}]
            )

        self.assertEqual([r["location"] for r in gh_rows], ["Pune"])
        self.assertEqual([r["location"] for r in lever_rows], ["Hyderabad"])
        self.assertEqual([r["location"] for r in ashby_rows], ["Remote"])

    def test_parse_args_ats_flags_and_round_robin_limit(self) -> None:
        defaults = fi.parse_args([])
        self.assertEqual(defaults.limit_ats, 0)
        self.assertFalse(defaults.skip_ats)

        custom = fi.parse_args(["--limit-ats", "6", "--skip-ats"])
        self.assertEqual(custom.limit_ats, 6)
        self.assertTrue(custom.skip_ats)

        import tempfile
        from pathlib import Path

        seed_data = {
            "greenhouse": [{"name": "G1", "slug": "g1"}, {"name": "G2", "slug": "g2"}],
            "lever": [{"name": "L1", "slug": "l1"}, {"name": "L2", "slug": "l2"}],
            "ashby": [{"name": "A1", "slug": "a1"}, {"name": "A2", "slug": "a2"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            seed_path = Path(tmp) / "seed.json"
            seed_path.write_text(json.dumps(seed_data), encoding="utf-8")
            capped = fi.load_seed_ats_companies(seed_path, limit=4)
            self.assertEqual([e["slug"] for e in capped["greenhouse"]], ["g1", "g2"])
            self.assertEqual([e["slug"] for e in capped["lever"]], ["l1"])
            self.assertEqual([e["slug"] for e in capped["ashby"]], ["a1"])

    def test_main_ats_respects_dismiss_blocklist_and_cache(self) -> None:
        now_ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        ats_rows = [
            {
                "company": "BlockedCo",
                "role": "SWE Intern",
                "domain": "Engineering / SWE",
                "location": "Bengaluru",
                "stipend": None,
                "jd_summary": None,
                "apply_url": "https://boards.greenhouse.io/blocked/jobs/1",
                "source_repo": "https://boards.greenhouse.io/blocked",
                "status": "open",
            },
            {
                "company": "CachedCo",
                "role": "ML Intern",
                "domain": "Data / AI / ML",
                "location": "Gurugram",
                "stipend": None,
                "jd_summary": None,
                "apply_url": "https://jobs.lever.co/cached/2",
                "source_repo": "https://jobs.lever.co/cached",
                "status": "open",
            },
            {
                "company": "NewCo",
                "role": "Product Intern",
                "domain": "Product",
                "location": "Remote",
                "stipend": None,
                "jd_summary": None,
                "apply_url": "https://jobs.ashbyhq.com/newco/3",
                "source_repo": "https://jobs.ashbyhq.com/newco",
                "status": "open",
            },
        ]
        seed = {
            "greenhouse": [{"name": "BlockedCo", "slug": "blocked"}],
            "lever": [{"name": "CachedCo", "slug": "cached"}],
            "ashby": [{"name": "NewCo", "slug": "newco"}],
        }
        with (
            patch.object(fi, "load_env"),
            patch.dict(
                os.environ,
                {
                    "NEXT_PUBLIC_SUPABASE_URL": "https://demo.supabase.co",
                    "NEXT_PUBLIC_SUPABASE_ANON_KEY": "anon",
                },
                clear=True,
            ),
            patch.object(fi, "_fetch_source", return_value=[]),
            patch.object(fi, "load_seed_ats_companies", return_value=seed),
            patch.object(fi, "fetch_greenhouse_boards", return_value=[ats_rows[0]]),
            patch.object(fi, "fetch_lever_boards", return_value=[ats_rows[1]]),
            patch.object(fi, "fetch_ashby_boards", return_value=[ats_rows[2]]),
            patch.object(
                fi,
                "fetch_dismissed_urls",
                return_value={"https://boards.greenhouse.io/blocked/jobs/1"},
            ),
            patch.object(
                fi,
                "fetch_verification_cache",
                return_value={
                    "https://jobs.lever.co/cached/2": {
                        "verification_status": "verified",
                        "created_at": now_ts,
                    }
                },
            ),
            patch.object(
                fi,
                "verify_listings",
                side_effect=lambda rows, **_: [{**r, "verification_status": "verified"} for r in rows],
            ) as mock_verify,
        ):
            rc = fi.main(["--dry-run", "--skip-startups"])

        self.assertEqual(rc, 0)
        checked = mock_verify.call_args.args[0]
        self.assertEqual([r["company"] for r in checked], ["NewCo"])

    def test_source_type_tagging_and_dedup_upgrade(self) -> None:
        simp = fi.parse_simplify_listings(
            json.dumps(
                [
                    {
                        "company_name": "BigCo",
                        "title": "SWE Intern",
                        "active": True,
                        "is_visible": True,
                        "url": "https://boards.greenhouse.io/bigco/jobs/1",
                    }
                ]
            )
        )
        self.assertEqual(simp[0]["source_type"], "general")

        gh = fi.parse_greenhouse_board(
            json.dumps(
                {
                    "jobs": [
                        {
                            "title": "SWE Intern",
                            "absolute_url": "https://boards.greenhouse.io/bigco/jobs/1",
                            "location": {"name": "Bangalore, KA"},
                        }
                    ]
                }
            ),
            company="BigCo",
            slug="bigco",
        )
        self.assertEqual(gh[0]["source_type"], "startup")

        deduped = fi.deduplicate_listings(simp + gh)
        self.assertEqual(len(deduped), 1)
        self.assertEqual(deduped[0]["source_type"], "startup")

        lv = fi.parse_lever_board(
            json.dumps(
                [
                    {
                        "text": "ML Intern",
                        "hostedUrl": "https://jobs.lever.co/foo/1",
                        "categories": {"location": "Pune"},
                    }
                ]
            ),
            company="Foo",
            slug="foo",
        )
        ab = fi.parse_ashby_board(
            json.dumps(
                {
                    "jobs": [
                        {
                            "title": "Backend Intern",
                            "isListed": True,
                            "jobUrl": "https://jobs.ashbyhq.com/bar/1",
                            "location": "Remote",
                        }
                    ]
                }
            ),
            company="Bar",
            slug="bar",
        )
        self.assertEqual(lv[0]["source_type"], "startup")
        self.assertEqual(ab[0]["source_type"], "startup")

    def test_parse_accel_jobs(self) -> None:
        payload = json.dumps(
            {
                "results": {
                    "count": 2,
                    "jobs": [
                        {
                            "title": "Senior Backend Engineer",
                            "seniority": "senior",
                            "url": "https://example.com/senior",
                            "organization": {"name": "FulltimeCo", "stage": "series_b"},
                            "locations": ["Bengaluru, Karnataka, India"],
                        },
                        {
                            "title": "ML Intern",
                            "seniority": "internship",
                            "url": "https://scimplify.keka.com/careers/jobdetails/102110",
                            "organization": {"name": "Scimplify", "stage": "series_a"},
                            "locations": ["Bangalore, Karnataka, India"],
                            "created_at": 1767052800,
                            "compensation_public": True,
                            "compensation_amount_min_cents": 3000000,
                            "compensation_amount_max_cents": 5000000,
                            "compensation_currency": "INR",
                            "compensation_period": "month",
                            "skills": ["Python", "PyTorch"],
                        },
                    ],
                }
            }
        )
        rows = fi.parse_accel_jobs(payload)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["company"], "Scimplify")
        self.assertEqual(row["location"], "Bengaluru")
        self.assertEqual(row["domain"], "Data / AI / ML")
        self.assertEqual(row["source_repo"], fi.ACCEL_SOURCE_REPO)
        self.assertEqual(row["source_type"], "startup")
        self.assertEqual(row["stipend"], "INR 30000-50000/month")
        self.assertEqual(row["posted_at"], "2025-12-30T00:00:00Z")
        self.assertIn("Stage: Series A", row["jd_summary"])

    def test_parse_hasjob_feed(self) -> None:
        atom_xml = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Staff Backend Engineer</title>
    <id>https://hasjob.co/bigco/abc</id>
    <published>2026-12-30T10:00:00+00:00</published>
    <location>Bengaluru</location>
    <content type="html">&lt;p&gt;&lt;strong&gt;&lt;a href="https://bigco.example"&gt;BigCo&lt;/a&gt;&lt;/strong&gt;&lt;/p&gt;</content>
  </entry>
  <entry>
    <title>Frontend Developer Intern</title>
    <id>https://hasjob.co/acme.in/xyz</id>
    <published>2026-12-31T12:00:00+00:00</published>
    <location>Bangalore, India</location>
    <content type="html">&lt;p&gt;&lt;strong&gt;&lt;a href="https://acme.in"&gt;Acme India&lt;/a&gt;&lt;/strong&gt;&lt;br/&gt;Build React UI&lt;/p&gt;</content>
  </entry>
</feed>"""
        rows = fi.parse_hasjob_feed(atom_xml)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["company"], "Acme India")
        self.assertEqual(row["role"], "Frontend Developer Intern")
        self.assertEqual(row["location"], "Bengaluru")
        self.assertEqual(row["domain"], "Engineering / SWE")
        self.assertEqual(row["source_repo"], fi.HASJOB_SOURCE_REPO)
        self.assertEqual(row["source_type"], "startup")
        self.assertEqual(row["posted_at"], "2026-12-31T12:00:00Z")

    def test_parse_waas_page(self) -> None:
        import html as _html

        page_data = {
            "component": "jobs/public/pages/JobsV2Page",
            "props": {
                "jobs": [
                    {
                        "id": 1,
                        "title": "Founding Engineer",
                        "jobType": "Full-time",
                        "location": "San Francisco, CA",
                        "companyName": "FullTimeYC",
                        "applyUrl": "https://www.workatastartup.com/jobs/1",
                    },
                    {
                        "id": 2,
                        "title": "AI Engineering Intern",
                        "jobType": "Intern",
                        "location": "Remote",
                        "roleType": "Machine Learning",
                        "salary": "$4,000/mo",
                        "companyName": "TinyAI",
                        "companyBatch": "W26",
                        "companyOneLiner": "Developer tools for agents",
                        "companyLastActiveAt": "2026-12-29T08:00:00Z",
                        "applyUrl": "https://account.ycombinator.com/authenticate?continue=waas",
                    },
                ]
            },
        }
        html_doc = f'<div id="app" data-page="{_html.escape(json.dumps(page_data), quote=True)}"></div>'
        rows = fi.parse_waas_page(html_doc)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["company"], "TinyAI")
        self.assertEqual(row["location"], "Remote")
        self.assertEqual(row["domain"], "Data / AI / ML")
        self.assertEqual(row["stipend"], "$4,000/mo")
        self.assertEqual(row["apply_url"], "https://www.workatastartup.com/jobs/2")
        self.assertEqual(row["source_repo"], fi.WAAS_SOURCE_REPO)
        self.assertEqual(row["source_type"], "startup")
        self.assertIn("Batch: W26", row["jd_summary"])

    def test_hn_who_is_hiring_parsers(self) -> None:
        search_json = json.dumps(
            {
                "hits": [
                    {"objectID": "100", "title": "Ask HN: Who wants to be hired? (December 2026)"},
                    {"objectID": "200", "title": "Ask HN: Who is hiring? (December 2026)"},
                ]
            }
        )
        self.assertEqual(fi.find_latest_hn_hiring_thread_id(search_json), "200")

        item_json = json.dumps(
            {
                "id": 200,
                "children": [
                    {
                        "id": 201,
                        "created_at": "2026-12-01T17:00:00Z",
                        "text": "USCorp | Senior SWE | NYC ONSITE | Full-time only",
                    },
                    {
                        "id": 202,
                        "created_at": "2026-12-02T10:00:00Z",
                        "text": "SFOnly | SWE Intern | San Francisco ONSITE",
                    },
                    {
                        "id": 203,
                        "created_at": "2026-12-03T12:00:00Z",
                        "text": (
                            "ZetaLab | Software Engineer Intern | Bengaluru, India / Remote"
                            "<p>Apply at <a href=\"https:&#x2F;&#x2F;zetalab.dev&#x2F;careers&#x2F;intern\">link</a> "
                            "or <a href=\"https:&#x2F;&#x2F;linkedin.com&#x2F;jobs&#x2F;1\">li</a>"
                        ),
                    },
                ],
            }
        )
        rows = fi.parse_hn_hiring_comments(item_json)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["company"], "ZetaLab")
        self.assertEqual(row["role"], "Software Engineer Intern")
        self.assertEqual(row["location"], "Bengaluru, Remote")
        self.assertEqual(row["domain"], "Engineering / SWE")
        self.assertEqual(row["apply_url"], "https://zetalab.dev/careers/intern")
        self.assertEqual(row["source_repo"], fi.HN_SOURCE_REPO)
        self.assertEqual(row["source_type"], "startup")
        self.assertEqual(row["posted_at"], "2026-12-03T12:00:00Z")

    def test_parse_args_startup_flags(self) -> None:
        defaults = fi.parse_args([])
        self.assertEqual(defaults.limit_startups, 0)
        self.assertFalse(defaults.skip_startups)

        custom = fi.parse_args(["--limit-startups", "5", "--skip-startups"])
        self.assertEqual(custom.limit_startups, 5)
        self.assertTrue(custom.skip_startups)


if __name__ == "__main__":
    unittest.main()

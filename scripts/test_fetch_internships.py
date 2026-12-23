"""Unit tests for scripts/fetch_internships.py (stdlib unittest)."""

from __future__ import annotations

import json
import unittest
import urllib.error
from unittest.mock import patch

from scripts import fetch_internships as fi


class _FakeResponse:
    def __init__(self, status: int, url: str) -> None:
        self.status = status
        self._url = url

    def geturl(self) -> str:
        return self._url

    def getcode(self) -> int:
        return self.status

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
        self.assertIn("Sponsorship: Does Not Offer Sponsorship", rows[0]["jd_summary"])
        self.assertEqual(rows[1]["location"], "Remote")
        self.assertEqual(rows[1]["domain"], "Software")
        self.assertIsNone(rows[1]["stipend"])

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


if __name__ == "__main__":
    unittest.main()

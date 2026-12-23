# Product Requirements Document — Internship Tracker (V1 Personal)

## Goal
A single local web dashboard (₹0 budget, free-tier/local only) that aggregates open and upcoming internships from startups to large companies, cross-verifies links, and tracks application status.

## Core V1 Features
1. **Single Dashboard with 3 Tabs:**
   - **Open Now:** Active listings pulled from public GitHub repos (`SimplifyJobs/Summer2027-Internships`, `VikashPR/Global-Internship-List`, and similar public lists).
   - **Upcoming:** Predictable big-company opening windows (e.g., "usually opens in August").
   - **My Tracker:** Personal CRM with statuses (`Saved`, `Applied`, `Shortlisted`, `Rejected`, `Offer`) + notes.
2. **Filters (All Shown by Default):**
   - Location / City dropdown (includes `All`, `Remote`, plus dynamically discovered cities).
   - Domain / Role dropdown (includes `All`, plus dynamically discovered tags).
   - Verification badge filter (`All`, `Verified`, `Not Verified`).
3. **Detail Drawer:**
   - Clicking any row opens a side panel with full Job Description, stipend (if listed), deadline, source link, company link, and verification badge.
4. **Verification Tagging (2-Step Check):**
   - `verified`: URL returns HTTP 200 and points to a real company career page or known ATS (Greenhouse, Lever, Ashby, Workday).
   - `not_verified`: Link fails, times out, or cannot be confirmed automatically (still displayed with warning badge).
5. **Simple Email Status Tracking (V1):**
   - A "Paste Email Text" modal in the Tracker tab that parses pasted email snippets and updates the matching application's status to `Shortlisted` or `Rejected`.
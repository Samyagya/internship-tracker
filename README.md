# Internship Tracker (v1.2)

**Live Demo:** [https://internship-tracker-livid.vercel.app/](https://internship-tracker-livid.vercel.app/)

A free, personal internship dashboard that aggregates open roles from public trackers, verifies application links on a schedule, tracks hiring windows, and automatically updates application statuses from recruiter emails—built on a **₹0 budget**.

---

## Architecture

```mermaid
flowchart LR
  Sources["Public Sources (6 feeds)"] --> GHA["GitHub Actions (12h sync + 48h verification cache)"]
  GHA --> DB[("Supabase (PostgreSQL)")]
  Web["Next.js / Vercel (Dashboard + API)"] --> DB
  GAS["Google Apps Script Webhook (gmail.readonly)"] --> Web
```

- **Public Sources → GitHub Actions:** Every 12 hours (`00:00` / `12:00` UTC), [`.github/workflows/refresh-internships.yml`](.github/workflows/refresh-internships.yml) runs `scripts/fetch_internships.py` with the 48-hour Supabase verification cache and upserts open roles.
- **Next.js / Vercel → Supabase:** Serves the dashboard UI and API routes backed by `internships`, `applications`, `historical_cycles`, and `gmail_webhook_events`.
- **Google Apps Script → Next.js / Vercel:** Polls Gmail with read-only permissions and pushes matching recruiter emails to `POST /api/gmail/webhook`.

---

## Features & Sources

- **3-Tab Dashboard:**
  - **Open Now:** All active listings loaded in memory, searchable and filterable by **Location**, **Domain**, **Verification**, and **Compensation** (`All`, `Paid`, `Unpaid`—undisclosed stipends remain visible in both). Paginated at **50 rows per page**, resetting to Page 1 on filter or search changes.
  - **Upcoming:** 20 predictable big-company hiring windows from [`supabase/seed.sql`](supabase/seed.sql), sorted by typical opening month.
  - **My Tracker:** Personal application board (`Saved`, `Applied`, `Shortlisted`, `Rejected`, `Offer`) with notes, plus a **Detail Side Drawer** on any row.
- **2-Step Link Verification (`Verified` vs. `Not Verified`):** Checks each apply URL for `HTTP 200` and a real company career page or known ATS (Greenhouse, Lever, Ashby, Workday, etc.). Failing or bot-blocked links still appear with a `Not Verified` badge.
- **Manual Email Fallback:** **Paste Email Text** in **My Tracker** uses shared regex matching (`lib/email-parser.ts`) with an optional local Ollama fallback (`qwen3:4b`) to detect **Shortlisted** or **Rejected** updates.
- **6 Public Sources** (all uncapped by default via `--limit-* 0`):
  1. [SimplifyJobs/Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships) (`dev/.github/scripts/listings.json`)
  2. [VikashPR/Global-Internship-List](https://github.com/VikashPR/Global-Internship-List) (`main/Readme.md`)
  3. [Sarthzk/internship-tracker](https://github.com/Sarthzk/internship-tracker) (`main/data/listings.json`)
  4. [vishnunandan555/internscan](https://github.com/vishnunandan555/internscan) (`https://internscan.vercel.app/api/active.json`)
  5. [KSaifStack/SearchTern-Listings](https://github.com/KSaifStack/SearchTern-Listings) (`main/pages/priority.json`)
  6. [Emjumaev/FAANG-2027-Internships-Tracker](https://github.com/Emjumaev/FAANG-2027-Internships-Tracker) (`main/README.md`)

---

## Tech Stack

| Layer | Tool | Cost |
| :--- | :--- | :--- |
| **Web App & API** | Next.js (App Router), Tailwind CSS, shadcn/ui, hosted on Vercel | Free |
| **Database** | Supabase (PostgreSQL) | Free tier |
| **Ingestion & Verification** | Python 3 stdlib (`scripts/fetch_internships.py`) + GitHub Actions | Free |
| **Gmail Sync (v1.2)** | Google Apps Script (`gmail.readonly` + `script.external_request`) | Free |
| **Local AI (Optional)** | Ollama (`qwen3:4b`) for ambiguous manual email parsing | Free (local) |

---

## v1.1.1 Verification Cache

To keep scheduled syncs fast and avoid hammering career portals, `scripts/fetch_internships.py` loads cached `(apply_url, verification_status, created_at)` records from Supabase before running HTTP checks:

- **Skips re-verification** for URLs already marked `verified` within the **48-hour TTL**.
- **Always re-checks** new URLs, stale `verified` URLs, and `not_verified` URLs.
- **CLI flags:**
  - `--verify-ttl-hours <hours>` — override the cache TTL (default: `48`).
  - `--no-cache` — disable the Supabase verification cache and re-check every URL.
  - `--dry-run` — fetch and verify without writing to Supabase.
  - `--limit-simplify`, `--limit-vikash`, `--limit-sarthzk`, `--limit-internscan`, `--limit-searchtern`, `--limit-faang` — cap per-source rows for quick tests (default: `0`, uncapped).

```powershell
python scripts/fetch_internships.py
python scripts/fetch_internships.py --verify-ttl-hours 48
python scripts/fetch_internships.py --no-cache
```

---

## v1.2 Read-Only Gmail Sync

Recruiter emails are synced automatically at zero cost by a personal Google Apps Script that pushes matching messages to `POST /api/gmail/webhook`.

**Why Apps Script instead of Google OAuth?**
- **No 7-day token expiry:** Runs under your personal Google account on a time-driven trigger without maintaining an OAuth consent screen in Testing mode.
- **Least privilege:** Uses only `gmail.readonly` (read messages) and `script.external_request` (POST to your webhook)—**no send or delete permissions**.

**Security & Deduplication:**
- **Header auth:** Every request must send `x-webhook-secret` matching `GMAIL_WEBHOOK_SECRET`, verified via SHA-256 + `crypto.timingSafeEqual` (missing/invalid secrets return `401`).
- **`message_id` deduplication:** [`supabase/migrations/002_gmail_webhook_events.sql`](supabase/migrations/002_gmail_webhook_events.sql) creates `public.gmail_webhook_events` with a `unique` constraint on `message_id` so retried emails are ignored idempotently (`duplicate: true`).

**Endpoint Contract (`POST /api/gmail/webhook`):**
- **Headers:** `Content-Type: application/json`, `x-webhook-secret: <your_webhook_secret>`
- **Body:** `{ "message_id": "<gmail-id>", "from": "...", "subject": "...", "date": "...", "body": "..." }`
- **Response (`200`):** `{ "ok": true, "matched": true|false, "status": "shortlisted"|"rejected"|null, "company": "..."|null, "message_id": "..." }` (includes `"duplicate": true` when already processed).

**Setup:**
1. Run [`supabase/migrations/002_gmail_webhook_events.sql`](supabase/migrations/002_gmail_webhook_events.sql) in the Supabase SQL Editor.
2. Set `GMAIL_WEBHOOK_SECRET` in Vercel (and `.env.local` for local testing).
3. Create a script at [script.google.com](https://script.google.com), save `WEBHOOK_URL` and `GMAIL_WEBHOOK_SECRET` in **Project Settings → Script Properties**, add a time-driven trigger (e.g., every 15 minutes), and paste:

```javascript
function syncInternshipEmails() {
  const props = PropertiesService.getScriptProperties();
  const url = props.getProperty("WEBHOOK_URL");
  const secret = props.getProperty("GMAIL_WEBHOOK_SECRET");
  const threads = GmailApp.search(
    'newer_than:1d (interview OR shortlisted OR assessment OR "moving forward" OR unfortunately)',
    0,
    20
  );

  for (const thread of threads) {
    for (const msg of thread.getMessages()) {
      UrlFetchApp.fetch(url, {
        method: "post",
        contentType: "application/json",
        headers: { "x-webhook-secret": secret },
        muteHttpExceptions: true,
        payload: JSON.stringify({
          message_id: msg.getId(),
          from: msg.getFrom(),
          subject: msg.getSubject(),
          date: msg.getDate().toISOString(),
          body: msg.getPlainBody(),
        }),
      });
    }
  }
}
```

---

## Environment Variables

Configure these in `.env.local` (local dev & Python fetcher), **GitHub Repository Secrets** (Actions sync), and **Vercel Environment Variables** (live app & webhook). Never commit real values.

| Variable | Required | Where it is used |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_SUPABASE_URL` | Yes | Next.js app, Python fetcher, GitHub Actions |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Yes | Next.js app, Python fetcher, GitHub Actions |
| `GMAIL_WEBHOOK_SECRET` | Yes (for v1.2 sync) | `POST /api/gmail/webhook` (`x-webhook-secret` header) |
| `OLLAMA_MODEL` | Optional (local only) | Manual `POST /api/parse-email` fallback (default: `qwen3:4b`) |

```env
NEXT_PUBLIC_SUPABASE_URL=your_supabase_project_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
GMAIL_WEBHOOK_SECRET=your_random_webhook_secret

# Optional local fallback for ambiguous manual email parsing
OLLAMA_MODEL=qwen3:4b
```

---

## Quick Start (Local Development)

**Prerequisites:** Git, Node.js (LTS), Python 3 (on `PATH`), and a free Supabase project.

```powershell
git clone https://github.com/Samyagya/internship-tracker.git
cd internship-tracker
npm install
Copy-Item .env.example .env.local
```

1. Fill in the placeholders in `.env.local`.
2. In the **Supabase SQL Editor**, run in order:
   - [`supabase/migrations/001_init.sql`](supabase/migrations/001_init.sql)
   - [`supabase/migrations/002_gmail_webhook_events.sql`](supabase/migrations/002_gmail_webhook_events.sql)
   - [`supabase/seed.sql`](supabase/seed.sql)
3. Fetch and verify listings:
   ```powershell
   python scripts/fetch_internships.py
   ```
4. Start the app at [http://localhost:3000](http://localhost:3000):
   ```powershell
   npm run dev
   ```

> **Security note:** The current schema uses open single-user RLS policies suited for personal use. Do not treat a deployment with open RLS as a multi-tenant public service without enabling Supabase Auth and scoped policies.

**Automated 12-Hour Sync:** Add `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` under **Settings → Secrets and variables → Actions** to enable [`.github/workflows/refresh-internships.yml`](.github/workflows/refresh-internships.yml) (also runnable manually via **Run workflow**).

---

## Project Structure

```text
internship-tracker/
├── .github/workflows/
│   └── refresh-internships.yml     # Scheduled 12h fetch + verification sync
├── app/
│   ├── api/
│   │   ├── gmail/webhook/route.ts  # v1.2 Gmail webhook endpoint (x-webhook-secret auth)
│   │   └── parse-email/route.ts    # Manual email parser API (regex + optional Ollama)
│   ├── globals.css
│   ├── layout.tsx
│   └── page.tsx
├── components/
│   ├── dashboard/                  # Dashboard tabs, filters, drawer, paste-email modal, badges
│   └── ui/                         # Reusable shadcn/ui primitives
├── lib/
│   ├── constants.ts                # Stage labels, month sorting, URL helpers
│   ├── email-parser.ts             # Shared regex email status & company matcher
│   ├── gmail-webhook.ts            # Secret verification, validation, deduplication, DB updates
│   ├── supabase.ts                 # Supabase client helper
│   ├── types.ts                    # Shared TypeScript types
│   └── utils.ts                    # Classname merge helper
├── scripts/
│   ├── fetch_internships.py        # Fetcher, 48h verification cache, and Supabase upserter
│   └── test_fetch_internships.py   # Python unit tests
├── supabase/
│   ├── migrations/
│   │   ├── 001_init.sql            # Core tables: internships, applications, historical_cycles
│   │   └── 002_gmail_webhook_events.sql # v1.2 webhook deduplication table
│   └── seed.sql                    # 20 seeded historical hiring cycles
├── .env.example                    # Placeholder environment template
├── ARCHITECTURE.md                 # Schema and architecture notes
├── PRD.md                          # Product requirements
└── TASKS.md                        # Milestone checklist
```

---

## Roadmap

- **v2.0 (Planned) — ATS-Friendly Resume Generator:** Match internships against a personal master profile and export clean, single-column ATS-friendly PDF resumes tailored to each role.
- **Future — Multi-User Support:** Optional Supabase Auth and scoped RLS policies for shared deployments.

---

## License & Contributing

Open source under the **MIT License**. To add a new internship source, add a URL constant and parser in [`scripts/fetch_internships.py`](scripts/fetch_internships.py), wire it into `main()`, run the unit tests, and open a PR:

```powershell
python -m unittest scripts/test_fetch_internships.py
```

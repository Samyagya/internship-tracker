# Internship Tracker (V1)

A free, local-first personal web dashboard to find open internships, track upcoming big-company hiring windows, verify application links, and manage your applications in one place—built for a **₹0 budget**.

---

## 1. What This App Does (Plain English)

Instead of checking dozens of spreadsheets, GitHub repos, and career portals every day, this app brings everything into one clean dashboard on your computer:

- **3-Tab Dashboard:**
  - **Open Now:** Active internship listings pulled from 6 public sources (`SimplifyJobs/Summer2027-Internships`, `VikashPR/Global-Internship-List`, `Sarthzk/internship-tracker`, `vishnunandan555/internscan`, `KSaifStack/SearchTern-Listings`, and `Emjumaev/FAANG-2027-Internships-Tracker`).
  - **Upcoming:** Predictable hiring windows for major companies (for example, when Google, Microsoft, or Goldman Sachs usually open applications each year), sorted by month so you never miss a cycle.
  - **My Tracker:** Your personal application board with stages (`Saved`, `Applied`, `Shortlisted`, `Rejected`, `Offer`) and personal notes.
- **Show All by Default + Dynamic Filters + Pagination:** Every active listing is loaded and searchable/filterable across the full list in memory using the search bar and **Location**, **Domain**, **Verification**, and **Compensation** (`All`, `Paid`, `Unpaid`) dropdowns. Listings with unlisted or undisclosed stipends are included in both **Paid** and **Unpaid**. **Open Now** paginates rendered rows to **50 per page** with a `Showing X–Y of Z` bar and automatically resets to Page 1 whenever search text or any filter changes.
- **2-Step Link Verification (`Verified` vs. `Not Verified`):** Before saving listings, the Python fetcher checks each link to make sure:
  1. The page actually loads (`HTTP 200`).
  2. It points to a real company career page or a known Applicant Tracking System (like Greenhouse, Lever, Ashby, or Workday) rather than a broken link or generic aggregator.
  - Listings that pass both checks get a **Verified** badge; others still appear with a **Not Verified** warning badge so you know to double-check them.
- **Detail Side Drawer:** Click any internship row to open a side panel with the job summary, stipend (if listed), date added, apply/source links, verification details, and your personal tracker stage and notes.
- **Paste-Email Status Tracker:** In the **My Tracker** tab, click **Paste Email Text** and paste a recruiter email snippet. The app checks for common phrases first (instant regex matching) and can optionally fall back to a local AI model via Ollama (`qwen3:4b`, 30,000 ms timeout) to automatically detect the company and update your status to **Shortlisted** or **Rejected**.

### Current Scope: Where Listings Come From & Limitations (V1)

#### Current Internship Sources
Right now, `scripts/fetch_internships.py` pulls active listings from **6 public sources** (5 GitHub repositories + 1 public no-auth JSON API, plus 5 sample rows and 20 historical company cycles from `supabase/seed.sql`), and skips any failing source gracefully so the rest still complete:

1. **[SimplifyJobs/Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships)** (reads `dev/.github/scripts/listings.json`) — fetches **all active listings by default** (`--limit-simplify 0`; pass a number like `20` to cap for quick tests).
2. **[VikashPR/Global-Internship-List](https://github.com/VikashPR/Global-Internship-List)** (reads `main/Readme.md`) — fetches **all listed internships** (`--limit-vikash 0`).
3. **[Sarthzk/internship-tracker](https://github.com/Sarthzk/internship-tracker)** (reads `main/data/listings.json`) — fetches **all open listings** (`--limit-sarthzk 0`).
4. **[vishnunandan555/internscan](https://github.com/vishnunandan555/internscan)** (reads `https://internscan.vercel.app/api/active.json`) — fetches **all active listings by default** (`--limit-internscan 0`; pass a number like `20` to cap for quick tests).
5. **[KSaifStack/SearchTern-Listings](https://github.com/KSaifStack/SearchTern-Listings)** (reads `main/pages/priority.json`) — fetches **all active priority internship listings** (`--limit-searchtern 0`).
6. **[Emjumaev/FAANG-2027-Internships-Tracker](https://github.com/Emjumaev/FAANG-2027-Internships-Tracker)** (reads `main/README.md`) — fetches **all active listings by default** (`--limit-faang 0`; pass a number like `20` to cap for quick tests).

#### Current Limitations (V1)
- **Single-user & local only:** Built for one person running locally on `localhost:3000`. There is no login/authentication, and Supabase row-level security is open for single-user use.
- **No automatic background syncing:** You must run `python scripts/fetch_internships.py` manually whenever you want fresh listings.
- **Relies on 6 community/public trackers:** It does not scrape LinkedIn, Indeed, Glassdoor, or company career sites directly—it aggregates these 6 public trackers.
- **Automated link check can have false negatives:** Some valid company career pages block automated requests or use redirects, which can cause them to be tagged `Not Verified` even if the link works in your browser.
- **Manual email updates only:** There is no automatic Gmail/inbox connection. You copy and paste email text into the modal, and auto-detection only sets **Shortlisted** or **Rejected** (not **Offer**) for applications already in **My Tracker**.
- **Static upcoming list:** The **Upcoming** tab shows a seeded list of 20 major companies and their typical opening months (`supabase/seed.sql`), not live hiring alerts.

---

## 2. Tech Stack (Explained Simply)

| Tool | What it does in this project | Cost |
| :--- | :--- | :--- |
| **Next.js (App Router)** | Runs the web app and local API routes on `localhost:3000`. | Free |
| **Tailwind CSS & shadcn/ui** | Styles the dashboard, tables, filters, badges, and drawers cleanly. | Free |
| **Supabase** | Hosts your PostgreSQL database (`internships`, `applications`, `historical_cycles`) in the cloud. | Free tier (₹0) |
| **Python (`/scripts`)** | Standalone script (`fetch_internships.py`) that downloads, verifies, and saves listings. Uses only Python's built-in library—no extra `pip` packages needed. | Free |
| **Ollama (`qwen3:4b`, optional)** | Runs a small AI model locally on your PC (30,000 ms timeout) to help parse tricky recruiter emails if simple keyword matching isn't sure. | Free (runs offline) |

---

## 3. Prerequisites (What to Install First)

Before you start, install these free tools on your Windows PC:

1. **Git** — Download and install from [git-scm.com](https://git-scm.com/download/win) (default options are fine).
2. **Node.js (LTS version)** — Download and install from [nodejs.org](https://nodejs.org/) (this also installs `npm`).
3. **Python 3** — Download and install from [python.org](https://www.python.org/downloads/). **Important:** On the first screen of the installer, check the box that says **"Add python.exe to PATH"**.
4. **A free Supabase account** — Sign up at [supabase.com](https://supabase.com/) (no credit card required).
5. **Ollama (Optional)** — Only needed if you want local AI assistance for ambiguous emails. Download from [ollama.com](https://ollama.com/), then pull the model in PowerShell:
   ```powershell
   ollama pull qwen3:4b
   ```

---

## 4. Step-by-Step Local Setup (Windows PowerShell)

Open **PowerShell** and follow these steps in order.

### Step 1: Clone the repository and install packages

```powershell
git clone https://github.com/Samyagya/internship-tracker.git
cd internship-tracker
npm install
```

### Step 2: Create your `.env.local` file

Copy the example environment file:

```powershell
Copy-Item .env.example .env.local
```

Now get your free Supabase credentials:
1. Log in to [supabase.com](https://supabase.com/) and click **New Project**.
2. Once the project is ready, go to **Project Settings** (gear icon) → **API** (or **Data API** / **API Keys**).
3. Copy your **Project URL** and **anon / publishable public key**.
4. Open `.env.local` in Notepad (or any text editor) and paste your values:

```env
NEXT_PUBLIC_SUPABASE_URL=paste_your_project_url_here
NEXT_PUBLIC_SUPABASE_ANON_KEY=paste_your_anon_key_here

# Optional local Ollama fallback for ambiguous email parsing
OLLAMA_MODEL=qwen3:4b
```

> **Note:** Never share `.env.local` or commit it to GitHub—it is already listed in `.gitignore`. `.env.local` is the active environment file (it takes precedence over `.env` in both Next.js and `scripts/fetch_internships.py`), so avoid putting conflicting values in `.env`.
>
> **Security warning:** Do not deploy V1 publicly (for example, to Vercel) with the default open Supabase RLS policies in [`supabase/migrations/001_init.sql`](supabase/migrations/001_init.sql)—anyone with your URL could read or modify the database.

### Step 3: Set up the Supabase database tables

1. In your Supabase project dashboard, open **SQL Editor** from the left sidebar and click **New query**.
2. Open [`supabase/migrations/001_init.sql`](supabase/migrations/001_init.sql) from this folder, copy everything inside, paste it into the SQL Editor, and click **Run**.
    - This creates the 3 tables: `internships`, `applications`, and `historical_cycles`.
3. Click **New query** again, open [`supabase/seed.sql`](supabase/seed.sql), copy everything inside, paste it into the SQL Editor, and click **Run**.
    - This adds 20 predictable big-company opening windows for the **Upcoming** tab.

### Step 4: Fetch and verify real internships

Run the Python collector script to pull live listings from GitHub, verify their links, and save them to Supabase. It automatically loads `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` from `.env.local` (falling back to `.env`, without overwriting already-set shell environment variables):

```powershell
python scripts/fetch_internships.py
```

*(If `python` isn't recognized on Windows, try `py scripts/fetch_internships.py` instead.)*

All 6 `--limit-*` flags default to `0` (uncapped), so every active listing from all 6 sources is fetched, deduplicated, verified, and upserted.

- Want a faster test run with a smaller sample? Pass a custom cap to any flag, for example:
  ```powershell
  python scripts/fetch_internships.py --limit-simplify 20 --limit-internscan 20 --limit-faang 20
  ```
- **Verification cache (v1.1.1):** By default, the fetcher loads existing `(apply_url, verification_status, created_at)` rows from Supabase and skips HTTP re-verification for URLs already marked `verified` within `--verify-ttl-hours` (default `48`). New URLs, stale verified URLs, and `not_verified` URLs are always re-checked; pass `--no-cache` to force a full re-verification pass:
  ```powershell
  python scripts/fetch_internships.py --verify-ttl-hours 48
  python scripts/fetch_internships.py --no-cache
  ```
- Want to preview what it finds first without writing anything to Supabase? Run:
  ```powershell
  python scripts/fetch_internships.py --dry-run
  ```

---

## 5. How to Run & Use Daily

1. **Start the app:**
   ```powershell
   npm run dev
   ```
2. **Open the dashboard:** Visit [http://localhost:3000](http://localhost:3000) in your browser.
3. **Browse & filter (`Open Now`):** All internships load in memory and render **50 rows per page** with `Previous`, page buttons, and `Next`. Use the search box or the **Location**, **Domain**, **Verification**, and **Compensation** (`All`, `Paid`, `Unpaid` — with undisclosed stipends kept in both) dropdowns to narrow down across all listings; changing any filter resets back to Page 1.
4. **Inspect & track:** Click any row to open the **Detail Drawer** on the right. From there you can read the summary, open the apply link, set your application stage (`Saved`, `Applied`, `Shortlisted`, `Rejected`, `Offer`), and save notes.
5. **Check hiring windows (`Upcoming`):** Switch to the **Upcoming** tab to see when major companies typically open applications each year.
6. **Update status from emails (`My Tracker`):** Click **Paste Email Text**, paste a recruiter email snippet, click parse, review the detected company and status, and apply the update.
7. **Refresh listings anytime:** Run `python scripts/fetch_internships.py` (or `py scripts/fetch_internships.py`) in PowerShell whenever you want to pull newly posted internships (all 6 sources are uncapped by default; pass a positive number like `--limit-simplify 20` for quick tests).

### Automated 12-Hour Sync (GitHub Actions)

If you fork or host this repository on GitHub, [`.github/workflows/refresh-internships.yml`](.github/workflows/refresh-internships.yml) automatically runs `python scripts/fetch_internships.py` every 12 hours (`00:00` and `12:00` UTC / `05:30` and `17:30` IST) to keep Supabase up to date.

1. **Add GitHub Secrets:** In your GitHub repository, go to **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, and add:
   - `NEXT_PUBLIC_SUPABASE_URL` — your Supabase Project URL.
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY` — your Supabase anon / publishable public key.
2. **Trigger manually anytime:** Open the **Actions** tab in your GitHub repository, select **Refresh Internships**, and click **Run workflow**.

### Gmail Webhook Sync (Google Apps Script, v1.2)

You can push recruiter emails from Gmail to `POST /api/gmail/webhook` using a personal Google Apps Script (no local Ollama dependency; uses the shared regex parser from `lib/email-parser.ts` and deduplicates via `gmail_webhook_events`).

1. **Apply the migration:** Run [`supabase/migrations/002_gmail_webhook_events.sql`](supabase/migrations/002_gmail_webhook_events.sql) in the Supabase SQL Editor (creates `public.gmail_webhook_events` with a unique `message_id` constraint).
2. **Set the shared secret:** Add a strong random value for `GMAIL_WEBHOOK_SECRET` in `.env.local` (and in your deployment environment variables if hosted).
   - Requests without a matching `x-webhook-secret` header return `401` (verified with SHA-256 + `crypto.timingSafeEqual`).
3. **Request & response format:**
   - **Headers:** `Content-Type: application/json`, `x-webhook-secret: <your_secret>`
   - **Body:** `{ "message_id": "<gmail-id>", "from": "...", "subject": "...", "date": "...", "body": "..." }`
   - **Response (`200`):** `{ "ok": true, "matched": true|false, "status": "shortlisted"|"rejected"|null, "company": "..."|null, "message_id": "..." }` (includes `"duplicate": true` when `message_id` was already processed).
4. **Google Apps Script setup:** Create a script at [script.google.com](https://script.google.com), store `WEBHOOK_URL` and `GMAIL_WEBHOOK_SECRET` in **Project Settings → Script Properties**, add a time-driven trigger (e.g., every 15 minutes), and POST each matching email with `UrlFetchApp.fetch`:
   ```javascript
   function syncInternshipEmails() {
     const props = PropertiesService.getScriptProperties();
     const url = props.getProperty("WEBHOOK_URL");
     const secret = props.getProperty("GMAIL_WEBHOOK_SECRET");
     const threads = GmailApp.search('newer_than:1d (interview OR shortlisted OR assessment OR "moving forward" OR unfortunately)', 0, 20);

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

## 6. Folder Structure

```text
internship-tracker/
├── app/
│   ├── api/
│   │   └── parse-email/
│   │       └── route.ts            # Email parser API (regex + optional Ollama fallback)
│   ├── favicon.ico
│   ├── globals.css
│   ├── layout.tsx
│   └── page.tsx                    # Main dashboard entry page
├── components/
│   ├── dashboard/
│   │   ├── dashboard-client.tsx    # 3-tab dashboard, filters, pagination, and table views
│   │   ├── internship-drawer.tsx   # Side panel for job details, stage, and notes
│   │   ├── paste-email-modal.tsx   # Modal to parse pasted recruiter emails
│   │   └── status-badges.tsx       # Verified / Not Verified & stage badges
│   └── ui/                         # Reusable shadcn/ui components
├── lib/
│   ├── constants.ts                # Stage labels, month sorting, URL helpers
│   ├── email-parser.ts             # Regex-based email status & company matcher
│   ├── supabase.ts                 # Supabase browser client
│   ├── types.ts                    # TypeScript types for DB tables
│   └── utils.ts                    # Classname merge helper
├── public/                         # Static SVG assets
├── scripts/
│   ├── fetch_internships.py        # Fetches, verifies links, and upserts to Supabase
│   └── test_fetch_internships.py   # Unit tests for the Python fetcher
├── supabase/
│   ├── migrations/
│   │   └── 001_init.sql            # Creates internships, applications, historical_cycles
│   └── seed.sql                    # Seeds 20 historical cycles for the Upcoming tab
├── .env.example                    # Template for your local environment variables
├── AGENTS.md                       # Repo-wide agent workflow, stack, security, and branching rules
├── ARCHITECTURE.md                 # System layout and database schema notes
├── LICENSE                         # MIT License
├── PRD.md                          # V1 product requirements
├── TASKS.md                        # Milestone checklist
├── components.json                 # shadcn/ui configuration
├── next.config.ts                  # Next.js configuration
├── package.json                    # Node.js dependencies and scripts
└── tsconfig.json                   # TypeScript configuration
```

---

## 7. Roadmap / What's Next (V2)

### Limitations (V1)

- **Local-only security model:** Do not deploy V1 publicly (for example, to Vercel) with open Supabase RLS, since anyone with the URL could read or modify the database.

V1 is intentionally built for a single local user at ₹0 cost. Planned V2 improvements include:

- **Open-Source Multi-User Support:** User accounts and authentication (via Supabase Auth) so multiple people can share one hosted instance with private trackers.
- **Automated Scheduled Fetching:** A GitHub Actions workflow to run `scripts/fetch_internships.py` automatically on a schedule without running it manually.
- **Gmail Integration:** Optional inbox syncing so interview invites and rejection emails update your tracker automatically.

---

## 8. License & Contributing

### License
This project is open source under the **MIT License**. Feel free to fork it, customize it, and use it for your own internship hunt.

### Contributing (Adding a New Internship Source)
If you want to pull internships from another public GitHub list or JSON feed:
1. Open [`scripts/fetch_internships.py`](scripts/fetch_internships.py).
2. Add a new URL constant and a parser function (just like `parse_simplify_listings` or `parse_vikash_markdown`) that returns a list of dicts with `company`, `role`, `domain`, `location`, `stipend`, `jd_summary`, `apply_url`, and `source_repo`.
3. Call your new parser inside `main()` and pass the rows into `deduplicate_listings(...)`.
4. Run the Python tests to make sure everything still passes:
   ```powershell
   python -m unittest scripts/test_fetch_internships.py
   ```
5. Open a pull request!

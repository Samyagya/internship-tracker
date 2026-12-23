# Master Task Checklist

## Milestone 0: GitHub & Workspace Setup
- [x] Confirm `.gitignore` excludes `.env`, `.env.local`, and `mcp_config.json`.
- [x] Verify `AGENTS.md`, `PRD.md`, `ARCHITECTURE.md`, and `TASKS.md` are in repo root.
- [x] Initialize Git, create initial commit, and push to GitHub `main` branch.

## Milestone 1: Next.js & Supabase Foundation
- [x] Create branch `task/m1-foundation`.
- [x] Scaffold Next.js (App Router, TypeScript, Tailwind CSS) and initialize `shadcn/ui`.
- [x] Add `.env.example` with `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`.
- [x] Create `internships`, `applications`, and `historical_cycles` tables in Supabase.
- [x] Seed 5 sample rows so UI can be tested immediately.

## Milestone 2: Dashboard UI
- [x] Create branch `task/m2-dashboard-ui`.
- [x] Build 3-tab dashboard: `Open Now`, `Upcoming`, `My Tracker`.
- [x] Add dynamic filters (`All` selected by default) for Location, Domain, and Verification Status.
- [x] Build detail side-drawer showing JD, stipend, deadline, and links.
- [x] Verify layout and console errors using `chrome-devtools` / `playwright`.

## Milestone 3: Python Collector & Link Verifier
- [ ] Create branch `task/m3-python-collector`.
- [ ] Write modular Python script in `/scripts/fetch_internships.py` to pull from `SimplifyJobs/Summer2027-Internships` and `VikashPR/Global-Internship-List`.
- [ ] Add 2-step link verification (`HTTP 200` + domain/ATS check) assigning `verified` or `not_verified`.
- [ ] Upsert parsed listings into Supabase `internships` table.

## Milestone 4: Historical "Upcoming" Tracker
- [ ] Create branch `task/m4-historical-cycles`.
- [ ] Seed `historical_cycles` with predictable big-company opening months.
- [ ] Wire the `Upcoming` tab to display upcoming windows sorted by month.

## Milestone 5: Simple Email Status Tracking (V1)
- [ ] Create branch `task/m5-email-tracker`.
- [ ] Add "Paste Email Text" modal in `My Tracker` tab.
- [ ] Parse email snippet (regex first, optional local Ollama `qwen3:4b` fallback) to flip status to `Shortlisted` or `Rejected`.
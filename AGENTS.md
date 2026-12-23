# Agent Operating Rules (internship-tracker)

- **Stack:** Next.js (App Router) + Tailwind CSS + shadcn/ui + Supabase (PostgreSQL) + standalone Python scripts in `/scripts`.
- **Style & Workflow:**
  - Always apply `ponytail` (no over-engineering; build the simplest working version).
  - Always apply `caveman` (concise updates; no fluff).
  - Use `context7` for up-to-date library syntax before writing Next.js, Tailwind, or Supabase code.
  - Check `TASKS.md` before starting. Complete **one unchecked task at a time**, verify it works locally, check it off, and commit on a dedicated Git branch (`task/mX-...`).
- **Security:**
  - Never hardcode API keys or secrets. Never read, print, or commit `.env`, `.env.local`, or `mcp_config.json`.
  - Keep `.env.example` updated with placeholder variable names only.
- **Data Rules:**
  - Show ALL internships by default (no hardcoded city or domain exclusions). Filtering happens strictly in the UI.
  - Every fetched listing must have a `verification_status` (`verified` or `not_verified`).
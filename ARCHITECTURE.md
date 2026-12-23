# Architecture & Database Schema

## Folder Layout
- `/app` — Next.js App Router pages & UI components (`shadcn/ui`)
- `/lib` — Supabase client helpers and TypeScript types
- `/scripts` — Modular standalone Python (`.py`) scripts for fetching & verifying listings
- `/docs` (optional) — Architecture notes

## Supabase Tables (Free Tier)

### 1. `internships` (Catalog)
- `id` (uuid, PK)
- `company` (text)
- `role` (text)
- `domain` (text, nullable)
- `location` (text, default `'Unspecified'`)
- `stipend` (text, nullable)
- `jd_summary` (text, nullable)
- `apply_url` (text, unique)
- `source_repo` (text)
- `verification_status` (text: `'verified' | 'not_verified'`)
- `status` (text: `'open' | 'closed'`)
- `created_at` (timestamptz)

### 2. `applications` (Personal Tracker)
- `id` (uuid, PK)
- `internship_id` (uuid, FK -> `internships.id`)
- `stage` (text: `'saved' | 'applied' | 'shortlisted' | 'rejected' | 'offer'`)
- `notes` (text, nullable)
- `updated_at` (timestamptz)

### 3. `historical_cycles` (Upcoming Alerts)
- `id` (uuid, PK)
- `company` (text)
- `typical_open_month` (text)
- `domain` (text, nullable)
- `careers_url` (text, nullable)
- `notes` (text, nullable)
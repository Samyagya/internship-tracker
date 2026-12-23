-- Milestone 1: Initial schema for internship-tracker

create extension if not exists pgcrypto;

create table if not exists public.internships (
  id uuid primary key default gen_random_uuid(),
  company text not null,
  role text not null,
  domain text,
  location text not null default 'Unspecified',
  stipend text,
  jd_summary text,
  apply_url text not null unique,
  source_repo text not null,
  verification_status text not null check (verification_status in ('verified', 'not_verified')),
  status text not null default 'open' check (status in ('open', 'closed')),
  created_at timestamptz not null default now()
);

create table if not exists public.applications (
  id uuid primary key default gen_random_uuid(),
  internship_id uuid not null references public.internships(id) on delete cascade,
  stage text not null default 'saved' check (stage in ('saved', 'applied', 'shortlisted', 'rejected', 'offer')),
  notes text,
  updated_at timestamptz not null default now()
);

create table if not exists public.historical_cycles (
  id uuid primary key default gen_random_uuid(),
  company text not null,
  typical_open_month text not null,
  domain text,
  careers_url text,
  notes text
);

-- Enable RLS with simple open policies for single-user V1
alter table public.internships enable row level security;
alter table public.applications enable row level security;
alter table public.historical_cycles enable row level security;

create policy "Allow public read on internships"
  on public.internships for select using (true);

create policy "Allow public insert/update on internships"
  on public.internships for all using (true) with check (true);

create policy "Allow public access on applications"
  on public.applications for all using (true) with check (true);

create policy "Allow public access on historical_cycles"
  on public.historical_cycles for all using (true) with check (true);

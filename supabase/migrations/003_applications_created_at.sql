-- v1.3: Add created_at timestamp to applications to track when a role was added

alter table public.applications
  add column if not exists created_at timestamptz not null default now();

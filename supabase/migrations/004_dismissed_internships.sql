-- v1.4: Permanently dismissed internships (keyed by apply_url so re-scrapes stay blocked)

create table if not exists public.dismissed_internships (
  apply_url text primary key,
  company text,
  title text,
  dismissed_at timestamptz not null default now()
);

-- Enable RLS with open policy matching single-user V1 convention (001_init.sql)
alter table public.dismissed_internships enable row level security;

create policy "Allow public access on dismissed_internships"
  on public.dismissed_internships for all using (true) with check (true);
